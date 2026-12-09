"""The usage window read by the depot (config agents.usage_cmd, a stand-in command here): without --usage the gates
read it, --usage beats it; `agents set` corrects a record's window, its history keeping the one before.
"""

import json
import os
import sys

from helpers import read_history as read_jsonl
from test_agents import AgentsBase


def cmd(code):
    return ("--set", "agents.usage_cmd=" + json.dumps([sys.executable, "-c", code]))


class UsageCmdTest(AgentsBase):
    def history(self, event):
        return [h for h in read_jsonl(self.t.state.path("agents-history.jsonl")) if h["event"] == event]

    def test_a_start_without_usage_reads_the_window_and_usage_beats_it(self):
        marker = os.path.join(self.t.dir, "ran")
        reads = cmd(f"open({marker!r}, 'a').write('x'); print('0.42 0.10')")
        rc, out, err = self.team(*reads, "agents", "start", "tr-0001:1", "--role", "sketch")
        self.assertEqual(rc, 0, err)
        self.assertEqual(out.splitlines()[0], "ag-0001")
        self.assertIn("окно расхода 42 % (прочитано agents.usage_cmd; --usage бьёт его)", out)
        self.assertEqual(self.agents().get("ag-0001")["usage"], 0.42)
        self.assertEqual((self.history("start")[-1]["usage"], self.history("start")[-1]["usage_read"]), (0.42, True))
        # the role on the same run reads it again, on the window it opens
        rc, out, err = self.team(*reads, "agents", "role", "ag-0001", "plan")
        self.assertEqual(rc, 0, err)
        self.assertIn("окно расхода 42 %", out)
        self.assertEqual(self.agents().get("ag-0001")["windows"][-1]["usage"], 0.42)
        self.assertTrue(self.history("role")[-1]["usage_read"])
        with open(marker) as f:
            self.assertEqual(f.read(), "xx")
        # --usage beats it: the command does not run
        self.team("agents", "stop", "ag-0001", "--why", "проба")
        rc, out, err = self.team(*reads, "agents", "start", "tr-0001:2", "--role", "sketch", "--usage", "30%")
        self.assertEqual(rc, 0, err)
        self.assertNotIn("прочитано agents.usage_cmd", out)
        self.assertEqual(self.agents().get("ag-0002")["usage"], 0.3)
        self.assertNotIn("usage_read", self.history("start")[-1])
        with open(marker) as f:
            self.assertEqual(f.read(), "xx")

    def test_the_reading_goes_through_the_stop_and_a_command_without_one_says_why(self):
        rc, _, err = self.team(*cmd("print('95 %')"), "agents", "start", "tr-0001:1", "--role", "sketch")
        self.assertEqual(rc, 1)
        self.assertIn("окно расхода — окно 95 % ≥ стоп 90 % (usage.stop_at)", err)
        rc, _, err = self.team(
            *cmd("import sys; sys.exit('no window')"), "agents", "start", "tr-0001:1", "--role", "sketch"
        )
        self.assertEqual(rc, 1)
        self.assertIn(
            "окно расхода — нет показания окна расхода: agents.usage_cmd его не дал (команда не прошла: no window); "
            "--usage X",
            err,
        )
        rc, _, err = self.team(*cmd("print('n/a')"), "agents", "start", "tr-0001:1", "--role", "sketch")
        self.assertIn("agents.usage_cmd его не дал (в её ответе «n/a» нет числа)", err)
        rc, _, err = self.team(*cmd("print('250')"), "agents", "start", "tr-0001:1", "--role", "sketch")
        self.assertIn("agents.usage_cmd его не дал (команда не прошла: --usage is the usage window's share", err)
        self.assertFalse(self.t.state.path_exists(self.t.state.path("agents.json")))  # nothing written by a refusal
        rc, _, err = self.team(*cmd("print('0.5')"), "agents", "start", "tr-0001:1", "--role", "sketch")
        self.assertEqual(rc, 0, err)
        rc, _, err = self.team("--set", 'agents.usage_cmd="echo 1"', "config")
        self.assertEqual(rc, 1)
        self.assertIn("agents.usage_cmd must be a command, a list of strings", err)

    def test_set_corrects_the_window_of_a_record_and_the_history_keeps_the_one_before(self):
        self.start("tr-0001:1", "sketch")  # --usage 0.5
        with self.assertRaises(SystemExit):  # --why is required
            self.team("agents", "set", "ag-0001", "--usage", "0.26")
        rc, out, err = self.team("agents", "set", "ag-0001", "--usage", "26", "--why", "опечатка", "--by", "lead")
        self.assertEqual(rc, 0, err)
        self.assertIn("ag-0001: окно при старте 26 % (было 50 %; история хранит прежнее)", out)
        self.assertEqual(self.agents().get("ag-0001")["usage"], 0.26)
        h = self.history("set")[-1]
        self.assertEqual((h["usage"], h["was"], h["why"], h["by"]), (0.26, 0.5, "опечатка", "lead"))
        self.assertEqual(self.history("start")[-1]["usage"], 0.5)
        _, out, _ = self.team("agents", "show", "ag-0001")
        self.assertIn("окно при старте 26 %", out)
