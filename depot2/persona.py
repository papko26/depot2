"""One character's identity: its texts and its records in the depot's database.

characters/<id>/spec.md          the character's spec (its config entry, then the owner's edits): a text
characters/<id>/portrait.md      the self-portrait: a text whose versions are every portrait ever written
characters/<id>/portrait.en.md   the English summary a portrait came with: a text, a version per summary
characters/<id>/portraits.jsonl  the portraits' index: a record per portrait (its sha256, source, note, summary's sha256)
characters/<id>/thoughts.jsonl   inner thoughts; meta.json: reflection markers and the grammatical gender

The texts (storage/texts.py) keep every version and never change one; the paths are their keys, not files.
The CODE replaces a portrait; the model only proposes the text.
"""

import os

from . import i18n
from .storage.texts import key_of
from .store import (
    WriteCheckError,
    now_iso,
    sha256_text,
)


class Persona:
    def __init__(self, state, cid) -> None:
        self.state = state
        self.cid = cid
        self.dir = state.char_dir(cid)
        self.spec_path = os.path.join(self.dir, "spec.md")
        self.portrait_path = os.path.join(self.dir, "portrait.md")
        self.summary_path = os.path.join(self.dir, "portrait.en.md")
        self.index_path = os.path.join(self.dir, "portraits.jsonl")
        self.thoughts_path = os.path.join(self.dir, "thoughts.jsonl")
        self.meta_path = os.path.join(self.dir, "meta.json")

    # --- spec ---------------------------------------------------------------------------------

    def spec(self):
        return self.state.read_text(self.spec_path, "")

    def write_spec(self, text):
        self.state.atomic_write(self.spec_path, text.strip() + "\n")

    # --- portrait -----------------------------------------------------------------------------

    def portrait(self):
        return self.state.read_text(self.portrait_path, "")

    def versions(self):
        return self.state.events(self.index_path)

    def version(self):
        v = self.versions()
        return v[-1]["version"] if v else 0

    def replace_portrait(self, text, source, cap, call_id=None, note=None, summary_en=None, summary_cap=1500):
        """Store a new portrait version, keep every old one, and verify all of it.

        Returns the index record. Over-long text is cut at the last paragraph or sentence end; an English summary
        becomes the new version of the summary's text, and the record keeps its sha256.
        """
        text, truncated = cut_text(text, cap)
        if not text.strip():
            raise ValueError(i18n.t("persona.empty"))
        text += "\n"
        versions = self.versions()
        old = self.portrait()
        if versions:
            # The current text must still be the newest recorded version before we move on.
            if sha256_text(old) != versions[-1]["sha256"]:
                raise WriteCheckError(i18n.t("persona.differs", id=self.cid, v=f"{versions[-1]['version']:04d}"))
        elif old:
            raise WriteCheckError(i18n.t("persona.no_index", id=self.cid))
        n = (versions[-1]["version"] if versions else 0) + 1
        self.state.atomic_write(self.portrait_path, text)  # the text's new version (none when it is the same)
        rec = {
            "version": n,
            "sha256": sha256_text(text),
            "chars": len(text),
            "ts": now_iso(),
            "source": source,
            "previous": versions[-1]["version"] if versions else None,
            "truncated": truncated,
        }
        if call_id:
            rec["call"] = call_id
        if note:
            rec["note"] = note
        if summary_en and summary_en.strip():
            en_text = cut_text(summary_en, summary_cap)[0] + "\n"
            self.state.atomic_write(self.summary_path, en_text)
            rec["summary_en_sha256"] = sha256_text(en_text)
        self.state.append_event(self.index_path, rec)
        self.state.touch(self.index_path)
        self.verify()
        return rec

    def verify(self):
        """Every version the index records is a version of the portrait's text (by its sha256; the database keeps each
        body by it, append-only), every summary one of the summary's, and the portrait's current version is the newest
        recorded (its summary's too, when it has one). → the versions recorded.
        """
        versions = self.versions()
        if not versions:
            return 0
        texts = self.state.texts
        kept = {v["sha256"] for v in texts.versions(key_of(self.state.root, self.portrait_path))}
        kept_en = {v["sha256"] for v in texts.versions(key_of(self.state.root, self.summary_path))}
        for v in versions:
            if v["sha256"] not in kept:
                raise WriteCheckError(i18n.t("persona.sha", id=self.cid, v=f"{v['version']:04d}"))
            if v.get("summary_en_sha256") and v["summary_en_sha256"] not in kept_en:
                raise WriteCheckError(i18n.t("persona.sha_en", id=self.cid, v=f"{v['version']:04d}"))
        newest = versions[-1]
        if sha256_text(self.portrait()) != newest["sha256"]:
            raise WriteCheckError(i18n.t("persona.not_newest", id=self.cid, v=f"{newest['version']:04d}"))
        en = newest.get("summary_en_sha256")
        if en and sha256_text(self.state.read_text(self.summary_path, "")) != en:
            raise WriteCheckError(i18n.t("persona.sha_en", id=self.cid, v=f"{newest['version']:04d}"))
        return len(versions)

    def summary_en(self):
        """The newest version's English summary, or None when that version has none."""
        v = self.versions()
        if not v or not v[-1].get("summary_en_sha256"):
            return None
        return self.state.read_text(self.summary_path)

    # --- thoughts -----------------------------------------------------------------------------

    def thoughts(self, n=None):
        t = self.state.events(self.thoughts_path)
        return t if n is None else t[-n:]

    def add_thought(self, text, round_id, call_id):
        text = " ".join((text or "").split())
        if not text:
            return None
        rec = {"ts": now_iso(), "round": round_id, "call": call_id, "thought": text}
        self.state.append_event(self.thoughts_path, rec)
        self.state.touch(self.thoughts_path)
        return rec

    # --- grammatical gender ------------------------------------------------------------------

    def gender(self):
        """'f' or 'm' from character metadata; the seeding default when the state has none."""
        from . import characters

        g = self.meta().get("gender")
        return g if g in characters.GENDERS else characters.BY_ID[self.cid]["default_gender"]

    def set_gender(self, gender):
        """Write the gender to SQL metadata and its line to spec.md (replacing any older one)."""
        from . import characters

        characters.check_gender(gender)
        keep = [l for l in self.spec().rstrip("\n").split("\n") if not characters.is_spec_gender_line(l)]  # noqa: E741
        while keep and not keep[-1].strip():
            keep.pop()
        line = characters.spec_gender_line(gender)
        self.write_spec("\n".join(keep) + ("\n\n" + line if line else "\n"))
        self.update_meta(gender=gender)
        if self.gender() != gender or characters.spec_gender_line(gender) not in self.spec():
            raise WriteCheckError(i18n.t("persona.gender_read_back", id=self.cid))
        return gender

    # --- reflection markers -------------------------------------------------------------------

    def meta(self):
        return self.state.load(self.meta_path, {}) or {}

    def update_meta(self, **kw):
        m = self.meta()
        m.update(kw)
        self.state.save(self.meta_path, m)
        self.state.touch(self.meta_path)
        return m


def cut_text(text, cap):
    """(text, truncated): cut at the last paragraph or sentence end under the cap."""
    text = (text or "").strip()
    if len(text) <= cap:
        return text, False
    cut = text[:cap]
    for sep in ("\n\n", ". ", ".\n", "\n"):
        i = cut.rfind(sep)
        if i > cap // 2:
            cut = cut[: i + 1]
            break
    return cut.strip(), True


def genders(state):
    """{cid: 'f' | 'm'} as the state says."""
    from . import characters

    return {cid: Persona(state, cid).gender() for cid in characters.IDS}
