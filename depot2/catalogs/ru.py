"""Русский каталог (i18n.py): те же ключи и те же поля, что в en.py. Сообщение о персонаже может быть парой по роду:
{"m": …, "f": …}.
"""

MESSAGES = {
    # --- команда (characters.py) ---
    "team.none": "команда не настроена — задайте `characters` в config.json (команда из пяти — в examples/demo/config.json)",
    "team.unknown": "неизвестный персонаж {name} (один из: {ids})",
    "team.role_default": "участник команды",
    "team.agree": {"m": "согласен", "f": "согласна"},
    "team.disagree": {"m": "не согласен", "f": "не согласна"},
    "team.spec_gender": {
        "m": "Род: мужской — пишет о себе в мужском роде (я согласен, я поставил).",
        "f": "Род: женский — пишет о себе в женском роде (я согласна, я поставила).",
    },
    "in.spec_gender": r"^Род:|пишет о себе в",
    "team.config_list": "characters — null (без команды) или список хотя бы из двух персонажей",
    "team.config_object": "characters: каждый персонаж — объект",
    "team.config_needs": "characters: у {id} нет {field}",
    "team.config_id": "characters: id {id} должен быть уникальным, латиницей в нижнем регистре",
    "team.config_gender": "characters: default_gender у {id} — f или m",
    "team.bad_gender": "род — f или m, а дано {got}",
    "team.spec_count": "в файле описаний {got} пунктов о персонажах, ожидалось {want}",
    "team.spec_missing": "не найдено описание для: {ids}",
    # --- журнал токенов (ledger.py) ---
    "ledger.no_tx": "нет транзакции {id}",
    "ledger.unknown_character": "неизвестный персонаж {id}",
    "ledger.amount_int": "сумма должна быть целым числом",
    "ledger.amount_zero": "у {type} сумма 0, а дано {amount}",
    "ledger.amount_le0": "{type} требует сумму <= 0, а дано {amount}",
    "ledger.amount_ge0": "{type} требует сумму >= 0, а дано {amount}",
    "ledger.amount_negative": "{type} требует отрицательную сумму, а дано {amount}",
    "ledger.amount_positive": "{type} требует положительную сумму, а дано {amount}",
    "ledger.unknown_type": "неизвестный тип транзакции {type}",
    "ledger.overdraft": "у {name} {balance}, взять {amount} нельзя ({type})",
    "ledger.balance_check": "проверка баланса {id} не прошла: {got} != {want}",
    "ledger.stake_min": "ставка — не меньше 1",
    "ledger.payout_min": "выплата — не меньше 1",
    "ledger.fine_min": "штраф — не меньше 1",
    "ledger.fee_min": "взнос за брейншторм — не меньше 1",
    "ledger.not_fee": "{id} — не взнос за брейншторм",
    "ledger.refunded_already": "{id} уже возвращён",
    "ledger.order_min": "заказ стоит не меньше 1",
    "ledger.not_order": "{id} — не заказ",
    "ledger.settle_as": "заказ закрывается одним из: {outcomes}",
    "ledger.settled_already": "{id} уже закрыт",
    "ledger.lock_min": "замок стоит не меньше 1",
    "ledger.not_lock": "{id} — не замок",
    "ledger.anyone": "все",
    "ledger.open_what": "{who} в {round}{point}",
    "ledger.no_open": "нет открытых ставок ({what})",
    "ledger.came_back_refund": (
        "ничего не открыто ({what}): ставки вернулись сами, когда раунд кончился (автовозвратов: {n}, {first} … "
        "{last}), владельцу нечего возвращать"
    ),
    "ledger.came_back_forfeit": (
        "ничего не открыто ({what}): ставки вернулись сами, когда раунд кончился (автовозвратов: {n}, {first} … "
        "{last}), владельцу нечего оставлять себе"
    ),
    "ledger.fine_instead": (
        "; чтобы забрать токены, штрафуйте: {depot2} fine <персонаж|all> <n> --round {round}{point} --reason …"
    ),
    "ledger.not_pending": "{id} — не открытое ожидание",
    # --- исполнители (executors/) ---
    "executors.import": "исполнитель {name}: {error}",
    "executors.describe": (
        "{call:<30} {model:<16} {effort:<6} {s}с  {about}{spend}  {about_tok}{tok} ток. (вход {input}, кэш чт "
        "{cache_read} зап {cache_write}, выход {output})  ходов {turns}, с инструментами {tool_turns}{window}  "
        "{status}{reason}"
    ),
    "executors.window": "  окно {pct}%",
    "executors.no_bin": "executor_bin не задан: команда раннера (executor_bin в конфиге)",
    "executors.cannot_start": "не удаётся запустить {bin}: {error}",
    "executors.timeout": "время вышло через {s} с",
    "executors.tool_cap": "достигнут предел ходов с инструментами: {n}",
    "executors.no_result": "раннер вышел с кодом {code} без результата: {tail}",
    "executors.usage_limit": "лимит использования: {status} ({kind})",
    "executors.budget_cap": "достигнут потолок бюджета {cap} (--max-budget-usd {usd})",
    "executors.of_the_call": "вызова",
    "executors.api_error": "ошибка API {status}: {text}",
    "executors.runner_error": "ошибка раннера {sub}: {text}",
    "executors.no_output": "нет структурированного вывода",
    "executors.bad_agent_id": "agentId — буквы и цифры (раннера, например a0f1c2d3e4b5a6978), дано {id}",
    "executors.no_projects": "agents.projects не задан: папка, где раннер хранит логи прогонов (или --transcript ПУТЬ)",
    "executors.no_transcript": "нет лога {name} в {root}/*/*/subagents/ (ещё?): --transcript ПУТЬ",
    "executors.transcripts": "логов с именем {name}: {n} ({paths}); укажите нужный через --transcript ПУТЬ",
    # --- состояние и его хранилище (store.py, storage/) ---
    "store.read_back": "прочитанное не совпало с записанным: {path}",
    "store.jsonl_newline": "запись JSONL не может содержать перевод строки",
    "store.path_url_strings": "storage.path и storage.url — строки",
    "store.backend": "storage.backend — auto, sqlite или libsql",
    "store.libsql_url": "для libsql нужен storage.url или DEPOT2_DB_URL",
    "store.remote_url": "удалённому хранилищу нужен адрес libsql://, https:// или http://",
    "store.timeout": "storage.timeout_s — больше нуля",
    "store.not_events": "не поток событий состояния: {path}",
    "store.not_record": "не запись состояния: {path}",
    "store.append_only": "историю можно только дополнять",
    "store.lock_busy": (
        "другой depot2 держит {path} дольше {s} с, ничего не записано: повторите команду чуть позже (запись "
        "мердж-раннера или снимок бэкапа держат его около секунды, раунд команды — весь свой прогон)"
    ),
    "store.commit_left": "после коммита состояния остались изменения: {left}",
    "storage.incomplete_statement": "незаконченная инструкция схемы базы",
    "storage.remote_dependency": "удалённому хранилищу нужна необязательная зависимость: pip install 'depot2[remote]'",
    "storage.remote_not_initialized": "удалённая база не подготовлена для depot2; выполните: {depot2} init",
    "storage.remote_schema": "схема удалённой базы depot2 не поддерживается",
    "storage.remote_not_empty": "удалённая база должна быть пустой; данные в ней не перезаписываются",
    "storage.unsupported_value": "значение состояния не поддерживается: {type}",
    "storage.missing_record": "нет записи состояния",
    "storage.duplicate_nested": "повтор ссылки {table}: {identity}",
    "storage.duplicate_ref": "повтор ссылки на сущность {ref} в {source}",
    "storage.duplicate_ref_two": "повтор ссылки на сущность {ref} в {source} и {other}",
    "storage.missing_ref": "нет ссылки на сущность в {name}",
    "storage.embeddings_off": "эмбеддинги выключены: ищите через FTS5 или включите search.embeddings.enabled",
    "storage.embeddings_provider": "эмбеддингам нужны провайдер и модель",
    "storage.embeddings_dimensions": "search.embeddings.dimensions — целое число от 1 до 65536",
    "storage.embedding_wrong_dimensions": "провайдер эмбеддингов вернул не ту размерность",
    "storage.embedding_finite": "векторы эмбеддингов должны быть конечными и ненулевыми",
    "storage.embedding_too_large": "длина вектора эмбеддинга слишком велика",
    "storage.embedding_float32": "значения эмбеддинга должны укладываться во float32",
    "storage.embedding_endpoint": "эмбеддингам по HTTP нужен search.embeddings.endpoint",
    "storage.embedding_http": "HTTP-запрос эмбеддингов не прошёл: проверьте настройки провайдера и его доступность",
    "storage.embedding_indexes": "индексы в ответе эмбеддингов не совпадают с входом",
    "storage.embedding_count": "провайдер эмбеддингов вернул не то число векторов",
    "storage.search_empty": "поисковый запрос не может быть пустым",
    "storage.search_limit": "лимит поиска — 1..100, смещение — не меньше нуля",
    "storage.vector_dependency": "векторному поиску нужна необязательная зависимость: pip install 'depot2[vector]'",
    "storage.not_a_database": "это не база depot2",
    "storage.unsupported_schema": "схема базы depot2 {version} не поддерживается; нужна {want}",
    "storage.older_schema": (
        "база депо — схемы хранения {version}, этот depot2 пишет {want}: выполните `{depot2} migrate` (старая "
        "останется рядом с новой)"
    ),
    "storage.read_snapshot": "во время снимка для чтения писать нельзя",
    "storage.still_in_files": (
        "состояние депо ещё в файлах ({file} …): выполните `{depot2} migrate`, чтобы перенести его в базу; новая "
        "база рядом с ними не создаётся"
    ),
    "storage.files_into_empty": "файлы переносятся только в пустую базу",
    "storage.integrity": "проверка целостности базы не прошла: {result}",
    "storage.integrity_snapshot": (
        "проверка целостности базы не прошла: {name}: его JSON-снимок не совпадает с его строками"
    ),
    "storage.integrity_text": (
        "Проверка целостности базы не прошла: текст {text}: {what} не то, что говорят его версии "
        "(`{depot2} search --rebuild` нарезает куски заново)"
    ),
    "briefs.imported": "бриф {path}: версия {version}",
    "briefs.same": "бриф {path}: версия {version}, без изменений",
    "texts.too_big": "{where}: {size} байт, больше texts.max_bytes ({max}): остаётся файлом",
    "texts.not_utf8": "{where}: не текст UTF-8: остаётся файлом",
    "texts.nul": "{where}: в нём байт NUL, это не текст: остаётся файлом",
    "texts.not_a_file": "{where}: не обычный файл",
    "texts.missing_closed": (
        "{text}: файла нет, и текста его в базе нет; его называют только закрытые вагоны ({cars}): не взят, "
        "делать ничего не нужно"
    ),
    "texts.not_imported": "{path}: ещё не в базе; её приносит `{cmd}`",
    "texts.missing": "{where}: нет такого файла",
    "texts.unreadable": "{where}: не читается ({why})",
    "texts.scan_dirty": "{where}: скан его не пропустил: не записан",
    "texts.scan_unsaid": "{where}: скан не вынес вердикта: не записан",
    "texts.scan_missing": "{where}: скана нет, чтобы запустить (gates.scan): не записан",
    "texts.scan_timeout": "{where}: скан не уложился во время (gates.scan_timeout_s): не записан",
    "texts.last_version": "{why}: читается последняя версия из базы",
    "texts.no_text": "{path}: его текста нет в базе (рождён в депо, файла у него нет)",
    "texts.bad_key": "ключ текста — нормализованный путь (от / или относительный, без . и ..): {text}",
    "texts.not_place": (
        "{text}: это не место собственных текстов депо (depot:rounds/<id>/report.md, depot:topics/<имя>.md, "
        "depot:orders/<id>/<имя>…); файл называют его путём"
    ),
    "texts.not_kept": (
        "{text}: такого ключа запись не хранит (полный путь или место собственных текстов депо: "
        "rounds/<id>/report.md, topics/<имя>.md, orders/<id>/<имя>…)"
    ),
    "texts.place_differs": (
        "файл {where} лежит там, где хранится текст, рождённый в депо, а в базе этот текст другой: две правды, "
        "читается текст базы, файл остаётся; `{cmd}` возьмёт файл новой версией"
    ),
    "texts.version_differs": (
        "файл {where} — прежняя версия {text}, а в базе такой версии нет: две правды, читается текст базы, файл "
        "остаётся; `{cmd}` покажет его версии"
    ),
    "texts.version_alone": (
        "файл {where} — прежняя версия {text}, а такого текста в базе нет: файл остаётся, его не читает ни одна "
        "команда; положенный в {place}, его возьмёт `{cmd}` этим текстом"
    ),
    "texts.kind": "вид текста — один из {kinds}, а не {kind}",
    "texts.folder_clash": (
        "текст {text} не сохранён: на месте его папки лежит текст {other} (выгрузка пишет каждый ключ файлом)"
    ),
    "texts.load_into_empty": "тексты загружаются только в базу, где их ещё нет",
    "texts.export_differs": "{path}: тело в выгрузке не то, что говорит её texts.json; ничего не перенесено",
    # --- init (cli.py) ---
    "init.done": "депо создано в {root}: персонажей {n}, у каждого {balance} токенов",
    "init.done_no_team": "депо создано в {root}: без команды (команда — ключ `characters` в config.json)",
    # --- стек (stack.py) ---
    "stack.lock_means": (
        "объект в очереди не стартует; объект на пути не мерджится (его агент может работать дальше, "
        "чтобы выполнить условие); держится до `stack unlock --met` или `--owner`"
    ),
    # --- приоритет (priority.py) ---
    "priority.means": (
        "приоритет 1-10 (10 — важнее всего, по умолчанию 5): `{depot2} priority ID N` или `--priority N` "
        "у add/set; свободный путь берёт по приоритету поезда, затем вагона, при равенстве — по порядку"
    ),
    # --- слово автора (первые строки README; конец `depot2 --help`) ---
    "about.note": (
        "Я знаю что есть готовые оркестраторы навроде herdr, и вам наверняка нужно выбрать один из них, "
        "я просто хотел разобраться в процессе."
    ),
    # === командная строка, доска, рекламации, агенты, приоритет, решения, effort, seed, migrate ===
    # --- the priority (priority.py) ---
    "in.priority.high": r"высокий",
    "in.priority.normal": r"обычный",
    "in.priority.later": r"потом",
    "priority.is_track": "{ref} — трек (тема): приоритет у поезда и у вагонов, не у трека; вагон — {ref}:N",
    "priority.bad_ref": "приоритет — у поезда (его имя), вагона tr-NNNN:N или объекта st-/tm-NNNN; не {ref}",
    "priority.not_in_stack": "{ref} не в стеке: приоритет — у того, что стоит в стеке",
    "priority.not_in_tstack": "{ref} не в стеке команды: приоритет — у того, что стоит в стеке",
    "priority.label_train": "поезд {ref}",
    "priority.label_twin": "{car} (объект {st})",
    "priority.set": "{label}: приоритет P{before} → P{n}",
    "priority.same": "{label}: приоритет P{n} (был тот же)",
    "priority.whole": "приоритет — целое число {min}-{max}, а дано {got}",
    "priority.whole_words": (
        "приоритет — целое число {min}-{max} (10 — самое важное; или высокий 8, обычный 5, потом 2), а дано {got}"
    ),
    "priority.range": "приоритет — {min}-{max} (10 — самое важное), а дано {got}",
    # --- the owner's decisions (decisions.py) ---
    "decisions.all": "все",
    "decisions.head": "## Решения владельца ({n} из {total})",
    "decisions.head_grep": "## Решения владельца ({n} из {total}, по «{grep}»: найдено {found})",
    "decisions.round": "раунд {round}",
    "decisions.round_point": "раунд {round} п. {point}",
    "decisions.links": "связи: {links}",
    "decisions.empty": "(пусто)",
    "decisions.footer": "Пишет их `{depot2} decide`; эта команда только читает (`--grep СЛОВА`, `--limit N`, `--json`).",
    "decisions.bad_limit": "--limit — число от 0",
    # --- the effort (effort.py) ---
    "effort.legend": (
        "Effort — %UW, доля окна расхода; в скобках MTok, млн токенов «эквивалента ввода» (ввод x1, "
        "запись кэша x1.25, чтение кэша x0.1, вывод x5). 1%UW ≈ {per} MTok (usage.mtok_per_pct). "
        "Размеры, %UW: {sizes}."
    ),
    "effort.size_one_of": "размер — один из {sizes} (usage.sizes, в %UW)",
    "effort.bad_mtok": "трудоёмкость — число MTok или диапазон вида 10-13, а дано {got}",
    "effort.est_both": "дайте --est-pct или --est-mtok, не оба",
    "effort.range_train_only": "диапазон — только для оценки самого поезда; вагону или пункту — одно число",
    # --- плагины проекта (hooks.py) ---
    "hooks.no_file": "плагин {plugin}: нет такого файла",
    "hooks.import": "плагин {plugin}: {error}",
    "hooks.bad_entry": "plugins: каждая запись — имя модуля или путь к .py, а дано {got}",
    "hooks.unknown": "неизвестный хук {name} (известны: {known})",
    # --- seeding (seed.py): a spec and the first portrait's prompt ---
    "seed.spec": "# {name} («{full}»)\n\nИз брифа команды ({brief}).\n\n{spec}\n",
    "seed.part_votes": "Твои голоса в бюллетене {file}",
    "seed.part_decisions": "Решения владельца, где упомянут ты ({file})",
    "seed.part_reviews": "Ты в командных обзорах (новые сначала)",
    "seed.part_none": "(нет)",
    "seed.part_cut": "[…код опустил ещё {n} строк…]",
    "seed.past": "# Твоё прошлое",
    "seed.owner_after": "## Что сделал владелец после ставок (ещё не учтено)",
    "seed.task_first": (
        "## Задача: первый автопортрет\nНапиши свой первый автопортрет по спецификации и по своим "
        "прошлым позициям выше."
    ),
    "seed.depot_already": "{root} — уже депо (в его журнале есть записи)",
    "seed.ledger_not_empty": "журнал не пуст; посев запускается один раз",
    "seed.balances_differ": "балансы после посева {got} != ожидаемых {want}",
    "seed.has_portrait": "у {name} уже есть портрет (v{v}); пропущено",
    "seed.rule_first": (
        "Это ПЕРВЫЙ портрет: старого нет. Построй его из описания персонажа, его прошлых позиций и реакций владельца "
        "ниже, чтобы он не был пустым: за что я выступаю, где мне платили или возвращали ставки, мои незакрытые споры."
    ),
    # --- портреты персонажа (persona.py) ---
    "persona.empty": "пустой портрет",
    "persona.differs": "{id}: portrait.md не совпадает с v{v}; заменять не стану",
    "persona.no_index": "{id}: portrait.md есть, а индекса нет",
    "persona.sha": "{id} v{v} не совпадает со своим sha256",
    "persona.sha_en": "{id} v{v}.en не совпадает со своим sha256",
    "persona.not_newest": "{id}: portrait.md — не v{v}",
    "persona.gender_read_back": "{id}: прочитанный род не совпал с записанным",
    # --- the data migrations (migrate.py) ---
    "migrate.old_status.paused": "на паузе",
    "migrate.old_status.done": "прибыл",
    "migrate.skip_status": "{id} «{title}» — {status}: поезда нет",
    "migrate.skip_no_open": "{id} «{title}» — открытых вагонов нет: поезда нет",
    "migrate.why_from_train": "из поезда {id} ({status}) при переходе на треки и поезда",
    "migrate.head_2": "миграция данных депо: схема 1 → 2 (треки и поезда)",
    "migrate.tracks_count": "треки: {tracks} (из {trains} поездов), вагонов {cars}",
    "migrate.trains_count": "поезда: {n}",
    "migrate.train_line": "{name} ← {track} «{title}»: {state}, вагонов {cars}",
    "migrate.no_train": "без поезда: {n}",
    "migrate.nothing": "миграция данных депо: нечего переносить (схема {v}, по {file})",
    "migrate.nothing_no_data": "миграция данных депо: нечего переносить (нет ни trains.json, ни tracks.json, ни прежних очередей: данных со схемой ещё нет)",
    "migrate.import_head": "файлы состояния → база ({db}): документов {docs}, историй {streams} ({rows} строк)",
    "migrate.import_checked": "каждый прочитан из базы и сверен: то же",
    "migrate.in_tree": "{v}, его тексты ещё файлами в дереве депо",
    "migrate.in_files": "{v}, в файлах (до SQLite)",
    "migrate.db_kept": "прежняя база лежит рядом с новой как {kept} (вне git)",
    "migrate.in_old_db": "{v}, в базе схемы хранения {db} (этот depot2 пишет {now})",
    "migrate.db_schema": (
        "база ({db}): схема хранения {old} → {new} ({what}): документов {docs}, историй {streams} ({rows} строк)"
    ),
    "migrate.storage_3": "снимок JSON каждого документа и тело каждого события рядом с его строками",
    "migrate.storage_4": "таблицы текстов, один индекс поиска по записям и текстам",
    "migrate.storage_5": "тело каждого текста хранится один раз по его байтам, копия по другому пути — свой текст над ним",
    "migrate.round_decisions": "раунды прежде называют прочитанный файл решений своим полем записи: {n}",
    "migrate.record_keys": "записи прежде, хранившие текст путём, теперь хранят его ключ: {n}",
    "migrate.tree_met": "файлы дерева депо на местах его текстов, встреченные как в `texts sync`: пришло {n}",
    "migrate.stays": "файл {where} остаётся на месте, его данные в базе: {why}",
    "migrate.stays_no_git": "у депо нет git, и с его диска ничего не уходит",
    "migrate.stays_not_depot": (
        "ни один коммит самого депо не хранит там эти байты (файл человека или изменён после коммита), а уходит "
        "только такой файл"
    ),
    "migrate.files_left": (
        "файлы, которые писало само депо, уходят из дерева одним коммитом (их байты хранит его git): {n}"
    ),
    "migrate.copy_differs": (
        "{where}: файл прежнего вида рядом с базой, а база хранит там другое или ничего: читается база, файл остаётся, "
        "его никто не читает; `{cmd}` выпишет, что хранит база"
    ),
    "migrate.tree_texts": (
        "тексты дерева депо → база ({db}): файлов {files}, текстов {n} (история портрета — версии его текста), каждый "
        "прочитан обратно и сверен байт в байт"
    ),
    "migrate.in_briefs": "{v}, текстов, которые называют записи и настройки, ещё нет в базе",
    "migrate.texts_planned": "тексты, которые называют записи и настройки, попадут в базу (после шагов выше)",
    "migrate.texts_due": "тексты, которые называют записи и настройки, попадут в базу: к импорту {n}",
    "migrate.texts_done": "тексты, которые называют записи и настройки, в базе: импортировано {n}",
    "migrate.texts_refused": "{path}: не импортирован: {why}",
    "migrate.texts": (
        "тексты → база ({db}): текстов {n}, версий {versions}, каждая выгружена снова и сверена байт в байт"
    ),
    "cli.db_export": (
        "выгружено ресурсов базы: {n}, текстов: {texts}, в {dir} (документы JSON, истории JSONL, версии каждого "
        "текста — его байтами)"
    ),
    "migrate.dry_run": "ПРОБНЫЙ ПРОГОН: ничего не записано",
    "migrate.history": (
        "история: {n} строк → tracks-history.jsonl; прежний файл — {hist}, прежний trains.json — {trains}"
    ),
    "migrate.head_3": (
        "миграция данных депо: схема 2 → 3 (оценка вагона по принципам: пункт DoD `legacy_check` → `principles`)"
    ),
    "migrate.legacy_words": "сданные слова «legacy check» сняты с объектов стека: {words}",
    "migrate.legacy_none": "сданные слова «legacy check» сняты с объектов стека: таких нет",
    "migrate.marks_empty": (
        "отметки по принципам — пустые: их прочтёт из PR следующий stack post, merge add или tracks car check --from-pr"
    ),
    "migrate.queue.wishes": "хотелки",
    "migrate.queue.think": "«подумать»",
    "migrate.queue.todo": "todo",
    "migrate.head_4": (
        "миграция данных депо: схема 3 → 4 (приоритет 1-10 у поездов и вагонов в любом виде: поезд, "
        "вагон трека, объект стека и стека команды, хотелка, «подумать», todo; 10 — важнее всего)"
    ),
    "migrate.queue_prio": "{queue}: prio → priority у {n} (high 8, normal 5, later 2; без слова — 5)",
    "migrate.prio_notes": "из заметки «prio: …»: {ids}",
    "migrate.prio_planned": (
        "поезда, вагоны треков, объекты стека и стека команды: приоритет 5 (по умолчанию) — каждому, после шагов выше"
    ),
    "migrate.prio_default": (
        "приоритет 5 (по умолчанию): поездов {trains}, вагонов треков {cars}, объектов стека "
        "{stack}, стека команды {tstack} (объект вагона — как у его вагона)"
    ),
    "migrate.arrivals_by": "{depot2} migrate (схема 5)",
    "migrate.head_5": (
        "миграция данных депо: схема 4 → 5 (вагоны «в пути», слитые мимо мердж-очереди до её последней "
        "выкатки, → «прибыл»)"
    ),
    "migrate.arr_planned": (
        "вагоны «в пути» до последней выкатки — после шагов выше (список: {depot2} migrate --dry-run на схеме 4)"
    ),
    "migrate.arr_last": (
        "последняя выкатка мердж-очереди: #{pr} ({id}), слит {at}; вагонов «в пути» до неё, слитых мимо очереди: {n}"
    ),
    "migrate.arr_none": "выкаток мердж-очереди нет: вагоны «в пути» остаются",
    "migrate.arr_why": "выкачен с #{pr} ({id}, {at}): слит руками раньше (миграция)",
    "migrate.arr_line": "- {car} «{title}» (в пути с {at}) → прибыл: {why}",
    "migrate.arr_left": (
        "остаются «в пути» (слиты после последней выкатки, или их везёт мердж-очередь, или объект в "
        "стеке): {n} — {refs}"
    ),
    "migrate.head_6": (
        "миграция данных депо: схема 5 → 6 (очереди хотелок, «подумать» и todo → одноимённые треки: "
        "открытая запись — вагон там, файлы прежних очередей — архив)"
    ),
    "migrate.queues_none": "очередей хотелок, «подумать» и todo нет: нечего переносить",
    "migrate.queue_line": (
        "{queue}: записей {total} — открытые {n} → вагоны {where} ({prio}); закрытые и взятые "
        "({closed}) остаются в архиве {archive}"
    ),
    "migrate.queue_new_track": "нового трека «{name}»",
    "migrate.queue_old_track": "{id} «{title}»",
    "migrate.new_track": "новый трек",
    "migrate.queue_found": "из них {n} уже вагоны (прерванный прогон): оставлены",
    "migrate.queue_others": "ещё треки с этим именем, оставлены как есть: {ids}",
    "migrate.queue_first": "первые: {list}",
    "migrate.queues_planned": "треки — как они на диске сейчас (шаги выше ещё не записаны)",
    "migrate.queue_by": "{depot2} migrate (схема 6)",
    "migrate.queue_why": "из {id} (прежние очереди → треки)",
    "migrate.queue_track_note": (
        "прежняя очередь {queue} ({prefix}-NNNN), перенесена сюда миграцией данных "
        "(схема 6): имя вагона — номер его записи"
    ),
    "migrate.bit_by": "поднял: {v}",
    "migrate.bit_related": "связано: {v}",
    "migrate.bit_round": "в раунде {v}",
    "migrate.bit_in_pr": "в PR #{v}",
    "migrate.bit_links": "(ссылки: {v})",
    "migrate.err.read_back": "{name}: база читает обратно не те данные, что в файле; ничего не перенесено",
    "migrate.err.cars_differ": "вагоны после миграции не те: потеряны {lost}, изменены {changed}",
    "migrate.err.train_car": "поезд {name}: вагон {ref} — не открытый вагон трека или едет дважды",
    "migrate.err.not_sqlite": "migrate переносит состояние в базу SQLite; хранилище этого депо — другое",
    "migrate.err.queue_riding": (
        "мердж-очередь едет (pid {pid}): её старый код записал бы старый trains.json; остановите её (или дайте "
        "доехать), потом migrate"
    ),
    "migrate.err.not_text": (
        "{name} — не текст ({why}), но лежит там, где депо держит текст в базе: ни одна команда его не прочтёт "
        "(таких файлов: {n}); уберите его из депо или сделайте текстом; ничего не записано"
    ),
    # --- the board (board.py) ---
    "migrate.spend_head": (
        "траты по расшифровкам: ходы, что прежняя запись (один раз, при первой сдаче) не взяла — "
        "продолжения после сдачи — на их вагоны, один раз"
    ),
    "migrate.spend_planned": "траты — после шагов выше ({depot2} migrate --dry-run ещё раз, когда они записаны)",
    "migrate.spend_none": "дописывать нечего: каждый запуск записан по ходам",
    "migrate.spend_same": "дописывать нечего; запусков, которым — только booked_upto: {same}",
    "migrate.spend_total": (
        "вагонов {cars}, запусков {agents}: дописать {mtok}; без недочёта {same} (им — "
        "booked_upto); пропущено {skipped}"
    ),
    "migrate.spend_car": "- {car} «{title}»: +{mtok} — {agents}",
    "migrate.spend_agent": "{id} +{n} ходов после записанных {booked}, {mtok}",
    "migrate.spend_skipped": "пропущено ({n}):",
    "migrate.spend_skip": "- {id} ({car}): {why}",
    "migrate.spend_why": "дочтено по расшифровке",
    "migrate.spend_by": "{depot2} migrate (траты)",
    "migrate.spend_no_log": "расшифровки нет (не привязан)",
    "migrate.spend_lost": "файла расшифровки нет: {path}",
    "migrate.spend_empty": "в расшифровке нет ходов",
    "migrate.spend_short": "в расшифровке {n} ходов, записано {booked}: файл короче записи",
    "migrate.spend_no_car": "вагона {car} нет",
    "migrate.spend_passed": "его запуск продолжен в {to}: остальное пишет та запись",
    "board.kind.car": "вагон",
    "board.kind.stack": "объект стека",
    "board.kind.left": "вышел из стека",
    "board.kind.merge": "PR в мердж-очереди",
    "board.where.slot": "путь",
    "board.where.post": "пост-стек",
    "board.where.queue": "очередь стека",
    "board.where.parked": "запаркован",
    "board.where.track": "на треке",
    "board.where.merge": "мердж-очередь",
    "board.legend": (
        "Колонки — этапы вагона (Kanban); вагон целиком — `{depot2} car show ID`. Лимиты мягкие: сборка — "
        "пути (stack.slots), приёмка — места пост-стека (stack.post_max); их держат и вагоны, что уже "
        "встали в очередь с пути или из пост-стека. Сверх лимита и мимо ворот (DoR — вход в сборку, DoD — "
        "вход в приёмку) — только `--force --why «…»`, в истории этапа — forced (⚑). Документация — "
        "необязательный этап после сборки: держит путь сборки; вагону, которому она нужна (`tracks car "
        "set --docs yes` или строка эскиза «Документация: нужна»), DoD не даёт в приёмку прямо из сборки "
        "— сперва `{depot2} car stage ID docs`. У вагона: «брак N» — возвратов в сборку, «рекламаций N» — "
        "дефектов на проде, «ремонт» — вагон-ремонт (`{depot2} claims`)."
    ),
    "board.why_repair": "ремонт, вне очереди",
    "board.why_autostart": "автозапуск",
    "board.why_train": "поезд {name}",
    "board.slots_free": "### Пути — {used}/{max} (свободно {free})",
    "board.slots_over": "### Пути — {used}/{max} ⚠ сверх лимита",
    "board.slots_full": "### Пути — {used}/{max} (все заняты)",
    "board.slots_table": "| Путь | Вагон | Что | Поезд | Трек | На пути | Ворота дальше |",
    "board.slot_free_row": "| {n} | свободен | — | — | — | — | — |",
    "board.more": "… и ещё {n}",
    "board.next": "Дальше (`{depot2} trains next`): {parts}.",
    "board.next_none": "Дальше (`{depot2} trains next`): никого.",
    "board.heading": "## Доска",
    "board.stages_table": "| Этап | Вагонов | Лимит | Дольше всех на этапе |",
    "board.empty": "(пусто)",
    "board.cars_table": "| Вагон | Приоритет | Что | Поезд | Трек | Размер | Где | На этапе | Ворота дальше |",
    "board.more_limit": "… и ещё {n} (`{depot2} board --limit 0`).",
    "board.next_state.now": "сейчас (свободный путь берёт)",
    "board.next_state.next": "когда освободится путь",
    "board.next_state.gated": "ждут ворот DoR",
    "board.next_state.owner": "ждут слова владельца",
    "board.limit_over": "{what} {used}/{max} ⚠ сверх лимита",
    "board.limit_full": "{what} {used}/{max} (полно)",
    "board.mark_repair": "ремонт",
    "board.mark_repair_of": "ремонт {of}",
    "board.mark_returns": "брак {n}",
    "board.mark_claims": "рекламаций {n}",
    "board.where_in_merge": "мердж-очередь {id}",
    "board.gate_passed": "{name} пройдены",
    "board.summary": (
        "Доска (`{depot2} board`): {counts}; стек — её вид: сборка, документация, проверка, приёмка, "
        "в очереди (мердж-очередь) и очередь стека."
    ),
    # --- returns and claims (claims.py) ---
    "claims.what.car": "вагон",
    "claims.what.culprit": "виновник",
    "claims.what.repair": "ремонт",
    "claims.what.old_culprit": "прежний виновник",
    "claims.no_pr": "#{n}: ни вагона, ни объекта стека с этим PR",
    "claims.bad_ref": "{what} — это st-NNNN, tr-NNNN:N или #PR, не {text}",
    "claims.not_on_prod": (
        "{ref} на этапе «{stage}», не на проде (рекламация — на прибывший вагон; брак до мерджа — "
        "возврат в сборку, «доработать»: {depot2} stack start из пост-стека)"
    ),
    "claims.of_and_bug": "--of {of} — не вагон (st-NNNN, tr-NNNN:N, #PR), и --bug {bug}: баг — один",
    "claims.of_needed": "--of: виновник (st-NNNN, tr-NNNN:N, #PR) или id бага из BUGS.md",
    "claims.no_bug": "нет бага {bug} в {path}",
    "claims.no_bugs": "нет таблицы багов (repair.bugs): {why}",
    "claims.gate": "рекламация",
    "claims.target": "ремонт",
    "claims.title_bug_what": "ремонт: {bug} — {what}",
    "claims.title_bug": "ремонт: {bug}",
    "claims.title_car": "ремонт: {ref} {title}",
    "claims.added_ref": "{id} — ремонт {ref}: голова очереди стека ({n}/{max}), автозапуск да, этап эскиз",
    "claims.added_ref_no_brief": (
        "{id} — ремонт {ref}: голова очереди стека ({n}/{max}), автозапуск да, этап эскиз; "
        "брифа нет — DoR ждёт его ({depot2} stack set {id} --brief …)"
    ),
    "claims.added_noref": (
        "{id} — ремонт (виновник не найден): голова очереди стека ({n}/{max}), автозапуск да, этап эскиз"
    ),
    "claims.added_noref_no_brief": (
        "{id} — ремонт (виновник не найден): голова очереди стека ({n}/{max}), автозапуск "
        "да, этап эскиз; брифа нет — DoR ждёт его ({depot2} stack set {id} --brief …)"
    ),
    "claims.claim_added": "{ref}: рекламация №{n} (ремонт {repair}); рекламаций теперь {claims}",
    "claims.culprit_later": "виновник найдётся — {depot2} repair link {id} --of <st-…|tr-…:N|#PR>",
    "claims.bugs_md": "BUGS.md: в строке {bug}, в «куда», — {id}",
    "claims.forced": "{id}: проверки пройдены с --force ({why}): {gates}",
    "claims.self_repair": "{ref} — сам себе не ремонт",
    "claims.already": "{repair} уже ремонт {of}: рекламация записана",
    "claims.not_repair_car": "{ref} — не вагон-ремонт: что за дефект он починил — --why «…»",
    "claims.dup": "у {of} уже есть рекламация с ремонтом {repair} и этой причиной",
    "claims.move_unmet": "{repair} уже ремонт {old}: перенести рекламацию на {of}",
    "claims.moved": "{old}: рекламация с ремонтом {repair} перенесена на {of}; рекламаций теперь {claims}",
    "claims.linked": "{of}: рекламация №{n} (ремонт {repair}): {why}; рекламаций теперь {claims}",
    "claims.linked_inside": "{of}: рекламация №{n} (ремонт {repair}, внутри вагона): {why}; рекламаций теперь {claims}",
    "claims.by_pre_stage": "stack start (до этапов)",
    "claims.migrated": "брак: returns записан у {n} вагонов (возвратов в сборку {total})",
    "claims.tail_repair": "ремонт {id}",
    "claims.tail_bug": "баг {id}",
    "claims.returns_line": "Брак: возвратов в сборку — {n}; последний {at}: {why}.",
    "claims.claims_head": "Рекламаций: {n}:",
    "claims.repair_fixes": "Ремонт: чинит {of}.",
    "claims.repair_fixes_bug": "Ремонт: чинит {of}, баг {bug} (BUGS.md).",
    "claims.repair_nocul": "Ремонт: виновник не найден ({depot2} repair link {ref} --of …).",
    "claims.repair_nocul_bug": "Ремонт: виновник не найден ({depot2} repair link {ref} --of …), баг {bug} (BUGS.md).",
    "claims.fixes_line": "Чинит рекламации: {list}.",
    "claims.bad_day": "--{name} — дата YYYY-MM-DD, не {text}",
    "claims.period_all": "за всё время",
    "claims.period": "с {since} по {until}",
    "claims.since_start": "начала",
    "claims.until_today": "сегодня",
    "claims.report_head": "## Брак и рекламации — {period}",
    "claims.report_means": (
        "Брак — вагон вернулся в сборку после сдачи (из приёмки, «доработать», или с путей). "
        "Рекламация — дефект на проде после «прибыл»: вагон-ремонт (`{depot2} repair add --of …`)."
    ),
    "claims.report_total": (
        "Итого: брак {returns}, рекламаций {claims} — у {cars} вагонов; ремонтов {repairs} (в работе {open})."
    ),
    "claims.by_tracks": "### По трекам",
    "claims.tracks_table": "| Трек | Вагонов | Брак | Рекламаций |",
    "claims.off_tracks": "вне треков (стек)",
    "claims.cars_head": "### Вагоны",
    "claims.cars_table": "| Вагон | Что | PR | Брак | Рекламаций | Подробно |",
    "claims.det_return": "брак {at}: {why}",
    "claims.det_claim": "рекламация {link}",
    "claims.repairs_head": "### Ремонты",
    "claims.repairs_table": "| Ремонт | Что | Этап | Чинит | Баг (BUGS.md) |",
    "claims.none": "Ни брака, ни рекламаций {period}.",
    # --- the executors' runs (agents.py) ---
    "agents.role.sketch": "эскиз",
    "agents.role.plan": "проект",
    "agents.role.build": "сборка",
    "agents.role.docs": "документация",
    "agents.role.mergefix": "починка к мерджу",
    "agents.role.check": "проверка",
    "agents.state.working": "работает",
    "agents.state.silent": "молчит",
    "agents.state.background": "ждёт фон",
    "agents.state.waiting": "ждёт",
    "agents.state.finished": "закончил",
    "agents.state.stopped": "остановлен",
    "agents.state.unattached": "не привязан",
    "agents.state.lost": "транскрипт не найден",
    "agents.state_means": (
        "работает — новые строки в транскрипте; молчит — ни строки дольше agents.silent_min; ждёт фон — "
        "ход кончен, а своя фоновая работа (тяжёлый прогон, наблюдение) ещё идёт: жив, продолжит, когда она "
        "отчитается; ждёт — "
        "сдал вагон, а взять есть что (agents next) — не прибывший вагон очереди или хвост локомотива; пауза — "
        "`agents pause`: путь за ним, "
        "работы нет до `agents resume`; "
        "закончил — транскрипт закрыт (траты записаны на вагон; «не сведён» — ещё нет: "
        "`agents settle`); остановлен — `agents stop` "
        "(процесс останавливает оркестратор); не привязан — нет `agents attach`"
    ),
    "agents.st_stopped": "остановлен {at}: {why}",
    "agents.st_finished_at": "закончил {at}",
    "agents.st_unattached": "не привязан ({depot2} agents attach {id} <run id>)",
    "agents.st_lost": "транскрипт не найден: {path}",
    "agents.st_finished_by_user": "закончил (остановлен пользователем)",
    "agents.st_silent": "молчит {age}",
    "agents.st_background": (
        "ждёт фон {age}: своих фоновых задач открыто — {n}; продолжит, когда они отчитаются (settle его не закрывает)"
    ),
    "agents.st_unsettled": "{was}, не сведён: на вагон ещё не записано {mtok} — чтение не пишет ({depot2} agents settle)",
    "agents.slot_n": "П{n}",
    "agents.post_n": "ПС{n}",
    "agents.booked_finished": "{id} закончил: на вагон {car} записано {mtok} (всего на вагоне {total})",
    "agents.booked_stopped": "{id} остановлен: на вагон {car} записано {mtok} (всего на вагоне {total})",
    "agents.no_car": "{id}: {mtok} не записано — вагона {car} нет ({why})",
    "agents.booked_more": (
        "{id}: после сдачи ещё ходов {turns} — на вагон {car} дописано {mtok} (всего на вагоне {total})"
    ),
    "agents.role_build_stage": (
        "роль «{role}»: вагон на этапе «{stage}» — в сборку идёт из эскиза, проекта или сборки (запаркованный PR)"
    ),
    "agents.role_docs_stage": (
        "роль «{role}»: вагон на этапе «{stage}», а роль берёт этап «{docs}» (он держит путь "
        "сборки): {depot2} car stage {ref} docs"
    ),
    "agents.role_check_stage": (
        "роль «{role}»: вагон на этапе «{stage}», а роль берёт этап «{check}» (после сборки, на её пути): "
        "{depot2} car stage {ref} check"
    ),
    "agents.check_own_run": (
        "роль «проверка» на {ref}: проверка — свой новый запуск, не новая роль запуска и не вагон в его очереди — {cmd}"
    ),
    "agents.check_rides": (
        "роль «проверка»: {ref} едет с {lead}, а прицепленный вагон проверяют в проверке паровоза: {depot2} "
        "agents start {lead} --role check"
    ),
    "agents.check_no_pr": "роль «проверка»: у {ref} нет PR — проверять нечего",
    "agents.check_run_new": (
        "запуск {run} держит {id} ({car}): проверка {ref} — новый запуск, не тот, что был у другой записи "
        "(возобновлённая сборка, документация, починка)"
    ),
    "agents.role_docs_slot": (
        "роль «{role}»: этап «{docs}» держит путь сборки, а {st} не на пути; на путь — {depot2} "
        "tracks car stack {ref} --start, затем {depot2} car stage {ref} docs"
    ),
    "agents.role_stages": "роль «{role}»: вагон на этапе «{stage}», а роль берёт этапы: {stages}",
    "agents.no_usage": "нет показания окна расхода: --usage X (доля или %), стоп {stop} (usage.stop_at)",
    "agents.no_usage_read": (
        "нет показания окна расхода: agents.usage_cmd его не дал ({why}); --usage X (доля или %), стоп {stop} "
        "(usage.stop_at)"
    ),
    "agents.usage_read": "окно расхода {usage} (прочитано agents.usage_cmd; --usage бьёт его)",
    "agents.usage_cmd_timeout": "нет ответа за {s} с",
    "agents.usage_cmd_failed": "команда не прошла: {why}",
    "agents.usage_cmd_no_number": "в её ответе «{out}» нет числа",
    "agents.over_stop": "окно {usage} ≥ стоп {stop} (usage.stop_at)",
    "agents.busy": "{id} ({role}) уже на вагоне: {words}; закончить — {depot2} agents stop {id} --why «…»",
    "agents.target": "агент: {role}",
    "agents.by_orchestrator": "оркестратор",
    "agents.heading": "## Агенты",
    "agents.none": "Живых агентов нет.",
    "agents.none_live": "Живых агентов нет (`{depot2} agents --all`: все).",
    "agents.table": (
        "| Агент | Вагон | Роль | Кто | Начал | Состояние | Ходов | Потрачено | Последнее действие | Путь |"
    ),
    "agents.forced_mark": "ворота с --force",
    "agents.legend": (
        "Состояние: {means}. Потрачено — по транскрипту (%UW и MTok, как везде); на вагон — по ходам: "
        "по окончании и ещё раз, когда продолжение после сдачи затихло, — ни один ход дважды; у агента с "
        "несколькими вагонами каждый ход — вагону, что был у него в руках (локомотиву — начало и "
        "хвост)."
    ),
    "agents.show_who": "- кто: {by}; начал {at}",
    "agents.show_who_usage": "- кто: {by}; начал {at}; окно при старте {usage} (стоп {stop})",
    "agents.show_forced": "- ворота пройдены с --force ({why}): {gates}",
    "agents.show_state": "- состояние: {text}",
    "agents.show_agent": "- агент {agent}, транскрипт {path}",
    "agents.show_turns": "- ходов: {turns}; потрачено: {spent}",
    "agents.show_turns_booked": "- ходов: {turns}; потрачено: {spent} (записано на вагон)",
    "agents.show_turns_part": (
        "- ходов: {turns}; потрачено: {spent}; на вагон записано {booked}, ещё не записано "
        "{left} (ходов после записи: {n})"
    ),
    "agents.show_ctx": "- контекст: сейчас {now}, пик {max}",
    "agents.ctx_k": "{k} тыс.",
    "agents.ctx_part": "{pct}%",
    "agents.show_stack": "- стек: {slot}",
    "agents.show_files": "- файлы прогона: {folder} (в artifacts.dir)",
    "agents.show_worktree": "- рабочая копия: {path}",
    "agents.show_rules": "- правила: {paths} (rules.files или свой список роли, rules.roles)",
    "agents.show_actions": "Последние действия ({n} из {total}):",
    "agents.cell": "агент {id} ({role}): {state}",
    "agents.cell_last": "агент {id} ({role}): {state}; последнее — {action} ({at})",
    "agents.where_queue": "очередь",
    "agents.st_waiting": "сдал {car}; дальше — {next} ({depot2} agents next {id})",
    "agents.st_given": "ждёт сообщения: {car} отдан в {at} (agents {by})",
    "agents.lead_tail": "снова локомотив {car}, его хвост",
    "agents.booked_part": "{id}: на вагон {car} записано {mtok} за ходов {turns} (всего на вагоне {total})",
    "agents.busy_queued": "{ref} в очереди {id}, не начат: {depot2} agents uncarry {id} {ref} --why «…»",
    "agents.over_ctx": "контекст {now} > потолок {max} (agents.ctx_max): остаток {id} — свежему агенту: {cmd}",
    "agents.own_branch": "{ref}: {what} — не его локомотива ({lead}): у агента одна ветка и один PR",
    "agents.own_branch_b": "ветка {branch}",
    "agents.target_carry": "очередь {id}",
    "agents.target_give": "{ref} ({role})",
    "agents.target_role": "{id}: {role}",
    "agents.took": (
        "{id} берёт запуск {other} ({state}, тот же вагон {car}): пишет с хода {n}; {other} больше не пишет"
    ),
    "agents.moved_why": "переставлен к {id}",
    "agents.say_brief": " Бриф: прочитай командой `{cmd}` (версия {version}).",
    "agents.brief_none": "Брифа нет в базе ({why}): не продолжай без него, скажи оркестратору.",
    "agents.say_rules": "Правила: прочитай каждое командой {cmds}.",
    "agents.say_next": (
        "Следующий вагон: {ref} «{title}» ({role}).{brief} Когда готов — сдай короткий отчёт по нему; "
        "потом получишь следующий (в очереди ещё {left})."
    ),
    "agents.say_tail": "Очередь пройдена: снова локомотив {ref} «{title}» ({role}).{brief} Доведи его и сдай отчёт.",
    "agents.say_role": "{ref} «{title}»: теперь {role}.{brief} Продолжай в том же запуске; в конце сдай отчёт.",
    "agents.show_ctx_cap": "- контекст: сейчас {now}, пик {max}, потолок {cap} (agents.ctx_max)",
    "agents.show_queue": "- вагоны (локомотив {lead}): {items}",
    "agents.show_took": "- запуск взят у {other} с хода {n}",
    "agents.show_passed": "- его запуск продолжен в {to}",
    "agents.state.paused": "пауза",
    "agents.st_paused": "пауза с {at}: {why} — {now} ({depot2} agents resume {id})",
    "agents.paused_rests": "сдал",
    "agents.paused_works": "доводит до коммита",
    "agents.st_handed": "передан {to} {at}: {why}",
    "agents.over_ctx_to": (
        "запуск {id}: контекст {now} > потолок {max} (agents.ctx_max) — остаток свежему агенту (без --to)"
    ),
    "agents.say_pause": (
        "Пауза ({why}): доведи {ref} «{title}» до коммита, запушь и сдай короткий отчёт — что сделано "
        "и что осталось. Нового не начинай; продолжишь по следующему сообщению."
    ),
    "agents.say_resume": (
        "Пауза окончена: продолжай {ref} «{title}» ({role}).{brief} Когда готов — сдай короткий отчёт по нему."
    ),
    "agents.target_resume": "снова {ref} ({role})",
    "agents.target_hand": "остаток {ref} → {to}",
    "agents.fresh": "свежий агент",
    "agents.hand_works": (
        "{id} ещё работает (последняя строка {at}): поставь на паузу и дождись сдачи — {depot2} agents "
        "pause {id} --why «…»"
    ),
    "agents.booked_handed": "{id} передан: на вагон {car} записано {mtok} (всего на вагоне {total})",
    "agents.hand_took": "{id} берёт запуск {other} ({state}): пишет с хода {n}; {other} больше не пишет",
    "agents.hand_item": "{ref} «{title}» ({role})",
    "agents.hand_head": (
        "Ты принимаешь локомотив {lead} «{title}» у {id} ({why}): та же ветка, тот же PR, та же папка прогона."
    ),
    "agents.hand_branch": "Ветка: {branch}{pr}.",
    "agents.hand_files": "Папка прогона: {folder}.",
    "agents.hand_worktree": "Рабочая копия: {path}.",
    "agents.hand_done": "Сданы (их коммиты на ветке, в заголовке каждого — его номер): {cars}.",
    "agents.hand_done_none": "Сданных вагонов пока нет.",
    "agents.hand_on": (
        "В руках: {car}.{brief} Над ним работал {id}, его работа — на ветке: доведи вагон; если он "
        "готов и запушен — сразу сдай короткий отчёт по нему."
    ),
    "agents.hand_next": "В руках: {car}, новый вагон.{brief} Когда готов — сдай короткий отчёт по нему.",
    "agents.hand_tail": "В руках: хвост локомотива, {car}: PR, его проверки, отчёт.",
    "agents.hand_rest": "Дальше, по одному, как их отдаёт оркестратор: {cars}.",
    "agents.hand_lead_tail": "снова локомотив {lead}, его хвост",
    "agents.hand_how": (
        "После каждого вагона: коммиты (его номер в заголовке каждого), пуш, короткий отчёт; потом жди "
        "следующего сообщения. Сам вагон не начинай."
    ),
    "agents.show_paused": "- пауза с {at}: {why} ({by}); {depot2} agents resume {id}",
    "agents.show_hand_from": "- остаток локомотива принят у {other} ({why})",
    "agents.show_hand_to": "- остаток передан {to}",
    "agents.usage_bad": "--usage — доля окна расхода: 0.62, 62 или 62%, дано {text}",
    "agents.usage_range": "--usage — доля окна расхода, 0-100 %, дано {text}",
    "agents.no_agent": "нет агента {id} ({depot2} agents --all)",
    "agents.stack_no_car": "{ref} — не вагон трека: агент работает на вагоне (tr-NNNN:N)",
    "agents.role_one_of": "роль — одна из: {roles}",
    "agents.attach_live": "{id} — {state}: привязывается только живой агент",
    "agents.run_id": "id прогона — буквы и цифры (id прогона у исполнителя), дано {id}",
    "agents.no_file": "нет файла {path}",
    "agents.attached_already": "{id} уже привязан к {run} ({path})",
    "agents.run_held_live": (
        "{run} принадлежит {id}, а {id} жив: сначала остановите его ({depot2} agents stop {id} --why «…») или "
        "дайте новую роль ему самому ({depot2} agents role {id} РОЛЬ)"
    ),
    "agents.run_held_car": (
        "{run} принадлежит {id}, на другом вагоне ({car}): прогон берёт другой вагон через свою очередь "
        "({depot2} agents carry {id} {ref})"
    ),
    "agents.why_needed": "{cmd} требует причину: --why «…»",
    "agents.state_already": "{id} уже {state}",
    "agents.pause_not_live": "{id} — {state}: ставить на паузу нечего",
    "agents.paused_already": "{id} уже на паузе ({why}): {depot2} agents resume {id}",
    "agents.not_paused": "{id} не на паузе ({depot2} agents pause {id} --why «…»)",
    "agents.hand_not_live": (
        "{id} — {state}: передавать нечего — новый прогон на его локомотиве: {depot2} agents start {car} --role R"
    ),
    "agents.hand_next_empty": (
        "с --next передавать нечего: очередь {id} пуста, а его локомотив {car} у него в руках (без --next он "
        "переходит в руках)"
    ),
    "agents.to_itself": "--to — запись другого агента, не сам {id}",
    "agents.to_passed": "{id} передал свой прогон в {to}: --to {to}",
    "agents.to_live": (
        "{id} жив, у него своя работа: --to берёт прогон записи, которая кончилась (finished или stopped)"
    ),
    "agents.to_no_run": "у {id} нет прогона: он ни разу не был привязан",
    "agents.to_no_transcript": "{id}: его лог не найден ({path})",
    "agents.to_works": "прогон {id} сейчас работает (его последняя строка {at}): остальное он возьмёт, когда отдохнёт",
    "agents.passed_on": "{id} передал свой прогон в {to}: давайте работу туда",
    "agents.stopped_new": (
        "{id} остановлен: его прогон берёт новая запись — {depot2} agents start {car} --role R, затем {depot2} "
        "agents attach ag-N {run}"
    ),
    "agents.run_id_ph": "<id прогона>",
    "agents.is_paused": (
        "{id} на паузе ({why}): сначала {depot2} agents resume {id} --usage N, затем {depot2} agents {cmd}"
    ),
    "agents.carry_lead": "{ref} — локомотив {id}: он вернётся к нему в руки после очереди",
    "agents.carry_queued": "{ref} уже в очереди {id}",
    "agents.carry_hands": "{ref} сейчас в руках у {id}",
    "agents.carry_at": "--at — место в очереди, 1-{max}",
    "agents.uncarry_started": (
        "{ref} был в руках у {id}: начатый вагон остаётся с его прогоном (его ходы на нём, его работа — в ветке "
        "прогона)"
    ),
    "agents.uncarry_none": "{ref} нет в очереди {id}",
    "agents.next_arrived": "вагоны его очереди прибыли ({cars})",
    "agents.next_queue_empty": "его очередь пуста",
    "agents.next_lead_arrived": "его локомотив {car} прибыл",
    "agents.next_lead_hands": "его локомотив {car} у него в руках",
    "agents.next_nothing": (
        "{id} давать нечего: {why}, а {lead} — сначала {depot2} agents carry {id} REF, или прогон кончается "
        "своей сдачей"
    ),
    "agents.role_already": "у {id} уже {car} в роли «{role}»",
    # --- the command line (cli.py) ---
    "cli.note_added": "{id}: заметка {n} — {note}",
    "cli.unlock_decision": "Владелец снял замок {lock} ({id}, условие «{condition}»): {reason}",
    "cli.forced": "{id}: ворота пройдены с --force ({why}): {gates}",
    "cli.stage_on_add": (
        "--stage при добавлении — тележка, эскиз или проект (bogie, sketch, project), не «{stage}»; "
        "дальше вагон двигают его команды"
    ),
    "cli.question_open": "{car}: вопрос {n} открыт: {q} (DoR ждёт ответа: {depot2} car answer {id} {n} --answer «…»)",
    "cli.question_closed": "{car}: вопрос {n} закрыт: {answer}",
    "cli.project_required": "{car}: проект обязателен: {why}",
    "cli.project_required_off": "{car}: отметка «проект обязателен» снята",
    "cli.priority_show": "{ref}: приоритет {cell} ({min}-{max}, 10 — важнее всего; по умолчанию {default})",
    "cli.agent_started": (
        "{id} — {role}, {car} ({by}): теперь запусти агента; его id запуска — {depot2} agents attach {id} <run id>"
    ),
    "cli.agent_files": "файлы прогона: {path}",
    "worktree.no_clone": "merge.clone и merge.worktrees не называют главный клон и папку рабочих копий",
    "worktree.bad_branch": "«{branch}» — не имя ветки",
    "worktree.not_a_worktree": "{path} уже есть, и это не рабочая копия: оставлено как есть",
    "worktree.failed": "⚠ рабочая копия не сделана: {why}",
    "worktree.fetch_failed": "⚠ git fetch {remote} {base} не прошёл ({why}): от того, что есть в главном клоне",
    "worktree.made": "рабочая копия: {path} — новая, ветка {branch} от {source}",
    "worktree.there": "рабочая копия: {path} — уже есть (на {branch}), оставлена как есть",
    "worktree.linked": (
        "{dir} → главного клона (ссылка: через неё ничего не ставить; вагон, который меняет {lockfile}, заменяет её "
        "своей установкой — её уберут, когда прогон закончится)"
    ),
    "worktree.link_there": "{dir}: ссылка уже есть, оставлена",
    "worktree.own_there": "{dir}: уже есть, не ссылка — своя установка; её уберут, когда прогон закончится",
    "worktree.no_target": "{dir}: в главном клоне его нет — без ссылки",
    "worktree.lockfile_differs": (
        "{dir}: без ссылки — {lockfile} не как в главном клоне: своя установка; её уберут, когда прогон закончится"
    ),
    "worktree.link_failed": "⚠ {dir}: ссылки нет ({why})",
    "worktree.own_removed": "{id} закончил: его установка {dirs} в {path} убрана (ставится заново по lockfile)",
    "worktree.own_kept": "⚠ {id} закончил: его установка {dir} в {path} осталась ({why})",
    "cli.agent_rules": "правила, из базы: {items}",
    "cli.agent_rule_item": "`{cmd}` (версия {version})",
    "cli.agent_brief": "бриф, из базы: `{cmd}` (версия {version})",
    "cli.agent_brief_none": "⚠ бриф: {why}",
    "cli.agent_rule_not": "правило {path} не передано прогону: {why}",
    "cli.agent_attached": "{id} → {agent} ({path}): {state}, ходов {turns}, потрачено {spent}",
    "cli.agent_stopped": "{id} остановлен ({why}): процесс останавливает оркестратор",
    "cli.agents_settled_none": "сводить нечего: все закончившие прогоны записаны",
    "cli.agent_next": "{id}: {was} сдан; в руках {car} ({role}); в очереди {left}",
    "cli.agent_role": "{id}: {car} — теперь {role} (было: {was})",
    "cli.agent_carried": "{id}: {ref} ({role}) в очереди, {n} из {total}",
    "cli.pr_or_none": "номер PR, его URL (https://github.com/OWNER/NAME/pull/N) или none, а не «{value}»",
    "cli.pr_arg": "номер PR или его URL (https://github.com/OWNER/NAME/pull/N), а не «{value}»",
    "cli.agent_moved": "{ref} ушёл из очереди {other} к {id}",
    "cli.agent_uncarried": "{id}: {ref} убран из очереди ({why}); осталось {left}",
    "cli.agent_say": "сообщение запуску {to} (SendMessage):",
    "cli.agent_say_no_run": "{id} (ещё не привязан)",
    "cli.agent_paused": "{id}: пауза ({why}), путь за ним; работу снова даёт {depot2} agents resume {id} --usage N",
    "cli.agent_paused_rests": "он уже сдал: сообщение не нужно",
    "cli.agent_resumed": "{id}: снова в работе — в руках {car} ({role}); в очереди {left}",
    "cli.agent_handed": (
        "{id} → {to}: остаток локомотива {car} — сдано {done}, в руках {hands}, в очереди {left}; {id} остановлен"
    ),
    "cli.agent_hand_fresh": (
        "сдача для свежего агента (запусти его с этим текстом, затем {depot2} agents attach {id} <id запуска>):"
    ),
    "cli.check_either": (
        "что-то одно: --from-pr (строки из PR), отметка вручную (N ок|не касается|нарушен --why …) или файл "
        "проверяющего (--agent AG --file FILE)"
    ),
    "cli.checks_empty": "третья проверка пуста: принципов с check: true нет ({depot2} principles checks)",
    "in.cli.principle_letter": r"а",
    "cli.no_principle": "принципа {n} нет в третьей проверке; есть: {labels} ({depot2} principles checks)",
    "cli.none_word": "никаких",
    "cli.bad_mark": "отметка — ок, не касается или нарушен (ok, n/a, bad), не «{word}»",
    "cli.mark_by_hand": "{ref}: принцип {label} — {mark} вручную",
    "cli.track_reopened": "{track} открыт снова: он в списках и берёт новые вагоны",
    "cli.mark_by_hand_line": "{ref}: принцип {label} — {mark} вручную: {line}",
    "cli.line_pr_only": "--line, --why и --pr — только с отметкой (N MARK) или с --from-pr",
    "cli.check_agent_file": "--agent AG и --file FILE — вместе, без --line, --pr и --why",
    "cli.check_file_unread": "{path}: не прочитан ({error})",
    "cli.hand_needs_why": (
        "отметка вручную — слово владельца: главнее строки PR и проверяющего, поэтому с причиной — {cmd}"
    ),
    "cli.train_waits": "ждёт: {name} «{title}» — {why}",
    "cli.train_added": "{name} added (position {n}, «дизайн», {prio})",
    "cli.web_port": "error: {name} web: порт {port} не открыть: {err}",
    "cli.web_url": "{name}: {url} — только показ, без авторизации, только этот компьютер; Ctrl+C — стоп",
    "cli.web_hosts": "{name}: и по именам из web.hosts (этот же компьютер): {urls}",
    "cli.web_bad_host": "warning: web.hosts: не имя хоста, пропущено: {bad}",
    "cli.web_resumed": "{name}: перезапущен на новом коде ({code})",
    "cli.web_restart": "{name}: код изменился — перезапускаюсь",
    "cli.import_dry": (
        "ПРОБНЫЙ ПРОГОН: импортировал бы принципов: {n} из {file}; сборка совпадает с файлом строка в строку "
        "(строк: {lines}), но баннер «Собран из депо» и заголовки разделов — сегодняшними словами"
    ),
    "cli.principle_replaced": "{id} → заменён by {by}",
    "cli.principle_dropped": "{id} → снят",
    "cli.queues_migrate_dry": "ПРОБНЫЙ ПРОГОН: перенёс бы {n} записей и объектов",
    "cli.queues_migrate": "перенесено: {n} записей и объектов",
    "cli.migrate_manual": (
        "депо ждёт migrate: его данные — схема {old}, этот depot2 читает {new}, а migrate.auto выключен: ничего не "
        "записано. `{depot2} migrate --dry-run`, затем `{depot2} migrate` (шаг человека), затем команду ещё раз"
    ),
    "cli.migrate_pending": (
        "депо ждёт migrate: его данные — схема {old}, этот depot2 читает {new}. Чтение ничего не "
        "пишет и до тех пор ничего не показывает: `{depot2} migrate` или любая пишущая команда "
        "сначала приводят данные к сегодняшнему виду"
    ),
    "cli.train_state_arrived": (
        "arrived (прибыл) не достигается через trains state: {depot2} trains done NAME (каждый вагон влит или снят; "
        "мимо ворот — --force --why «…»)"
    ),
    "cli.train_state_scrapped": (
        "scrapped (списан) не достигается через trains state: {depot2} trains drop NAME --why «…»"
    ),
    "cli.train_state_bad": (
        "поезд переходит в design, impl или merge (дизайн, имплементация, мердж-очередь), получено {text}; прибывает "
        "по {depot2} trains done NAME, списывается по trains drop NAME --why «…»"
    ),
    # --- справка командной строки (cli.py; язык конфига читается до сборки парсера) ---
    "cli.help.queues_json": "записи как данные (вкладка веба «Очереди»)",
    "cli.help.car_docs": (
        "нужна документация: с yes он идёт в приёмку только через этап «документация» (car stage REF docs); главнее "
        "строки эскиза «Документация: нужна»"
    ),
    "cli.help.car_stack": (
        "поставить вагон в стек агентов (связанно); --start: сразу на свободный путь (вагон живого поезда — его "
        "поезд в «имплементации», в пределах его путей)"
    ),
    "cli.help.car_check": (
        "его отметки по принципам и скан депо над головой его PR: напечатать; --from-pr читает «Проверку по "
        "принципам» его PR (и сканирует голову заново, если скана нет, он устарел или ошибся); --agent AG --file "
        "FILE подаёт отметки свежего проверяющего (этап «проверка»); N MARK --why ставит одну вручную (слово "
        "владельца: главнее строки PR и проверяющего)"
    ),
    "cli.help.check_rest": "номер принципа и ок | не касается | нарушен (ok, n/a, bad)",
    "cli.help.trains": (
        "поезда (trains.json): именованные составы вагонов — дизайн, имплементация, мердж-очередь; без действия — "
        "напечатать"
    ),
    "cli.help.trains_add": "новый поезд, в «дизайне»",
    "cli.help.owner_word": "его путь в «имплементацию» — слово владельца",
    "cli.help.owner_word_set": "yes (как флаг на add) или no: его путь в «имплементацию» — слово владельца",
    "cli.help.trains_next": (
        "что свободный путь берёт сейчас: ремонт вне очереди, затем поезда в «имплементации» по приоритету (их "
        "вагоны, прошедшие DoR), затем очередь стека с autostart"
    ),
    "cli.help.car": "один вагон (tr-NNNN:N или st-NNNN): его этап, show, открытые вопросы, обязательный этап «проект»",
    "cli.help.stage_by": "кто (по умолчанию car stage), например «владелец»",
    "cli.help.answer_by": "чей ответ, например «владелец»",
    "cli.help.needs_project": (
        "этап «проект» обязателен (модель данных, сервер, приватность и политика; размер L — сам по себе): его "
        "требует DoR"
    ),
    "cli.help.needs_why": "почему, например «схема данных»",
    "cli.help.board_view": "stack: вид стека (сборка, документация, проверка, приёмка, в очереди, очередь): stack --md",
    "cli.help.repair": (
        "брак и рекламации: рекламация на вагон в продакшене и его вагон ремонта (repair add --of …), виновник, "
        "найденный позже (repair link)"
    ),
    "cli.help.repair_title": "по умолчанию «ремонт: <виновник или баг>»",
    "cli.help.repair_by": "кто (по умолчанию repair add), например «владелец»",
    "cli.help.claims": "брак и рекламации: какие треки и вагоны их дали, за период",
    "cli.help.agents_settle": (
        "записать на вагоны прогоны, что кончились (журнал говорит, что они закончили), и отдыхающие возобновлённые, "
        "и закоммитить; чтение (agents, agents show) ничего не пишет"
    ),
    "cli.help.agents_start": (
        "ворота (роль и этап вагона, стоп окна расхода, один живой агент на вагон; сборка — её путь или DoR, затем "
        "на путь; документация — этап «документация», на пути сборки; проверка — этап «проверка», вагон с PR, новый "
        "запуск), затем ag-NNNN: id, первая строка; затем папка прогона (artifacts.dir) и правила сборщиков "
        "(rules.files), чтобы отдать прогону; у проверки — её PR, голова, бриф, строки автора, принципы и как подать"
    ),
    "cli.help.agents_role": (
        "этапы, которые она берёт: sketch — тележка, эскиз; plan — эскиз, проект; build — свой вагон на пути или на "
        "путь через DoR; docs — документация (на пути сборки: сначала car stage REF docs); mergefix — приёмка, в "
        "очереди; check — проверка (новый запуск: только agents start)"
    ),
    "cli.help.agents_by": "кто запускает (по умолчанию orchestrator)",
    "cli.help.agents_stop_by": "кто останавливает (по умолчанию orchestrator)",
    "cli.help.agents_next": (
        "вагон в руках сдан (его окно закрыто, ходы записаны), выдаётся следующий: первый из очереди, после очереди "
        "— снова его локомотив (хвост); ворота старта (окно, потолок контекста agents.ctx_max; вагон из очереди — "
        "его роль и DoR, второй агент, одна ветка); печатает сообщение для прогона"
    ),
    "cli.help.agents_carry": (
        "вагон в очередь агента (вагон, который у другого живого агента только в очереди, переходит сюда); его "
        "собственные ворота — на agents next"
    ),
    "cli.help.agents_carry_role": "его роль (по умолчанию — нынешняя роль агента)",
    "cli.help.agents_uncarry": "не начатый вагон — из очереди агента, с причиной",
    "cli.help.agents_role_cmd": (
        "тот же агент, тот же вагон (тот, что в руках), новая роль — эскиз, затем его сборка — через ворота этой "
        "роли; печатает сообщение для прогона"
    ),
    "cli.help.agents_give_by": "кто выдаёт (по умолчанию orchestrator)",
    "cli.help.agents_set": (
        "поправить запись прогона: его окно расхода при старте (--usage), с причиной; история хранит прежнее"
    ),
    "cli.arg.agents.set.usage": "окно при его старте: 0.62, 62 или 62%%",
    "cli.help.agents_set_why": "почему запись поправлена (в её историю)",
    "cli.agent_set_usage": "{id}: окно при старте {usage} (было {was}; история хранит прежнее)",
    "cli.help.agents_pause": (
        "агент ничего не получает до agents resume, путь за ним: вагон в руках он доводит до коммита, пушит и сдаёт; "
        "печатает сообщение для прогона, когда тот работает"
    ),
    "cli.help.agents_pause_by": "кто ставит на паузу (по умолчанию orchestrator)",
    "cli.help.agents_resume": (
        "агент с паузы снова получает вагон в руках, через ворота agents next (окно, потолок контекста; вагон из "
        "очереди — его роль и DoR); печатает сообщение для прогона"
    ),
    "cli.help.agents_hand": (
        "остаток его локомотива, целиком, другому агенту: новая запись на том же локомотиве, ветке и папке прогона, "
        "со сданными вагонами, вагоном в руках и остатком очереди; старая остановлена, её расход записан; печатает "
        "передачу"
    ),
    "cli.help.agents_hand_to": (
        "запись, чей прогон берёт его (закончена или остановлена; отдыхает); по умолчанию — свежий агент, "
        "связывается позже"
    ),
    "cli.help.agents_hand_next": "вагон в руках сдан (как его берёт agents next): новая запись получает следующий",
    "cli.help.agents_hand_why": "почему передаётся (хранится в истории; с --force — и почему мимо ворот)",
    "cli.help.principles_checks": "три проверки: слова владельца, «Сверка с кодом», принципы с check",
    "cli.help.merge_word": "слова владельца, дословно (например «мердж»)",
    "cli.help.merge_handoff": (
        "влитый PR, чья поездка не кончилась, больше не наблюдается: его деплой едет со следующим мерджем (он "
        "остаётся «в пути», пока тот не прибудет)"
    ),
    "cli.help.merge_rerun": "gh run rerun --failed для прогона, который GitHub не запустил («ждёт GitHub»)",
    # --- справка командной строки по командам (cli.py: cli.cmd.<команда>, cli.arg.<команда>.<опция>; argparse читает в них %% и %(default)s) ---
    "cli.arg.force.why": "почему мимо ворот (с --force)",
    "cli.arg.dod.heavy": "Heavy (полный прогон тестов на другой машине): green, red, local, n/a или словами",
    "cli.arg.dod.scan": (
        "скан приватности: clean (последняя строка CLEAN), dirty или словами; при gates.principles_by: check "
        "вместо них засчитывается скан депо над головой PR"
    ),
    "cli.arg.dod.shots": "скриншоты: yes (просмотрены), n/a (смотреть нечего) или словами",
    "cli.arg.take.n": "имя нового вагона (по умолчанию — следующий свободный номер; занятое отклоняется)",
    "cli.arg.take.size": "размер нового вагона, ключ usage.sizes (doc S M L)",
    "cli.arg.take.title": "заголовок нового вагона (по умолчанию — заголовок записи)",
    "cli.arg.effort.size": "ключ usage.sizes (doc S M L), в %%UW",
    "cli.arg.effort.est-pct": "ожидаемые затраты в %%UW (вместо размера)",
    "cli.arg.effort.est-mtok": "… или в MTok",
    "cli.arg.effort.spent-mtok": "расход в MTok (входной эквивалент, взвешенный по цене)",
    "cli.arg.effort.transcript": "… или сумма по транскрипту агента (.jsonl или .output задачи)",
    "cli.arg.state": "папка состояния (по умолчанию %(default)s)",
    "cli.arg.set": "переопределить значение конфига на этот запуск, например stack.slots=6",
    "cli.cmd.db": "хранилище SQLite: осмотр и резервная копия",
    "cli.cmd.db.status": "состояние хранилища и индексов",
    "cli.cmd.db.backup": "записать согласованный снимок базы в новый файл",
    "cli.arg.db.backup.target": "новый файл копии",
    "cli.cmd.db.check": "проверка целостности базы и внешних ключей",
    "cli.cmd.db.export": "каждый ресурс базы — в новую папку файлами прежнего вида (JSON, JSONL)",
    "cli.arg.db.export.target": "новая папка (её не должно быть)",
    "cli.cmd.search": "поиск FTS5 по записям и текстам или, если явно включён, векторный",
    "cli.arg.search.query": "слова или фразы в кавычках",
    "cli.arg.search.type": "тип сущности (car, track, train, wish, decision…) или вид текста (brief, doc…)",
    "cli.arg.search.stage": "этап жизненного цикла или статус",
    "cli.arg.search.limit": "результатов на страницу, 1..100 (по умолчанию 20)",
    "cli.arg.search.offset": "сколько результатов пропустить (по умолчанию 0)",
    "cli.arg.search.vector": "искать по эмбеддингам, а не FTS5",
    "cli.arg.search.rebuild": "пересобрать производные поисковые индексы",
    "cli.arg.search.embeddings": "с --rebuild: обновить ожидающие эмбеддинги",
    "cli.cmd.round": "провести раунд команды",
    "cli.arg.round.kind": "обязателен, кроме --resume",
    "cli.arg.round.brainstorm": "brainstorm: одобренная запись, которую провести (bs-NNNN)",
    "cli.arg.round.input": "файл вопросов (ballot), темы (discuss), заметок (review)",
    "cli.arg.round.context": "ещё один файл в пакет (можно несколько раз)",
    "cli.arg.round.since": "review: PR, влитые после этого времени ISO (по умолчанию — после прошлого ревью)",
    "cli.arg.round.pr": "review: ОДИН PR (gh pr view: тело и файлы) вместо мерджей",
    "cli.arg.round.only": "соло-раунд: ОДИН персонаж (id или имя); первый круг и проход ставок, без дебатов",
    "cli.arg.round.item": "запись командного стека, которую проводит раунд: в неё пишутся раунд и его цена",
    "cli.arg.round.resume": (
        "продолжить раунд, прерванный фатальной ошибкой или чей процесс умер на ходу: сохранённые ответы остаются, "
        "зовутся только недостающие (брейншторм, чей процесс умер: вместо этого возвращается его взнос)"
    ),
    "cli.arg.round.dry-run": "без вызовов модели: размеры промптов и план",
    "cli.cmd.report": "пересобрать report.md раунда из сохранённых данных (без вызова модели)",
    "cli.arg.report.round": "например 2031-04-02-discuss-2",
    "cli.cmd.payout": "записать выплату владельца",
    "cli.arg.payout.settles": "закрыть ожидающую запись (pend-NNNN) этой выплатой",
    "cli.cmd.fine": "штраф владельца: снять n токенов (не ниже нуля)",
    "cli.arg.fine.character": "персонаж или 'all'",
    "cli.cmd.refund": (
        "вернуть открытые ставки старого раунда (решение владельца); --auto: вернуть их так, как это делает раунд в "
        "конце"
    ),
    "cli.arg.refund.reason": "обязательна, кроме --auto",
    "cli.arg.refund.auto": (
        "только all: auto_refund каждой открытой ставки раунда (не действие владельца, без рефлексии)"
    ),
    "cli.cmd.forfeit": "закрыть открытые ставки старого раунда, которые владелец НЕ возвращает",
    "cli.cmd.brainstorm": "брейншторм команды: список или отмена того, что не проводился",
    "cli.cmd.brainstorm.list": "одобренные (--all: и проведённые, проваленные, отменённые)",
    "cli.cmd.brainstorm.cancel": "не проводился: каждый взнос возвращается (brainstorm_refund)",
    "cli.cmd.orders": "очередь заказов на замеры и прогоны",
    "cli.arg.orders.all": "и закрытые",
    "cli.cmd.order": "заказ: done (оркестратор выполнил) или settle (решает владелец)",
    "cli.cmd.order.done": "записать результаты (копируются в orders.results_dir/<id>/)",
    "cli.cmd.order.settle": "moved = цена назад + 1; burn = ничего; refund = цена назад",
    "cli.cmd.stack": "пути агентов, пост-стек и очередь (stack.json); без действия — напечатать",
    "cli.arg.stack.md": "таблица markdown (по умолчанию)",
    "cli.cmd.stack.add": "в очередь",
    "cli.arg.stack.add.at": "место в очереди, с 1",
    "cli.arg.stack.add.autostart": (
        "освободившийся путь берёт его сам (trains next); по умолчанию no — слово владельца, stack start"
    ),
    "cli.arg.stack.add.stage": "первый этап: bogie, sketch или project (по умолчанию sketch с --brief, иначе bogie)",
    "cli.cmd.stack.start": (
        "очередь → путь (что бы ни говорил autostart; отложенный объект возвращается); пост-стек → путь или голова "
        "очереди (назад в работу); отклоняется для объекта влитого или снятого вагона"
    ),
    "cli.arg.stack.start.reason": "почему возвращается (из пост-стека — слово владельца)",
    "cli.cmd.stack.post": (
        "путь → пост-стек: PR готов (CI зелёный) и ждёт только мерджа владельца; путь свободен (stack.post_max, 4); "
        "отклоняется для объекта влитого или снятого вагона"
    ),
    "cli.arg.stack.post.ci": "CI PR, каким его видели последним (по умолчанию записанный, иначе green)",
    "cli.cmd.stack.set": "изменить поля объекта",
    "cli.arg.stack.set.ci": "CI PR, каким его видели последним: green, red, pending или словами (с отметкой времени)",
    "cli.arg.stack.set.note": "дописать датированную строку в заметки объекта (их показывает веб)",
    "cli.cmd.stack.move": "переставить в очереди",
    "cli.cmd.stack.take": (
        "объект, который не вагон, становится новым вагоном трека и остаётся на месте как объект вагона (его этап, "
        "бриф, PR, размер; откуда: st-NNNN)"
    ),
    "cli.arg.stack.take.to": "tr-NNNN",
    "cli.cmd.stack.done": "влит, закрыт или снят: уходит из стека (объект вагона трека — обязательно --car)",
    "cli.arg.stack.done.car": (
        "чем он становится; обязательно для объекта вагона трека (никогда не угадывается): merged, dropped или back "
        "(вагон без PR возвращается на трек как был, связь со стеком снята)"
    ),
    "cli.cmd.stack.park": (
        "ждущий PR освобождает путь: объект вагона возвращается на трек (статус pr, PR сохранён); любой другой "
        "объект → голова очереди"
    ),
    "cli.cmd.stack.unlock": "снять блокировку: --met (условие выполнено) или --owner",
    "cli.cmd.ballots": "очередь бюллетеней владельца (ballots.json); без действия — напечатать",
    "cli.arg.ballots.all": "и отвеченные, и снятые",
    "cli.cmd.ballots.add": "раунд, который уже есть",
    "cli.cmd.ballots.done": "владелец ответил",
    "cli.cmd.ballots.drop": "снят без ответа",
    "cli.cmd.tstack": "командный стек (team-stack.json): каждое обращение к команде; без действия — напечатать",
    "cli.cmd.tstack.add": "в командную очередь",
    "cli.arg.tstack.add.input": "файл темы, вопросов или заметок",
    "cli.arg.tstack.add.who": "all (по умолчанию) или один персонаж: соло-раунд",
    "cli.cmd.tstack.start": "очередь → командный путь (печатает команду запуска)",
    "cli.cmd.tstack.set": "изменить поля записи",
    "cli.arg.tstack.set.cost": "устарело: ≈$ раунда, читается как --spent-mtok по usage.usd_per_mtok",
    "cli.cmd.tstack.move": "переставить в командной очереди",
    "cli.cmd.tstack.done": "уходит из командного стека",
    "cli.cmd.tstack.take": (
        "запись командной очереди становится новым вагоном трека (тележка, откуда: tm-NNNN) и уходит из командного "
        "стека; запись на командном пути отклоняется (её раунд идёт)"
    ),
    "cli.cmd.tracks": "треки (tracks.json): темы и их вагоны; без действия — напечатать",
    "cli.arg.tracks.all": "и готовые треки (все вагоны закрыты), и закрытые",
    "cli.cmd.tracks.add": "новый трек (тема)",
    "cli.arg.tracks.add.est-pct": "собственная оценка трека в %%UW (число или диапазон вроде 8-11)",
    "cli.arg.tracks.add.est-mtok": "… или в MTok (число или диапазон вроде 100-130)",
    "cli.arg.tracks.add.at": "место в списке, с 1",
    "cli.cmd.tracks.set": "изменить трек",
    "cli.arg.tracks.set.est-pct": "%%UW, число или диапазон; 'none' очищает",
    "cli.arg.tracks.set.est-mtok": "MTok, число или диапазон; 'none' очищает",
    "cli.arg.tracks.set.at": "передвинуть в списке",
    "cli.cmd.tracks.close": (
        "закрыть трек без открытых вагонов: уходит из списков (--all его показывает), новых вагонов не берёт; "
        "--archive сначала переносит его вагоны в архивный трек"
    ),
    "cli.arg.tracks.close.why": "причина, хранится на треке и в истории",
    "cli.arg.tracks.close.archive": (
        "сначала перенести вагоны в архивный трек (tracks.archive), каждый со своей историей, старая ссылка его "
        "находит: все или ни одного"
    ),
    "cli.cmd.tracks.reopen": "снова открыть закрытый трек: возвращается в списки, берёт новые вагоны",
    "cli.arg.tracks.reopen.why": "причина, хранится в истории",
    "cli.cmd.tracks.import": "разово: треки из JSON, который пишет оркестратор",
    "cli.arg.tracks.import.dry-run": "напечатать таблицы, ничего не писать",
    "cli.cmd.tracks.car": "вагоны трека: add, set, move, stack, carry, uncarry, check",
    "cli.cmd.tracks.car.add": "новый вагон в конец (или --at N)",
    "cli.arg.tracks.car.add.n": "его имя на треке (по умолчанию — следующий номер)",
    "cli.arg.tracks.car.add.after": "вагон этого трека (2, B2a), tr-NNNN:car, tr-NNNN, st-/tm-, #PR",
    "cli.arg.tracks.car.add.spent-mtok": "фактический расход, в MTok",
    "cli.arg.tracks.car.add.status": "первый статус (по умолчанию waiting)",
    "cli.arg.tracks.car.add.stage": "первый этап: bogie, sketch или project (по умолчанию — по статусу и брифу)",
    "cli.arg.tracks.car.add.note": "первая заметка, датированная строка (где найден, версия, кем)",
    "cli.cmd.tracks.car.set": "изменить вагон (tr-NNNN:N)",
    "cli.arg.tracks.car.set.note": "дописать датированную строку в заметки вагона",
    "cli.arg.tracks.car.set.note-replace": "заменить все строки заметок этой ('' очищает)",
    "cli.arg.tracks.car.set.status": (
        "вручную, для вагона без объекта в стеке; отклоняется, пока объект там (команды стека двигают оба: stack "
        "done --car, stack start, stack park)"
    ),
    "cli.arg.tracks.car.set.st": (
        "связать вагон с объектом стека: только когда его собственный ушёл из стека, и никогда — с объектом другого "
        "вагона"
    ),
    "cli.cmd.tracks.car.move": (
        "его место на треке (--at K); или на другой трек (--to tr-NNNN) или под другое имя (--n NEW), со всей "
        "историей, старая ссылка его находит"
    ),
    "cli.arg.tracks.car.move.at": "место в списке трека (с --to — в списке нового)",
    "cli.arg.tracks.car.move.to": (
        "трек, куда он идёт, tr-NNNN; отклоняется для вагона в пути или с PR в мердж-очереди, и для прибывшего — "
        "кроме архивного трека (tracks.archive)"
    ),
    "cli.arg.tracks.car.move.n": (
        "новое имя (по умолчанию с --to — прежнее, если там свободно; в архив — номер старого трека и имя, 0007-5)"
    ),
    "cli.arg.tracks.car.move.why": "причина, хранится на вагоне, на старом месте и в истории",
    "cli.arg.tracks.car.carry.ref": "локомотив, tr-NNNN:N",
    "cli.arg.tracks.car.carry.cars": "вагоны, которые он тянет, tr-NNNN:N, по порядку",
    "cli.arg.tracks.car.carry.at": "их место в сцепке, 1 = первый (по умолчанию — в конец)",
    "cli.arg.tracks.car.carry.dry-run": "только ответ («тянет» или «не потянет: почему»), ничего не пишется",
    "cli.arg.tracks.car.carry.by": "кто сцепляет (история это хранит)",
    "cli.arg.tracks.car.uncarry.car": "вагон, который он тянет",
    "cli.arg.tracks.car.uncarry.by": "кто расцепляет (история это хранит)",
    "cli.arg.tracks.car.check.ref": "tr-NNNN:N или объект стека st-NNNN (вагона, иначе его собственный)",
    "cli.arg.tracks.car.check.line": "слова отметки (как сделано; что нарушено и что взамен)",
    "cli.arg.tracks.car.check.why": "почему отметка вручную (обязательно с N MARK): её хранит строка истории",
    "cli.arg.tracks.car.check.agent": "запуск проверяющего (ag-NNNN, роль check), который подаёт отметки из --file",
    "cli.arg.tracks.car.check.file": "файл проверяющего: раздел «Проверка по принципам», читается как в теле PR",
    "cli.arg.tracks.car.check.from-pr": "прочитать раздел PR в отметки",
    "cli.arg.tracks.car.check.pr": "с --from-pr: этот PR вместо PR вагона",
    "cli.cmd.track": "один трек: его вагоны",
    "cli.arg.trains.all": "и прибывшие, и списанные",
    "cli.arg.trains.add.name": "имя: slug, например search-v1",
    "cli.arg.trains.add.car": "вагон tr-NNNN:N, по порядку (можно несколько раз)",
    "cli.arg.trains.add.after": "трек tr-NNNN, вагон tr-NNNN:N, имя поезда, st-/tm-NNNN или #PR (можно несколько раз)",
    "cli.arg.trains.add.not-before": "например 2031-04-08T15:00 (местное время)",
    "cli.arg.trains.add.when": "условие старта словами (показывается, не проверяется)",
    "cli.arg.trains.add.lines": "max N (по умолчанию trains.default_slots) или all-free",
    "cli.arg.trains.add.est-pct": "собственная оценка поезда в %%UW (число или диапазон вроде 8-11)",
    "cli.cmd.trains.set": "изменить поезд",
    "cli.arg.trains.set.name": "переименовать (правила старта, что его называют, следуют за ним)",
    "cli.arg.trains.set.no-after": "очистить список after (до любого --after)",
    "cli.arg.trains.set.not-before": "'none' очищает",
    "cli.arg.trains.set.at": "передвинуть в очереди",
    "cli.cmd.trains.state": (
        "перевести: design|impl|merge — вперёд через ворота, назад (merge → impl → design) без ворот; прибывает по "
        "`trains done`, списывается по `trains drop`"
    ),
    "cli.arg.trains.state.to": "design, impl или merge",
    "cli.arg.trains.state.word": (
        "merge: слова владельца (дословно): PR каждого открытого вагона идёт в мердж-очередь, все или ни один "
        "(каждый вагон сначала проверяется, как проверяет `merge add`)"
    ),
    "cli.cmd.trains.done": "каждый вагон влит или снят: поезд прибыл",
    "cli.cmd.trains.drop": "списать: открытые вагоны остаются на своих треках",
    "cli.arg.trains.next.json": "данные в JSON (и `trains --json next`; README «Tracks and trains»)",
    "cli.cmd.trains.car": "вагоны поезда: add, move, drop (вагон остаётся на треке)",
    "cli.cmd.trains.car.add": "вагон tr-NNNN:N в конец (или --at N)",
    "cli.cmd.trains.car.move": "его место в поезде",
    "cli.cmd.trains.car.drop": "из поезда",
    "cli.cmd.train": "один поезд: его вагоны по порядку",
    "cli.cmd.migrate": (
        "привести данные депо к сегодняшнему виду, один раз (схема 1 → 6: треки и поезда, отметки по принципам, "
        "приоритеты, вагоны, влитые вручную до последней поездки мердж-очереди → прибыл, очереди пожеланий, подумать "
        "и todo → треки с этими именами; любая команда сначала делает это); затем, только здесь: расход транскриптов "
        "прогонов, пропущенный прежними записями, записывается на вагоны один раз (с пометкой «дочитано из "
        "транскрипта»)"
    ),
    "cli.arg.migrate.dry-run": "сказать, что сделала бы, ничего не писать",
    "cli.cmd.priority": (
        "приоритет 1-10 (10 — самый важный, по умолчанию 5) поезда или вагона в любом виде: напечатать или задать "
        "(то же, что --priority N на его set). Свободный путь берёт поезда по нему, затем вагоны (trains next)"
    ),
    "cli.arg.priority.id": (
        "имя поезда, tr-NNNN:N, st-/tm-NNNN (вагон и его живой объект стека — один вагон: получают оба)"
    ),
    "cli.arg.priority.n": "1-10 (и P7; high|normal|later = 8 / 5 / 2); без него — напечатать",
    "cli.cmd.car.stage": "сменить этап по маршруту; переходы, которые делает команда, отклоняются — с её именем",
    "cli.arg.car.stage.id": "st-NNNN или tr-NNNN:N",
    "cli.arg.car.stage.stage": (
        "bogie sketch project build docs check acceptance queued rolling arrived scrapped (или русское имя); build "
        "⇄ docs и вход в check — собственные переходы car stage, на пути; при входе в check депо сканирует голову "
        "PR (gates.principles_by: check)"
    ),
    "cli.arg.car.stage.why": "причина; обязательна для шага назад и для scrapped",
    "cli.arg.car.stage.force": "поправка мимо маршрута и переходов команд (с --why; записывается как forced)",
    "cli.cmd.car.show": "его этап, куда можно, следующие ворота, история",
    "cli.arg.car.show.json": "стабильный формат (README «JSON formats»)",
    "cli.cmd.car.ask": "открытый вопрос: DoR ждёт ответа",
    "cli.arg.car.ask.text": "вопрос, словами",
    "cli.arg.car.ask.by": "кто спрашивает (по умолчанию car ask)",
    "cli.cmd.car.answer": "закрыть открытый вопрос ответом",
    "cli.arg.car.answer.n": "номер вопроса",
    "cli.arg.car.needs-project.off": "больше не обязателен",
    "cli.cmd.board": (
        "доска: каждый живой вагон в колонке своего этапа (Канбан), лимиты колонок и следующие ворота; --view stack "
        "— таблица стека"
    ),
    "cli.arg.board.md": "markdown (по умолчанию)",
    "cli.arg.board.all": "и прибывшие, и списанные вагоны",
    "cli.arg.board.limit": "сколько вагонов показывать в колонке в --md (0 — все)",
    "cli.cmd.repair.add": (
        "рекламация: новый вагон ремонта (kind repair) в голову очереди стека, autostart, вне очереди; рекламаций "
        "виновника += 1"
    ),
    "cli.arg.repair.add.of": (
        "виновник: st-NNNN, tr-NNNN:N или #PR; или id бага в BUGS.md, когда виновник ещё не известен"
    ),
    "cli.arg.repair.add.bug": "id бага в BUGS.md, с виновником в --of",
    "cli.arg.repair.add.brief": "бриф ремонта (без него DoR ждёт)",
    "cli.arg.repair.add.size": "S, M или L",
    "cli.arg.repair.add.why": "в чём брак (причина рекламации); с --force — почему мимо проверок",
    "cli.arg.repair.add.force": (
        "мимо проверок (виновник не в продакшене, бага нет в BUGS.md): только с --why, записывается как forced"
    ),
    "cli.cmd.repair.link": (
        "виновник ремонта, найденный позже; или брак, починенный внутри другого вагона (--why: что это было): "
        "рекламаций виновника += 1"
    ),
    "cli.arg.repair.link.repair": "ремонт: st-NNNN, tr-NNNN:N или #PR",
    "cli.arg.repair.link.of": "виновник: st-NNNN, tr-NNNN:N или #PR",
    "cli.arg.repair.link.why": "в чём был брак (обязательно, когда ремонт — не вагон ремонта)",
    "cli.arg.repair.link.by": "кто (по умолчанию repair link)",
    "cli.arg.repair.link.force": (
        "мимо проверок (виновник не в продакшене, ремонт переходит к другому виновнику): только с --why, записывается"
    ),
    "cli.arg.claims.since": "с этого дня, YYYY-MM-DD (включительно)",
    "cli.arg.claims.until": "по этот день, YYYY-MM-DD (включительно)",
    "cli.cmd.agents": (
        "прогоны агентов (agents.json): ворота перед тем, как оркестратор запустит прогон, его транскрипт, что он "
        "делает сейчас; без действия — живые"
    ),
    "cli.arg.agents.all": "и законченные, и остановленные",
    "cli.arg.agents.start.ref": "вагон, tr-NNNN:N (или его объект стека st-NNNN)",
    "cli.arg.agents.start.usage": (
        "окно расхода сейчас, как его прочёл оркестратор: 0.62, 62 или 62%% (стоп на usage.stop_at, 0.99); "
        "без него его читает agents.usage_cmd"
    ),
    "cli.cmd.agents.attach": (
        "связать с транскриптом: ищется по id прогона под agents.projects (папка журналов исполнителя, agents.projects)"
    ),
    "cli.arg.agents.attach.agent_id": "id прогона у исполнителя",
    "cli.arg.agents.attach.transcript": "сам .jsonl, когда поиск его не находит",
    "cli.cmd.agents.show": "один агент: его поля и последние действия",
    "cli.cmd.agents.stop": "записать остановку (процесс останавливает оркестратор): расход до сих пор — на вагон",
    "cli.arg.agents.carry.at": "место в очереди, 1 = следующий (по умолчанию — последний)",
    "cli.arg.agents.uncarry.ref": "вагон в его очереди, tr-NNNN:N",
    "cli.arg.agents.hand.force": (
        "мимо ворот (окно, потолок контекста у --to, старый прогон ещё работает; вагон из очереди: его роль и DoR, "
        "второй агент, одна ветка) (мягкие): записывается как forced"
    ),
    "cli.cmd.web": (
        "веб-вид depot2, восемь вкладок: треки, поезда, доска, мердж-очередь, пути (агенты), решения и принципы, "
        "очереди, правила; сверху линия станций и тревоги, поиск, чипы id, панель и бриф вагона; только 127.0.0.1, "
        "без авторизации, только чтение (Ctrl+C останавливает)"
    ),
    "cli.arg.web.port": "порт (по умолчанию 8765; 0 — любой свободный)",
    "cli.arg.web.verbose": "писать каждый запрос в stderr",
    "cli.cmd.principles": (
        "принципы дизайна (principles.json): из них собирается PRINCIPLES.md, три проверки; без действия — напечатать"
    ),
    "cli.arg.principles.all": "и заменённые, и снятые",
    "cli.arg.principles.limit": "первые N строк",
    "cli.arg.principles.add_set.title": "жирная часть",
    "cli.arg.principles.add_set.text": "тело, одна строка, дословно",
    "cli.arg.principles.add_set.words": (
        'слова владельца, дословно; "YYYY-MM-DD: …" для даты (по умолчанию --date, иначе сегодня); можно несколько раз'
    ),
    "cli.arg.principles.add_set.sub": "подпункт в конец (ведущие пробелы вкладывают его); можно несколько раз",
    "cli.arg.principles.add_set.date": "YYYY-MM-DD (по умолчанию сегодня)",
    "cli.arg.principles.add_set.order": "место в разделе (по умолчанию — в конец)",
    "cli.arg.principles.add_set.check": "часть третьей проверки (`principles checks`)",
    "cli.arg.principles.add_set.link": "dec-…, tr-…:…",
    "cli.arg.principles.add_set.sub-set": "подпункт N (с 1) становится TEXT",
    "cli.arg.principles.add_set.sub-drop": "подпункт N (с 1) уходит",
    "cli.arg.principles.add_set.gap": "пустые строки после него в файле",
    "cli.arg.principles.add_set.overwrite": "файл правили руками: собрать поверх",
    "cli.cmd.principles.show": "все поля одного принципа и его строки в файле",
    "cli.cmd.principles.replace": "заменён другим (из файла уходит, в --all есть)",
    "cli.arg.principles.replace.by": "принцип, который его заменяет",
    "cli.cmd.principles.drop": "больше не принцип (из файла уходит, в --all есть)",
    "cli.cmd.principles.head": (
        "шапка файла (до первого раздела); --text заменяет её текст под заголовком, история хранит прежний, файл "
        "собирается заново"
    ),
    "cli.arg.principles.head.text": (
        "новый текст, дословно (можно несколько строк; первая строка «# …» заменяет и заголовок); без него — "
        "напечатать шапку"
    ),
    "cli.cmd.principles.import": (
        "разово: сегодняшний PRINCIPLES.md, без потерь (затем он собирается, только для чтения)"
    ),
    "cli.arg.principles.import.dry-run": "проверить круговой путь и напечатать, что получится",
    "cli.cmd.principles.render": "записать PRINCIPLES.md из депо (между сборками — только для чтения)",
    "cli.arg.principles.render.out": "другой файл (- печатает); по умолчанию — импортированный",
    "cli.cmd.merge": "мердж-очередь: слово владельца, по одному PR (merge-queue.json); без действия — напечатать",
    "cli.arg.merge.all": "и влитые, и снятые",
    "cli.cmd.merge.add": "PR в очередь по слову владельца (дословно; без него отклоняется)",
    "cli.arg.merge.add.at": "место среди открытых записей, с 1 (по умолчанию — в конец); никогда не перед едущей",
    "cli.cmd.merge.move": "ждущую или остановленную запись — на другое место (починка едет первой)",
    "cli.arg.merge.move.ref": "mq-NNNN или PR",
    "cli.cmd.merge.run": (
        "единственный исполнитель: PR по одному, по порядку (выход 0 — пусто, 1 — остановлена, 3 — осталось ждать "
        "GitHub)"
    ),
    "cli.arg.merge.run.dry-run": "план: ни пуша, ни мерджа, ничего не пишется",
    "cli.arg.merge.run.once": "провезти один PR и выйти",
    "cli.arg.merge.run.ensure": (
        "исполнитель едет (его блокировка взята) — сказать об этом; в очереди есть PR, а никто не едет — запустить "
        "отдельно (журнал .merge/run.log)"
    ),
    "cli.cmd.merge.resume": "остановленный PR снова ждёт (после починки): с начала или с деплоя, если он влит",
    "cli.arg.merge.resume.ref": "mq-NNNN или PR (по умолчанию — остановленный)",
    "cli.cmd.merge.drop": "из очереди (остановленный — очередь идёт дальше)",
    "cli.cmd.merge.prune-worktrees": (
        "рабочие копии влитых веток под merge.worktrees удаляются по правилам уборки после мерджа (чистая, HEAD в "
        "origin/main): что ушло, что осталось и почему, сколько места освобождено"
    ),
    "cli.arg.merge.prune-worktrees.dry-run": "сказать, что ушло бы: ничего не удаляется и не пишется",
    "cli.cmd.merge.report": (
        "коротко, для владельца: последние мерджи, их деплой, смоук, минуты и хранилище Actions, очередь"
    ),
    "cli.arg.merge.report.last": "столько мерджей (по умолчанию 1)",
    "cli.cmd.merge.resolve": "заготовленные разрешения конфликтов, по блобам двух сторон",
    "cli.cmd.merge.resolve.add": "разрешённый файл одного конфликта (ours — блоб ветки, theirs — main)",
    "cli.arg.merge.resolve.add.file": "путь конфликта в репозитории",
    "cli.arg.merge.resolve.add.ours": "git rev-parse :2:<file> (сторона ветки)",
    "cli.arg.merge.resolve.add.theirs": "git rev-parse :3:<file> (сторона main)",
    "cli.arg.merge.resolve.add.from": "разрешённый файл, сделанный и проверенный заранее",
    "cli.arg.merge.resolve.add.replace": "изменить существующее",
    "cli.cmd.merge.resolve.list": "заготовленные разрешения с их ключами",
    "cli.cmd.merge.resolve.drop": "убрать одно (история его хранит)",
    "cli.arg.merge.resolve.drop.key": "<ours>-<theirs> (или его первые 12+ символов)",
    "cli.cmd.queues": (
        "головы всех очередей со счётчиками (стек, мердж-очередь, командный стек, поезда, треки, агенты, бюллетени, "
        "решения, принципы)"
    ),
    "cli.cmd.queues.migrate": (
        "разово, повторно безопасно: autostart = no в стеке записывается явно, этап каждого вагона (приоритеты и "
        "прежние очереди — `{depot2} migrate`)"
    ),
    "cli.arg.queues.migrate.dry-run": "напечатать, что перенесла бы, ничего не писать",
    "cli.cmd.artifacts": (
        "файлы вагонов: папка на вагон под artifacts.dir, по имени ветки — его вагон, этап, файлы, размер, самый "
        "новый файл; только чтение (папку делает agents start)"
    ),
    "cli.arg.artifacts.md": "таблица (по умолчанию)",
    "cli.arg.artifacts.car": (
        "файлы одной папки: её имя или вагон (tr-NNNN:N, st-NNNN) — каждая папка этого вагона; новые первыми"
    ),
    "cli.cmd.rules": (
        "правила проекта для сборщиков: Markdown-файлы rules.files, у каждого заголовок, размер и дата (или почему "
        "он не показан); только чтение"
    ),
    "cli.arg.rules.json": "стабильный формат с текстом каждого файла (README «JSON formats»)",
    "cli.cmd.gender": "задать грамматический род персонажа (meta.json + spec.md)",
    "cli.cmd.decide": "записать решение владельца о персонаже (или обо всех)",
    "cli.arg.decide.text": "слова решения (пустое отклоняется)",
    "cli.cmd.decisions": "решения владельца (decisions.jsonl), новые сверху; только чтение (пишет decide)",
    "cli.arg.decisions.md": "список (по умолчанию)",
    "cli.arg.decisions.grep": (
        "только те, где есть каждое слово TEXT, в любом регистре, в id, тексте, авторе, раунде или пункте"
    ),
    "cli.arg.decisions.limit": "новые N (после --grep)",
    "cli.cmd.reflect": "переписать портреты, которых коснулись действия владельца",
    "cli.cmd.backup": "резервная копия состояния: git push каждые 10 коммитов, Drive — по флагу (без опции — --status)",
    "cli.arg.backup.status": "последний успех и ошибка пуша и Drive (без сети)",
    "cli.arg.backup.push": "сканы приватности, затем git push <remote> <проверенный sha>:<branch>, сейчас",
    "cli.arg.backup.drive": "зашифрованная копия в Drive вручную (сама по себе — --now)",
    "cli.arg.backup.now": "--drive: запустить сейчас, на переднем плане",
    "cli.arg.backup.verify": "--drive: скачать новейший архив, распаковать, git fsck",
    "cli.arg.backup.dry-run": "--drive: прочитать ключи, показать папку; ничего не писать",
    "cli.arg.backup.archive": "--drive --verify: этот архив вместо новейшего",
    "cli.cmd.config": "напечатать действующий конфиг (умолчания + config.json + --set)",
    "cli.cmd.ledger": "балансы, открытые ставки, ожидающие награды",
    "cli.arg.ledger.all": 'и каждую транзакцию (с --json: "transactions")',
    "cli.cmd.show": "портрет персонажа и его ставки",
    "cli.cmd.init": "новое пустое депо в --state: его git, config.json, спеки и балансы команды",
    "cli.arg.init.balance": "стартовые токены каждого персонажа (по умолчанию 5)",
    "cli.cmd.seed": "разово: состояние, спеки, журнал, первые портреты",
    "cli.arg.seed.specs": "создать состояние и записать спеки",
    "cli.arg.seed.ledger": "засеять журнал (один раз)",
    "cli.arg.seed.portraits": "записать первые портреты (вызовы модели)",
    "cli.arg.seed.ballot-dir": "папка прошлых бюллетеней, которую читают первые портреты (none — без прошлых позиций)",
    "cli.arg.seed.review-dir": "папка прошлых ревью, которую читают первые портреты (none — без прошлых позиций)",
    "cli.cmd.ballots.point": "отметить пункт отвеченным",
    "cli.cmd.ballots.at": "где остановился показ",
    "cli.arg.agents.usage": (
        "окно расхода сейчас, как его прочёл оркестратор: 0.62, 62 или 62%% (стоп на usage.stop_at); без него "
        "его читает agents.usage_cmd"
    ),
    "cli.cmd.principles.add": "новый принцип: следующий номер (номера не переиспользуются)",
    "cli.cmd.principles.set": (
        "изменить принцип: поля заменяются (история хранит прежние), --words и --sub дописываются"
    ),
    "cli.arg.principles.section": "один из {sections} (или его заголовок)",
    "cli.help.car_area_set": (
        "его область (локомотив тянет вагоны одной области; по умолчанию — id его трека) ('' очищает)"
    ),
    "cli.arg.priority_flag": "приоритет {min}-{max}, 10 — самый важный (по умолчанию {default})",
    # --- --force каждой команды, строкой целиком (cli.py _force_args) ---
    "cli.force.stack_start": "мимо ворот в сборку: DoR, пути (мягкие): только с --why, записывается как forced",
    "cli.force.stack_post": (
        "мимо ворот в приёмку: DoD, места пост-стека (мягкие): только с --why, записывается как forced"
    ),
    "cli.force.car_stack": (
        "мимо ворот в сборку (с --start): DoR, пути (мягкие): только с --why, записывается как forced"
    ),
    "cli.force.car_carry": (
        "мимо ворот сцепки (подходит ли, DoR вагона, вместимость, потолок контекста) (мягкие): только с --why, "
        "записывается как forced"
    ),
    "cli.force.trains_state": (
        "мимо ворот пути вперёд: impl — правила старта и DoR каждого вагона; merge — каждый PR зелёный (мягкие): "
        "только с --why, записывается как forced"
    ),
    "cli.force.trains_done": "мимо ворот: каждый вагон закрыт (мягкие): только с --why, записывается как forced",
    "cli.force.agents_start": (
        "мимо ворот (роль, окно, второй агент, DoR и пути) (мягкие): только с --why, записывается как forced"
    ),
    "cli.force.agents_next": (
        "мимо ворот (окно, потолок контекста; вагон из очереди: его роль и DoR, второй агент, одна ветка) (мягкие): "
        "только с --why, записывается как forced"
    ),
    "cli.force.agents_carry": "мимо ворот (второй агент, одна ветка) (мягкие): только с --why, записывается как forced",
    "cli.force.agents_resume": (
        "мимо ворот (окно, потолок контекста; вагон из очереди у него в руках: его роль и DoR, второй агент, одна "
        "ветка) (мягкие): только с --why, записывается как forced"
    ),
    "cli.force.agents_role": (
        "мимо ворот (роль и этап вагона, окно, потолок контекста; сборка локомотива: его DoR и пути) (мягкие): "
        "только с --why, записывается как forced"
    ),
    "cli.force.merge_add": (
        "мимо принципов DoD («Проверка по принципам» его PR: приоритет 1 — ворота) (мягкие): только с --why, "
        "записывается как forced"
    ),
    # --- общие строки справки аргументов (cli.py ARG_HELP: cli.argdef.<dest>; {id} — id команды) ---
    "cli.id_its": "его id",
    "cli.id_car": "вагон: tr-NNNN:N или st-NNNN",
    "cli.argdef.id": "{id}",
    "cli.argdef.ids": "один или несколько: {id}",
    "cli.argdef.ref": "вагон, tr-NNNN:N (старая ссылка перенесённого вагона его находит)",
    "cli.argdef.track": "трек, tr-NNNN",
    "cli.argdef.name": "имя поезда (slug, например search-v1)",
    "cli.argdef.pr": "номер PR",
    "cli.argdef.file": "файл, который она читает",
    "cli.argdef.text": "что это, словами",
    "cli.argdef.character": "персонаж: builder, painter, counter, chronicler, keeper или русское имя",
    "cli.argdef.n": "сколько токенов (целое число, 1 или больше)",
    "cli.argdef.outcome": "moved: цена назад + 1; burn: ничего назад; refund: цена назад",
    "cli.argdef.gender": "f (женский) или m (мужской)",
    "cli.argdef.round": "id раунда (его папка под rounds/)",
    "cli.argdef.point": "id пункта в этом раунде: B1, Q2, N3 …",
    "cli.argdef.json": "данные в JSON (README «JSON formats»)",
    "cli.argdef.all": "и закрытые",
    "cli.argdef.reason": "почему, словами (хранится в истории)",
    "cli.argdef.why": "почему, словами (хранится в истории)",
    "cli.argdef.note": "заметка, хранится в его заметках",
    "cli.argdef.title": "его заголовок",
    "cli.argdef.brief": "его бриф: путь файла",
    "cli.argdef.branch": "его ветка git",
    "cli.argdef.status": "его статус, словами",
    "cli.argdef.at": "его место в списке, с 1",
    "cli.argdef.depends": "объект, которого он ждёт, st-/tm-NNNN (можно несколько раз)",
    "cli.argdef.autostart": (
        "yes или no: освободившийся путь берёт его сам (trains next); no — слово владельца, stack start"
    ),
    "cli.argdef.after": (
        "чего он ждёт (можно несколько раз): вагон своего трека (3, B2a), tr-NNNN:N, трек tr-NNNN, имя поезда, "
        "st-/tm-NNNN, #PR"
    ),
    "cli.argdef.no_after": "ничего не ждёт (очищает --after)",
    "cli.argdef.start": "сразу на свободный путь: ворота в сборку (DoR, пути, его поезд)",
    "cli.argdef.when": "условие старта словами (показывается, никогда не проверяется)",
    "cli.argdef.slots": '"max N" или all-free: сколько путей его вагоны могут занять сразу',
    "cli.argdef.met": "условие выполнено (причина несёт доказательство)",
    "cli.argdef.owner": "снимает владелец (записывается как его решение о том, кто поставил блокировку)",
    "cli.argdef.kind": "его вид",
    "cli.argdef.input": "входной файл, который читает раунд",
    "cli.argdef.who": "all или один персонаж",
    "cli.argdef.answer": "ответ, словами",
    "cli.argdef.by": "кто (хранится в истории)",
    "cli.argdef.link": "ссылка: dec-…, tr-…:…, #PR или URL (можно несколько раз)",
    "cli.argdef.date": "YYYY-MM-DD (по умолчанию сегодня)",
    "cli.argdef.words": "слова владельца, дословно",
    "cli.argdef.result": "файл результата (можно несколько раз; копируется в orders.results_dir/<id>/)",
    "cli.argdef.only": "только один персонаж",
    "cli.argdef.spec": "и его спеку",
    "cli.argdef.dry_run": "сказать, что сделала бы, ничего не писать",
    "cli.argdef.ballot_dir": "где лежат файлы бюллетеней",
    "cli.argdef.review_dir": "где лежат файлы ревью",
    "cli.argdef.to": "tr-NNNN (новый вагон), tr-NNNN:N (существующий вагон), st-/tm-NNNN (объект, только связь)",
    # --- сообщения командной строки (cli.py) ---
    "cli.description": (
        "depot2 — командная строка: треки и их вагоны по этапам (доска и её ворота), поезда, стек и прогоны "
        "исполнителей, мердж-очередь, очереди, принципы и раунды команды. См. README.md (раздел «Commands» — все "
        "команды) или --help любой команды."
    ),
    "cli.error": "ошибка: {error}",
    "cli.fatal": "ФАТАЛЬНО: {error}",
    "cli.no_state": "нет состояния в {root} (запустите: {depot2} init)",
    "cli.exists_new_folder": "{path} уже есть: назовите новую папку",
    "cli.db_uninitialized": "Создайте депо SQLite: {depot2} init",
    "cli.search_rebuild_alone": "--rebuild нельзя сочетать с запросом или --vector",
    "cli.search_text": "{ref} [{type}] {title} · {text} v{version}",
    "cli.search_text_also": "тот же текст и в: {texts}",
    "cli.texts_refused": "{path}: не взят: {why}",
    "cli.texts_put_new": "{text}: версия {version}",
    "cli.texts_put_same": "{text}: без изменений (версия {version})",
    "cli.texts_sync_dry": "ПРОБНЫЙ ПРОГОН: ничего не записано",
    "cli.texts_sync_changed": "{text}: новая версия (источник изменился)",
    "cli.texts_sync_back": "{text}: источник вернулся",
    "cli.texts_sync_gone": "{text}: источник пропал (текст остаётся)",
    "cli.texts_sync_done": (
        "источников встречено: {checked}; новых версий {changed}, вернулось {back}, пропало {gone}, без изменений "
        "{same}, не текст (остались файлами) {kept}, не взято {refused}"
    ),
    "cli.texts_none": (
        "нет текста {text} (путь в проекте, depot:<место> для текстов самого депо, ссылка вагона или объекта, или "
        "хозяин текстов)"
    ),
    "cli.texts_many": "{text} называет несколько текстов: {keys}",
    "cli.texts_no_version": "у текста {text} нет версии {version}",
    "cli.texts_log_line": "v{version}  {at}  {by}  {bytes} Б  sha256 {sha}  {why}",
    "cli.texts_empty": "в базе пока нет текстов",
    "cli.texts_changed": " · источник изменился",
    "cli.texts_gone": " · источник пропал",
    "cli.texts_unreadable": " · источник не читается",
    "cli.texts_line": "{text}  [{kind}] {owner}  v{version}  {bytes} Б  {at}{mark}",
    "cli.cmd.texts": "тексты депо в его базе: список, показ, версии, импорт, сверка",
    "cli.cmd.texts.list": "тексты: ключ, вид, хозяин, версия, размер, когда; изменённый или пропавший источник отмечен",
    "cli.cmd.texts.show": "тело текста — его байты как хранятся (прежняя версия — --version)",
    "cli.cmd.texts.log": "версии текста: когда, чем, размер, sha256, зачем",
    "cli.cmd.texts.put": "файлы проекта — в тексты (новая версия, если байты другие); не текст — отказ",
    "cli.cmd.texts.sync": "источник каждого текста прочитан снова: изменился — новая версия, пропал — отметка",
    "cli.arg.texts.kind": "только тексты этого вида",
    "cli.arg.texts.owner": "только тексты этого хозяина (вагон, раунд…)",
    "cli.arg.texts.json": "в JSON (стабильный формат)",
    "cli.arg.texts.key": "путь в проекте, depot:<место> для текста самого депо или хозяин, у которого один текст",
    "cli.arg.texts.version": "эта версия, а не текущая",
    "cli.arg.texts.paths": "файлы, которые взять (ключ каждого текста — его путь от /; depot:<место> — самого депо)",
    "cli.arg.texts.put_kind": "вид текстов (по умолчанию doc; более сильный вид из базы остаётся)",
    "cli.arg.texts.put_owner": "хозяин текстов: ссылка на то, чему они принадлежат",
    "cli.arg.texts.why": "зачем эта версия (хранится с ней)",
    "cli.arg.texts.dry_run": "сказать, что изменится, ничего не записывая",
    "cli.search_embeddings_rebuild": "--embeddings требует --rebuild",
    "cli.search_query": "Нужен поисковый запрос или --rebuild",
    "cli.round_resume_given": (
        "round --resume {round} продолжает раунд с его собственными видом, входом и составом: без {given}"
    ),
    "cli.round_kind": "round требует --kind (или --resume ROUND_ID: прерванный раунд продолжается)",
    "cli.round_solo_other": "{item} — только для персонажа {who}, не {only}",
    "cli.round_solo": "соло-раунд: {who} (из {item})",
    "cli.fine": "{id} {who} -{taken} → {balance}",
    "cli.fine_short": "{id} {who} -{taken} (штраф {n}; на балансе было только {taken}) → {balance}",
    "cli.refund_reason": "refund требует --reason (свою пишет только --auto)",
    "cli.refund_auto_all": "--auto возвращает все открытые ставки раунда: `refund all --round R --auto`, без --point",
    "cli.refund_nothing": "в {round} ничего не открыто",
    "cli.refund_nothing_back": "в {round} ничего не открыто: его ставки ({n}) уже вернулись ({first} … {last})",
    "cli.refund_auto_done": (
        "ставок {n}, токенов {tokens} вернулось в {round} (auto_refund: не действие владельца, без рефлексии). "
        "Пересоберите отчёт: {depot2} report --round {round}"
    ),
    "cli.not_run": "не проводился",
    "cli.brainstorm_line": "{id} {status} {who} ({round}, {ran}): {topic}",
    "cli.brainstorm_run": "    запуск: {depot2} round --kind brainstorm --brainstorm {id}   (тема {topic})",
    "cli.brainstorms_none": "одобренных брейнштормов нет",
    "cli.brainstorms_none_all": "брейнштормов нет",
    "cli.brainstorm_not_cancellable": "{id} — {status}: отменяется только одобренный брейншторм, который не проводился",
    "cli.brainstorm_cancelled": "{id} отменён; взнос вернулся ({refunds})",
    "cli.order_line": "    сиды {seeds}; {hardware}; порог: {threshold}; прогноз: {forecast}; почему: {why}",
    "cli.order_result": "    результат: {result}",
    "cli.order_settled": "    закрыт: {outcome} ({tx}): {reason}",
    "cli.orders_none": "открытых заказов нет",
    "cli.orders_none_all": "заказов нет",
    "cli.order_not_queued": "{id} — {status}: выполненным отмечается только заказ в очереди",
    "cli.order_no_result": "нет такого файла результата: {files}",
    "cli.order_result_exists": "{path} уже есть; результаты никогда не перезаписываются",
    "cli.order_done": "{id} выполнен: {files}",
    "extras.text_shown": "{text}, в базе: `{cmd}`",
    "cli.order_not_done": "{id} — {status}: закрывается только выполненный заказ",
    "cli.order_settle_line": "{id} закрыт {outcome}: {who} {amount} → {balance}",
    "cli.spent_or_transcript": "укажите --spent-mtok или --transcript, не оба",
    "cli.transcript_mtok": "{path}: {mtok} MTok из транскрипта",
    "cli.transcript_none": "нет транскрипта {path}",
    "cli.transcript_no_usage": "{path}: в транскрипте нет хода с расходом",
    "cli.closed_car_object": (
        "{oid} — объект {car}, а он {status}: stack {act} нельзя — объект остался лишним, закройте его: {depot2} stack "
        "done {oid} --car {car_status} --reason «…»; новая работа — новый вагон ({depot2} tracks car add)"
    ),
    "cli.stack_added": "{id} добавлен в очередь ({n}/{max}), autostart {autostart}, {priority}",
    "cli.stack_back_queue": "{id} ← пост-стек, назад в работу: свободного пути нет ({used}/{slots}), в голову очереди",
    "cli.stack_to_line": "{id} → путь ({used}/{slots})",
    "cli.stack_to_line_back": "{id} → путь ({used}/{slots}), из пост-стека назад в работу",
    "cli.stack_post_blocked": (
        "{id} — объект {car}, который ждёт {gates}: его PR заблокирован, к мерджу не готов; stack park {id} "
        "освобождает путь и оставляет PR на треке"
    ),
    "cli.stack_posted_line": (
        "{id} → пост-стек ({n}/{max}): PR #{pr} ждёт мерджа владельца; путь свободен ({used}/{slots})"
    ),
    "cli.stack_posted_queue": "{id} → пост-стек ({n}/{max}): PR #{pr} ждёт мерджа владельца; ушёл из очереди",
    "cli.stack_moved": "{id} → место в очереди {at}",
    "cli.stack_back_not_car": "{id} — не объект вагона трека: --car back возвращает на трек вагон",
    "cli.stack_back_has_pr": (
        "у {id} есть PR #{pr}: вагон с PR возвращается на трек через `stack park {id}` (PR ждёт там) или ждёт мерджа "
        "через `stack post {id}`"
    ),
    "cli.stack_left": "{id} ушёл из стека ({reason})",
    "cli.stack_park_no_pr": (
        "{id} — объект {car}, и у него нет PR: вагон откладывается со своим PR (сначала stack set {id} --pr N); "
        "вагон без PR возвращается на трек через stack done {id} --car back"
    ),
    "cli.stack_parked_free": "{id} отложен: ушёл из стека, путь свободен ({used}/{slots})",
    "cli.stack_parked_queue": (
        "{id} отложен: путь → голова очереди, ветка, PR и статус сохранены ({used}/{slots}); освободившийся путь сам "
        "его не берёт: {depot2} stack start {id}"
    ),
    "cli.unlock_met": "{id}: {lock} снята (условие выполнено)",
    "cli.unlock_owner": "{id}: {lock} снята (владелец)",
    "cli.decision_recorded": "{id} записано ({who})",
    "cli.lock_price_back": "{id} {who} +{n} (цена блокировки назад)",
    "cli.no_finished_round": "нет законченного раунда {round}",
    "cli.gender_set": "{who}: род {old} → {new} (meta.json и spec.md)",
    "cli.decide_words": "решению нужны его слова: --text «…» (ничего не записано)",
    "cli.ballot_answered": "бюллетень {round}: {point} отвечен; пунктов осталось {n} ({status})",
    "cli.ballot_no_point": "бюллетень {round}: нет открытого пункта {point} (открыты: {left}): бюллетень как был",
    "cli.ledger_balance": "баланс",
    "cli.ledger_stakes": "открытые ставки",
    "cli.ledger_total": "итого",
    "cli.ledger_pending": "ожидающие (не в балансах):",
    "cli.show_head": "# {who} ({id})  баланс {balance}  род {gram}",
    "cli.show_portrait": "портрет v{v}, версий в истории: {n} (проверено)",
    "cli.show_stakes": "открытые ставки",
    "cli.show_spec": "спека",
    "cli.seed_specs": "состояние создано в {root}; спеки записаны",
    "cli.seed_ledger": "журнал засеян: {got}",
    "cli.tstack_added": "{id} добавлен в командную очередь ({n}/{max}), {priority}",
    "cli.tstack_to_line": "{id} → командный путь ({used}/{slots})",
    "cli.tstack_run": "запуск: {cmd}   (затем без --dry-run)",
    "cli.tstack_cost_both": "укажите --spent-mtok (или --transcript), без --cost",
    "cli.tstack_cost_read": (
        "предупреждение: --cost устарел (расход теперь в MTok): прочитан как --spent-mtok {spent}, {share} ({cost} / "
        "usage.usd_per_mtok {rate})"
    ),
    "cli.tstack_moved": "{id} → место в командной очереди {at}",
    "cli.tstack_left": "{id} ушёл из командного стека ({reason})",
    "cli.tracks_imported": "импортировано треков: {tracks}, вагонов: {cars} из {file}",
    "cli.tracks_import_dry": "ПРОБНЫЙ ПРОГОН: импортировал бы треков: {tracks}, вагонов: {cars} из {file}",
    "cli.check_no_pr": "у {ref} нет PR: --pr N или сначала задайте его (stack set … --pr N / tracks car set … --pr N)",
    "cli.car_move_how": "tracks car move: --at K (его место) или --to tr-NNNN / --n NEW (другой трек или имя)",
    "cli.car_move_why": "--why идёт с --to или --n",
    "cli.principles_counts": "слова: {words}, подпункты: {subs}, проверка: {check}",
    "cli.principles_imported": (
        "импортировано принципов: {n} из {file}; сборка совпадает с ним строка в строку, кроме баннера и заголовков "
        "разделов"
    ),
    "cli.principles_read_only": (
        "{path} теперь собирается из депо и только для чтения (chmod a-w): меняйте через {depot2} principles"
    ),
    "cli.principles_drift_render": (
        "{path} правили руками ({drift}): перенесите правку через {depot2} principles set|add или запишите сборку депо "
        "поверх: principles render --overwrite"
    ),
    "cli.principles_drift_set": (
        "{path} правили руками ({drift}): ничего не изменено. Перенесите правку этой командой, затем --overwrite "
        "(сборка пишет поверх ручной правки)"
    ),
    "cli.rendered_from_depot": "собран из депо",
    "cli.rendered_same": "уже такой, как в депо",
    "cli.rendered_again": "собран заново",
    "cli.rendered_unchanged": "без изменений",
    "cli.rendered_not": (
        "не собран: он принадлежит живому депо, а это депо ({root}) — другое; копия не пишет живой файл; principles "
        "render --out PATH соберёт его в другое место"
    ),
    "cli.principles_head_replaced": "шапка PRINCIPLES.md заменена (история хранит прежнюю)",
    "cli.merge_ensure_alone": "merge run --ensure запускает весь исполнитель: не с --dry-run и не с --once",
    "cli.resolutions_none": "заготовленных разрешений нет",
    "cli.resolution_added": (
        "добавлено заготовленное разрешение для {file}: ours {ours}, theirs {theirs} ({bytes} байт, sha256 {sha})"
    ),
    "cli.resolution_replaced": (
        "заменено заготовленное разрешение для {file}: ours {ours}, theirs {theirs} ({bytes} байт, sha256 {sha})"
    ),
    "cli.resolution_dropped": "убрано заготовленное разрешение для {file} ({name}): {reason}",
    "cli.refund_line": "{id} {who} +{n} ({round} {point}, ссылка {ref}) → {balance}",
    "cli.refund_auto_line": "{id} {who} +{n} авто ({round} {point}, ссылка {ref}) → {balance}",
    "cli.forfeit_line": "{id} {who}: ставка {n} сгорела ({round} {point}, ссылка {ref}) → {balance}",
    "cli.ledger_pending_line": "  {id} {who} сумма={amount}: {condition}",
    "cli.resolution_line": "{added}  {file}  ours {ours}  theirs {theirs}  {bytes} байт  {sha}{note}",
    "cli.updated": "{id} изменён",
    "cli.track_added": "{id} добавлен (место {at})",
    "cli.car_added": "{ref} добавлен, {priority}",
    "cli.car_moved": "{ref} → место {at}",
    "cli.principle_added": "{id} добавлен (принцип {n})",
    "cli.no_portrait": "(портрета нет)",
    "cli.round_item": "{item}: раунд {round}, {spent}",
    "cli.unrecognized": "неизвестные аргументы: {args}",
    "cli.unrecognized_quote": '{msg} — если «{value}» относится к {opt}, значение — в кавычках: {opt} "{words}"',
    # --- проверки и предупреждения конфига (config.py) ---
    "config.command": (
        "command — как набирается команда (depot2 или своя точка входа проекта, например python3 tools/run.py): "
        "одна строка, без фигурных скобок, %, <, >, & и кавычек"
    ),
    "config.models": "models — {{роль: имя модели или null: model}} для ролей {roles}",
    "config.usage_cmd": "agents.usage_cmd — команда, список строк (она печатает долю окна), или null",
    "config.worktree_needs": "agents.worktree требует merge.clone и merge.worktrees: главный клон и папку рабочих копий",
    "config.repo_unset": 'repo не задан: проект на GitHub, owner/name (config.json "repo" или --set repo=…)',
    "config.set_bad": "--set ждёт key=value, получено {item}",
    "config.obsolete": "{where}: {name} устарел ({why}) и не читается; уберите его",
    "config.gone.paid_passes": "платных проходов больше нет",
    "config.gone.queue_scan": "у очереди мерджа нет своего скана",
    "config.gone.thoughts": "в ответе персонажа больше нет мыслей себе",
    "config.old_name_both": "{where}: {name} — старое имя {new}, а он тоже задан; {name} не читается; уберите его",
    "config.old_name": "{where}: {name} — старое имя {new}; прочитан как {new}; переименуйте",
    "config.usage_rate": "usage.{name} должен быть числом > 0",
    "config.usd_both": "{where}: {old} устарел, а {new} тоже задан; {old} не читается; уберите его",
    "config.usd_null": "{where}: {old} устарел; прочитан как {new} = null; переименуйте",
    "config.usd_number": "{where}: {old} должен быть числом",
    "config.usd_read": (
        "{where}: {old} устарел (лимиты теперь в MTok); прочитан как {new} = {mtok}: {share} ({val} / "
        "usage.usd_per_mtok {rate}); переименуйте"
    ),
    "config.warning": "предупреждение: {msg}",
    "config.project_missing": "DEPOT2_CONFIG={path}: такого файла нет",
    "config.usage_object": "usage должен быть объектом",
    "config.share_pct": "{name} {u} — доля окна (0.9 = 90 %); прочитано как {share}",
    "config.effort": "effort — одно из {efforts} или null",
    "config.tools": "разрешены только инструменты чтения, получено {bad}",
    "config.prompt_layout": "prompt_layout — cache или brief",
    "config.quorum": "brainstorm.quorum — одно из {quorums}",
    "config.not_negative": "{name} должен быть >= 0",
    "config.slots": "{name}.slots и {name}.queue_max должны быть >= 0",
    "config.gates": "gates.{name}: неизвестные {bad} (известные: {known})",
    "config.checks_since": "gates.checks_since — день, YYYY-MM-DD (получено {got})",
    "config.mem222_since": "gates.mem222_since — день, YYYY-MM-DD (получено {got})",
    "config.principles_since": "gates.principles_since — день, YYYY-MM-DD (получено {got})",
    "config.principles_by": "gates.principles_by — author или check (получено {got})",
    "config.mtok_per_pct": "usage.mtok_per_pct должен быть числом > 0 (MTok в 1% окна расхода)",
    "config.usd_per_mtok": "usage.usd_per_mtok должен быть числом > 0 (≈$ CLI за MTok)",
    "config.mtok": "{name} должен быть числом MTok > 0",
    "config.mtok_or_null": "{name} должен быть числом MTok > 0 или null",
    "config.stop_at_utilization": "round.stop_at_utilization — доля окна, 0 < x <= 1 (0.9 = 90 %)",
    "config.stop_at": "usage.stop_at — доля окна расхода, 0 < x <= 1 (0.99 = 99 %)",
    "config.silent_min": "agents.silent_min должен быть числом минут > 0",
    "config.tail": "agents.tail должен быть целым числом >= 1",
    "config.bg_max_min": "agents.bg_max_min должен быть числом минут > 0 или null — без предела",
    "config.ctx_max": "agents.ctx_max — потолок контекста в токенах, целое число >= 1 (350000) или null — выключен",
    "config.size": "usage.sizes.{size} должен быть числом %UW >= 0",
    "config.archive": "tracks.archive — id трека, tr-NNNN, или null (выключено)",
    "config.pr_repos": "pr_repos — список реп на GitHub, owner/name (репа проекта — `repo`)",
    "config.artifacts_dir": "artifacts.dir — путь папки от / или ~, или null (выключено)",
    "config.rules_files": "rules.files — список Markdown-файлов правил, каждый — путь от / или ~",
    "config.rules_roles": (
        "rules.roles — {{роль: список Markdown-файлов правил, каждый — путь от / или ~, или null: rules.files}} "
        "для ролей {roles}"
    ),
    "config.texts_max_bytes": "texts.max_bytes — целое число байт, не меньше 1",
    "config.texts_extensions": 'texts.extensions — список расширений файлов, каждое с точкой (".md")',
    "config.search_prefix_min": "search.prefix_min — целое число, 0 или больше (0: каждое слово точно)",
    "config.backup_drive": "backup.drive — true или false (ежедневная копия в Drive)",
    "config.at_least_one": "{name} должен быть >= 1",
    "config.standing_questions": "standing_questions: повторяющиеся id {ids}",
    "config.plugins": "plugins — список имён модулей или путей .py",
    "config.executor": "executor — имя модуля (depot2.executors.cli_agent)",
    "config.project": 'project должен быть объектом: {{"name": ..., "description": ...}}',
    "config.locomotive": "locomotive должен быть объектом: {{model, effort, capacity, sizes, solo}}",
    "config.locomotive_name": "{name} — имя (строка) или null — не названо",
    "config.locomotive_capacity": (
        'locomotive.capacity — {{model: cars, "*": cars}} (целые числа >= 1) или null — без предела'
    ),
    "config.locomotive_sizes": (
        "locomotive.sizes — список размеров, которые может иметь прицепной вагон, из usage.sizes ({sizes})"
    ),
    "config.locomotive_solo": "locomotive.solo — список того, что едет одно: треки tr-NNNN, вагоны tr-NNNN:N, поезда",
    "config.merge_num": "{name} должен быть числом >= 0",
    "config.merge_num_or_null": "{name} должен быть числом >= 0 или null",
    "config.trial_prefix": "merge.trial_prefix — префикс ветки, кончающийся на «/» (mq/)",
    "config.trial_run_lead": "merge.trial_run_lead — true или false (пуш головы с деревом её пробы ждёт, пока прогон пробы начнёт тестировать, или пока он не кончится)",
    "config.trial_lead_step": "merge.trial_lead_step — имя шага задачи CI или null (достаточно идущей задачи)",
    "config.gates_bool": "gates.{name} — true или false (получено {got})",
    "config.gates_scan": "gates.scan — путь команды, null (не задан: ворота держат) или false (без скана депо)",
    "config.gates_scan_dirty": (
        "gates.scan_dirty — одна строка текста (с неё начинается последняя строка скана, когда он нашёл) или null"
    ),
    "config.gates_scan_timeout": "gates.scan_timeout_s — целое число секунд, от 1",
    "config.gates_scan_args": "gates.scan_args — список строк с {{dir}} (дерево головы PR, которое сканирует депо)",
    "config.strings": "{name} должен быть списком строк",
    "config.merge_auto": "merge.auto должен быть объектом (или null — без правила)",
    "config.merge_auto_rule": '{name} — null или {{"{field}": путь, "cmd": [команда]}}',
    "config.merge_auto_union": "merge.auto.union — список шаблонов путей",
    "config.merge_cmd": "{name} должен быть командой: список строк, или null",
    "config.after_resolve": "merge.after_resolve — список команд",
    "config.merge_str": "{name} должен быть непустой строкой",
    "config.merge_str_or_null": "{name} должен быть непустой строкой или null",
    "config.site_ok": "merge.site_ok — список HTTP-кодов",
    "config.cd_fallback": (
        '{name} — null или {{"var": имя, "main": [метки], "fallback": [метки]}}, с "jobs": [имена задач] или без '
        "(одна merge.deploy_job)"
    ),
    "config.ci_fallback": (
        '{name} — null или {{"var": имя, "main": [метки], "fallback": [метки], "jobs": [имена задач]}}'
    ),
    "config.worktree": (
        'agents.worktree — null (выключено) или {{"links": [{{"dir": папка главного клона, "lockfile": файл, из '
        "которого она ставится, или null}}]}}, каждый путь — внутри репозитория"
    ),
    # === этапы, треки, поезда ===
    # --- этапы вагонов railway ---
    "stage.bogie": "тележка",
    "stage.sketch": "эскиз",
    "stage.project": "проект",
    "stage.build": "сборка",
    "stage.docs": "документация",
    "stage.check": "проверка",
    "stage.acceptance": "приёмка",
    "stage.queued": "в очереди",
    "stage.rolling": "в пути",
    "stage.arrived": "прибыл",
    "stage.scrapped": "списан",
    # прежнее имя этапа, читается, если его набрали (до путей этап «в очереди» звался «на путях»)
    "in.stage_was.queued": r"на\s+путях",
    "stage_means.bogie": "хотелка: слова владельца, без брифа",
    "stage_means.sketch": "бриф: что, зачем, рамки, размер, открытые вопросы",
    "stage_means.project": "сверка с кодом, поездами и принципами",
    "stage_means.build": "агент, ветка, PR",
    "stage_means.docs": "доки к изменению: README, справка, карты модулей",
    "stage_means.check": (
        "свежий агент ставит отметки приоритета 1 по собственным изменениям PR (gates.principles_by)"
    ),
    "stage_means.acceptance": "PR ждёт владельца (пост-стек)",
    "stage_means.queued": "мердж-очередь",
    "stage_means.rolling": "смерджен, выкатывается",
    "stage_means.arrived": "на проде",
    "stage_means.scrapped": "отказались, с причиной",
    "stages.move_note.build_queued": "«мердж» владельца прямо из сборки (запаркованный PR, PR на пути)",
    "stages.move_note.build_arrived": "без PR: сдан, выкатывать нечего",
    "stages.move_note.build_docs": "документация: необязательный этап, держит путь сборки (car stage)",
    "stages.move_note.to_check": "проверка: свежий агент ставит отметки по принципам; держит путь сборки (car stage)",
    "stages.move_note.check_build": "из проверки назад в сборку: причина — строка проверяющего",
    "stages.move_note.docs_queued": "«мердж» владельца прямо из документации (PR на пути)",
    "stages.move_note.queued_docs": "снят с мердж-очереди назад в документацию, откуда встал",
    "stages.move_note.acceptance_rolling": "смерджен мимо мердж-очереди",
    "stages.where.slot": "на пути",
    "stages.where.post": "в пост-стеке",
    "stages.where.queue": "в очереди",
    "stages.no_stage_list": "нет этапа {text!r}; этапы: {stages}",
    "stages.no_stage": "нет этапа {stage!r}",
    "stages.nowhere": "никуда (конечный этап)",
    "stages.already": "уже на этапе «{stage}»",
    "stages.off_route": "«{cur}» → «{to}» не по маршруту; из «{cur}» можно: {allowed}",
    "stages.needs_why_scrap": "«{cur}» → «{to}» — списание: нужна причина, --why «…»",
    "stages.needs_why_back": "«{cur}» → «{to}» — шаг назад: нужна причина, --why «…»",
    "stages.say_off_route": "этап: {ref} «{cur}» → «{to}» не по маршруту ({by}); из «{cur}» можно: {allowed}",
    "stages.flag_return": "брак: возврат в сборку",
    "stages.flag_off_route": "не по маршруту",
    "stages.flag_gates": "ворота: {gates}",
    "stages.in_merge_queue": "в мердж-очереди {id}",
    "stages.merged_rolling": "слит ({sha}), мердж-очередь {id} ещё выкатывает",
    "stages.hand_why": "выкачен с #{pr} ({id}): слит руками раньше",
    "stages.arrive_hint": (
        "«прибыл» поставит следующая выкатка мердж-очереди: она берёт всё, что слито раньше неё; "
        "вручную (выкатка уже прошла) — {depot2} car stage {ref} arrived --why «выкачен с #N …»"
    ),
    "stages.no_object": "нет объекта {ref} в стеке",
    "stages.left_no_record": "{ref} вышел из стека без записи объекта",
    "stages.bad_ref": "вагон — это st-NNNN или tr-NNNN:N; не {ref!r}",
    "stages.label_object": "{car} (объект {obj})",
    "stages.owned_queued": "на этап «в очереди» ставит мердж-очередь: {depot2} merge add <PR> --word «слова владельца»",
    "stages.owned_back_to_brief": (
        "{oid} {where}: назад к брифу — {depot2} stack done {oid} --car back (вагон) или stack park {oid}"
    ),
    "stages.owned_obj_build": "сборка — {depot2} stack start {oid}",
    "stages.owned_obj_acceptance": "приёмка — {depot2} stack post {oid}",
    "stages.owned_obj_rolling": (
        "в пути — после мерджа: {depot2} stack done {oid} --car merged --reason «…» (или мердж-очередь)"
    ),
    "stages.owned_obj_arrived": "прибыл — {depot2} stack done {oid} --car merged --reason «…» (без PR) или мердж-очередь",
    "stages.owned_obj_scrapped": "списан — {depot2} stack done {oid} --car dropped --reason «…»",
    "stages.owned_car_build": "сборка — {depot2} tracks car stack {ref} --start",
    "stages.owned_car_acceptance": "приёмка — пост-стек: {depot2} tracks car stack {ref}, затем stack post",
    "stages.owned_car_rolling": "в пути — {depot2} tracks car set {ref} --status merged",
    "stages.owned_car_scrapped": "списан — {depot2} tracks car set {ref} --status dropped --note «…»",
    "stages.owned_left": "{ref} вышел из стека: вручную — только «в пути» → «прибыл»",
    "stages.next_arrive_mq": "Дальше: «прибыл» поставит мердж-очередь, когда {id} #{pr} выкатится.",
    "stages.next_line": "Дальше: {hint}.",
    "stages.force_needs_why": "--force — только с причиной: --why «…»",
    "stages.docs_needs_slot": "{ref}: «документация» держит путь сборки, а {obj} не на пути; сначала на путь: {cmd}",
    "stages.check_needs_slot": "{ref}: «проверка» держит путь сборки, а {obj} не на пути; сначала на путь: {cmd}",
    "stages.check_needs_pr": "{ref}: проверка читает изменения PR, а у вагона нет PR: {cmd}",
    "stages.owned_by_command": "{ref}: «{cur}» → «{to}» делает команда, не car stage: {cmd}",
    "stages.left_no_asks": "{ref} вышел из стека: вопросы и отметка проекта — только у живого вагона",
    "stages.empty_question": "вопрос пустой",
    "stages.empty_answer": "ответ пустой: --answer «…»",
    "stages.question_closed": "вопрос {n} уже закрыт ({at}): {answer}",
    "stages.no_question": "у {ref} нет вопроса {n}; вопросы: {qs}",
    "stages.none": "нет",
    "stages.no_project_mark": "{ref}: отметки «проект обязателен» нет",
    "stages.project_why": "почему проект обязателен: --why «схема данных» (данные, сервер, приватность, политика)",
    "stages.gate_next": "Ворота дальше — {gate}: {text}.",
    "stages.gate_passed": "пройдены",
    "stages.gate_failed": "не пройдены: ",
    "stages.handed": "Сдано агентом: {handed}.",
    "stages.project_required_passed": "Проект обязателен ({need}): этап пройден.",
    "stages.project_required_missing": "Проект обязателен ({need}): этапа «проект» не было.",
    "stages.docs_needed": "Документация нужна ({need}): {word}.",
    "stages.questions": "Вопросы:",
    "stages.question_answered": "- {n}. {q} — ответ ({at}): {answer}",
    "stages.question_open": "- {n}. {q} — открыт",
    "stages.show_priority": "Приоритет: {p} (1-10, 10 — важнее всего; `{depot2} priority {ref} N`).",
    "stages.show_track": "Трек: {track} {title}. Поезд: {train}.",
    "stages.show_old_ref": "{ref} — старый номер: вагон перенесён, теперь {now}.",
    "stages.show_moved": "Перенесён: {src} → {to} ({at}{why}).",
    "stages.show_came_from": "Пришёл из: {sources}.",
    "stages.show_left": "Вышел из стека.",
    "stages.show_route": "Отсюда по маршруту: {allowed}.",
    "stages.show_route_rides": (
        "По маршруту — едет за {lead}: этап двигает локомотив ({depot2} car stage {lead} …); "
        "отдельно — только с --force --why «…»."
    ),
    "stages.show_notes": "Заметки:",
    "stages.show_history": "История этапов:",
    "stages.show_no_history_left": "- (истории нет: этап по месту вагона)",
    "stages.show_no_history": "- (истории нет: этап по месту вагона; записать его — {depot2} queues migrate)",
    "stages.show_obj_history": "История объекта {id}:",
    "stages.show_spend": "Потрачено: {spent}. Контекст: {ctx}.",
    "stages.ctx_now": "сейчас {n} ({by})",
    "stages.ctx_last": "последний записанный {n} ({by})",
    "stages.ctx_max": "пик {n} ({by})",
    "stages.show_none_row": "- (нет)",
    "stages.note_car": "вагон: {note}",
    "stages.note_obj": "объект: {note}",
    "stages.migrated_why": "перенос: {why}",
    "stages.migrate_stack": "этапы: стек — записан у {n} объектов ({counts})",
    "stages.migrate_tracks": "этапы: вагоны треков — записан у {n} ({counts})",
    "stages.unknown_error": "неизвестная ошибка перехода вагона: {code}",
    "stages.record_ref": "ссылку вагона меняет операция его переноса, а не отображение записи",
    "stages.record_append_only": "существующая история вагона только дополняется",
    # --- треки (tracks.py) ---
    "tracks.car.waiting": "ждёт",
    "tracks.car.ready": "готов",
    "tracks.car.running": "в работе",
    "tracks.car.pr": "PR открыт",
    "tracks.car.merged": "слит",
    "tracks.car.dropped": "снят",
    "in.tracks.dropped": r"снят|сня[лт]|отмен|отказ|не будем|закрыт без",
    "in.tracks.merged": r"слит",
    "in.tracks.not_merged": r"не\s+слит|возвращ[её]н\s+в\s+паровоз|запаркован",
    "tracks.moved_note": "note: {ref} перенесён в {now} — это он",
    "tracks.taken_car": "номер занят: {track}:{n} — {title} ({status})",
    "tracks.taken_pointer": "номер занят: {track}:{n} — вагон «{title}» перенесён в {to}",
    "tracks.closed_note": (
        "warning: {track}:{n} «{title}» — {status}, этап «{stage}»: запись идёт в закрытый вагон; "
        "новый вагон — {depot2} tracks car add {track} --title …"
    ),
    "tracks.marks_head": (
        "Оценка по принципам (`{depot2} tracks car check <вагон>`; ворота — приоритет 1, балл — приоритет 2):"
    ),
    "tracks.why_dropped": "снят",
    "tracks.why_merged_before": "слит до учёта этапов — на проде",
    "tracks.why_running": "в работе",
    "tracks.why_pr_parked": "PR #{pr} запаркован",
    "tracks.why_pr_open": "PR #{pr} открыт",
    "tracks.why_brief": "бриф есть",
    "tracks.why_no_brief": "брифа нет",
    "tracks.why_as_object": "как его объект {st}",
    "tracks.done_word": "пройден",
    "tracks.open_cars": "открыто вагонов: {n}",
    "tracks.no_cars": "вагонов нет",
    "tracks.ref_out_of_stack": "{ref} (вне стека; вагон {track}:{n} {status})",
    "tracks.ref_in_post": "{ref} (в пост-стеке, ждёт мерджа владельца)",
    "tracks.ref_in_stack": "{ref} (в стеке)",
    "tracks.ref_left_stack": "{ref} (вышел из стека)",
    "tracks.ref_pr_merged": "PR #{n} (слит)",
    "tracks.ref_pr_not_merged": "PR #{n} (не слит)",
    "tracks.ref_pr_post": "PR #{n} (не слит; в пост-стеке {post}, ждёт мерджа владельца)",
    "tracks.ref_train": "поезд {name} ({state})",
    "tracks.lock_blocker": "замок {id} ({condition})",
    "tracks.parked_waits": "{track}:{n} — {pr} запаркован, ждёт: {blockers}",
    "tracks.parked_ready": "{track}:{n} — {pr} готов к мерджу (после слова владельца)",
    "tracks.name_busy": "{busy}; свободный номер — --n {free} (его же даёт команда без --n)",
    "tracks.to_not_track": "--to — трек tr-NNNN (на нём новый вагон); не {tid!r}",
    "tracks.no_object": "нет объекта {oid} в стеке",
    "tracks.no_object_team": "нет объекта {oid} в стеке команды",
    "tracks.object_left": "{oid} вышел из стека: в вагон берётся объект, что в нём стоит",
    "tracks.object_left_team": "{oid} вышел из стека команды: в вагон берётся объект, что в нём стоит",
    "tracks.team_in_slot": (
        "{oid} на пути команды: идёт его раунд, он пишет в этот объект (round --item); в вагон "
        "берётся объект из очереди команды"
    ),
    "tracks.taken_reason": "взят в вагон {ref}",
    "tracks.taken_team": "{oid} → {ref}: новый вагон «{title}» ({stage}); {oid} вышел из стека команды",
    "tracks.already_object": "{oid} — уже объект вагона {track}:{n}",
    "tracks.taken_obj": "{oid} → {ref}: новый вагон «{title}» ({status}, {stage}); {oid} — его объект: «{name}»",
    "tracks.rolling_hint": "{ref} «в пути»: {hint}",
    "tracks.blocker_rolling": "он в пути: PR слит и выкатывается под этим номером",
    "tracks.blocker_arrived": "он прибыл (слит): его PR в main под этим номером; новая работа — новый вагон (tracks car add)",
    "tracks.blocker_queued": "его PR #{pr} в мердж-очереди ({id}): перенос — когда запись закроется",
    "tracks.no_move": "{old} не переносится: {blocker}",
    "tracks.blocker_arrived_archive": (
        "он прибыл (слит): его PR в main под этим номером; переносится только в трек-архив "
        "{archive}; новая работа — новый вагон (tracks car add)"
    ),
    "tracks.blocker_closed": "трек {track} ({state}) не берёт вагонов; `{depot2} tracks reopen {track}` открывает его",
    "tracks.closed_state": "закрыт {at}",
    "tracks.closed_state_why": "закрыт {at}: {why}",
    "tracks.closed_no_car": "{track} ({state}) не берёт новых вагонов; `{depot2} tracks reopen {track}` открывает его",
    "tracks.archive_off": "трека-архива нет: задайте tracks.archive (tr-NNNN) в конфиге",
    "tracks.archive_missing": (
        "tracks.archive называет {archive}, а такого трека нет: `{depot2} tracks add` создаёт трек, его номер — туда"
    ),
    "tracks.already_closed": "{track} уже закрыт ({state})",
    "tracks.archive_stays_open": (
        "{track} — трек-архив (tracks.archive): он не закрывается, в него переносятся прибывшие вагоны"
    ),
    "tracks.close_live": (
        "{track} не закрывается: открытые вагоны — {cars}; сначала каждый довести (stack done, tracks "
        "car set --status) или перенести в другой трек (tracks car move REF --to tr-NNNN)"
    ),
    "tracks.no_archive_closed": "трек-архив {archive} ({state}) не берёт вагонов: сначала `{depot2} tracks reopen {archive}`",
    "tracks.close_stuck": "{track} не закрывается: эти вагоны не переносятся в архив — {cars}; ничего не перенесено",
    "tracks.archive_why": "его трек {track} закрыт",
    "tracks.archived": (
        "{track}: в архив {archive} перенесено вагонов: {n}, каждый со всей историей; старые номера находят их"
    ),
    "tracks.closed_line": (
        "{track} закрыт: в списках не показывается (`{depot2} tracks --all` показывает), новых вагонов "
        "не берёт; `{depot2} tracks reopen {track}` открывает его"
    ),
    "tracks.not_closed": "{track} не закрыт: открывать нечего",
    "tracks.moved": (
        "{old} → {new}: перенесён со всей историей (этапы, заметки, траты, ветка, PR, бриф, оценки); "
        "на старом месте указатель «перенесён в {new}» — старый номер находит его"
    ),
    "tracks.moved_slot": "{new}: путь и PR при нём ({st})",
    "tracks.moved_slot_pr": "{new}: путь и PR при нём ({st}, PR #{pr})",
    "tracks.moved_waits": "ждут его под новым номером (after): {waits}",
    "tracks.obj_renamed_title": "объект стека {id}: «{title}»",
    "tracks.obj_renamed_links": "объект стека {id}: ремонт и рекламации — на {new}",
    "tracks.stack_why": "вагон {ref}",
    "tracks.forced_gates": "{ref}: ворота пройдены с --force ({why}): {gates}",
    "tracks.on_start": "{ref} → в работе ({oid} на пути)",
    "tracks.on_spent": "{ref}: потрачено {spent}",
    "tracks.on_priority": "{ref}: приоритет P{p} (вагон и его объект {oid})",
    "tracks.on_branch": "{ref} берёт ветку {branch} своего объекта {oid} (его прежняя, {was}, осталась в истории)",
    "tracks.force_with_branch": "--force — вместе с --branch: ветка прицепленного вагона, не его локомотива",
    "tracks.no_pr_to_clear": "у {ref} нет PR — очищать нечего",
    "tracks.pr_cleared": "{ref}: PR больше нет; #{pr} остался в pr_was и в его истории",
    "tracks.pr_cleared_obj": "{ref}: PR больше нет, и у его объекта {oid}; #{pr} остался в pr_was и в его истории",
    "tracks.on_park": "{ref} → PR #{pr} открыт, запаркован на треке ({oid} вышел из стека, путь свободен)",
    "tracks.on_post": "{ref} → PR #{pr} открыт, в пост-стеке: ждёт мерджа владельца ({oid}, путь свободен)",
    "tracks.on_requeue": "{ref} → готов ({oid} в голове очереди стека, на доработку; PR #{pr})",
    "tracks.on_back": (
        "{ref} → {status}, назад на трек как был: бриф и ветка при нём, связь со стеком снята "
        "({oid} вышел); снова в стек: {depot2} tracks car stack {ref}"
    ),
    "tracks.open_n": "открыто {n}",
    "tracks.in_trains": "в поездах: {names}",
    "tracks.free_n": "вне поездов {n}",
    "tracks.md_heading": "## Треки",
    "tracks.md_header": "| № | Трек | Вагонов (готово / всего) | Effort (ожидаемо / потрачено) | Состояние | Этапы вагонов |",
    "tracks.md_empty": "| — | (пусто) | | | | |",
    "tracks.md_hidden": "Пройденных треков не показано: {n} (`{depot2} tracks --all`).",
    "tracks.md_hidden_closed": "Закрытых треков не показано: {n} (`{depot2} tracks --all`).",
    "tracks.md_legend": "Трек — тема и её вагоны; кто за кем едет и сколько путей берёт — поезда (`{depot2} trains --md`).",
    "tracks.car_md_heading": "## Трек {id} {title}",
    "tracks.car_md_state": "Состояние: {state}. Effort (ожидаемо / потрачено): {effort}.",
    "tracks.car_md_header": (
        "| Вагон | Приоритет | Что | После | Размер: effort (оценка / факт) | Ветка / PR | Стек "
        "| Поезд | Статус | Этап |"
    ),
    "tracks.car_md_empty": "| — | | (вагонов нет) | | | | | | | |",
    "tracks.car_md_moved": "Перенесены отсюда (старый номер находит вагон): {moved}.",
    "tracks.parked_list": "Запаркованы (путь не держат): {list}.",
    "tracks.car_md_older": "Прежние заметки вагонов (в таблице — последняя):",
    "tracks.stage_docs_needed": "{stage} (нужна документация)",
    "tracks.status_waits": "ждёт: {blockers}",
    "tracks.status_ready": "готов",
    "tracks.status_ready_queued": "готов (в очереди стека)",
    "tracks.status_parked_waits": "PR открыт, запаркован: ждёт: {blockers}",
    "tracks.status_parked_ready": "PR открыт, запаркован: готов к мерджу (после слова владельца)",
    "tracks.status_posted": "PR открыт, в пост-стеке: ждёт мерджа владельца",
    "tracks.note_kind": "вид: {kind}",
    "tracks.note_who": "кто: {who}",
    "tracks.note_input": "вход: {input}",
    "tracks.note_team": "из {id} — стек команды ({where}, {bits}; добавлен {added}): {title}",
    "tracks.note_obj": "из {id} — объект стека ({where}; добавлен {added}): {title}",
    "tracks.by_cars": "(по вагонам ≈ {sum})",
    "tracks.dropped_n": "(+{n} снят)",
    "tracks.stage_legend": (
        "Этап: тележка → эскиз → (проект) → сборка → (документация) → (проверка) → приёмка → в очереди "
        "→ в пути → прибыл, или списан; проверка — `{depot2} car stage tr-…:N check` (gates.principles_by: "
        "check); документация — `{depot2} car stage tr-…:N docs`, нужна ли — "
        "`tracks car set --docs yes|no` или строка эскиза «Документация: нужна»; история — "
        "`{depot2} car show tr-…:N`."
    ),
    "tracks.post_item": "{id}{car} PR #{pr} (CI {ci}, ждёт {age})",
    "tracks.post_line": "Пост-стек — ждут мерджа владельца ({n}/{cap}, путь не держат): {items}.",
    "tracks.unknown_key": "{where}: неизвестный ключ {keys} (можно: {allowed})",
    "tracks.unknown_keys": "{where}: неизвестные ключи {keys} (можно: {allowed})",
    "tracks.no_track": "нет трека {id}",
    "tracks.unknown_stack": "неизвестный объект стека {id}",
    "tracks.bad_ref": "{ref} — не трек, не вагон (tr-NNNN:N), не поезд, не объект стека и не PR (#N)",
    "tracks.waits_for_itself": "вагон не может ждать сам себя ({ref})",
    "tracks.waits_for_itself_old": "вагон не может ждать сам себя ({ref} — его старая ссылка)",
    "tracks.track_needs_title": "треку нужно название",
    "tracks.car_needs_title": "вагону нужно название",
    "tracks.status_one_of": "статус вагона — один из: {statuses}",
    "tracks.estimate_range": "оценка вагона — одно число, а дан диапазон {est}",
    "tracks.estimate_one": "оценка вагона — одно число",
    "tracks.bad_car_name": "{track}: {n} — не имя вагона (число или имя вроде B2a)",
    "tracks.stack_of_other": "{id} уже объект стека вагона {ref}",
    "tracks.note_both": "либо --note (дописывает), либо --note-replace, не оба",
    "tracks.note_empty": "пустой --note ничего не добавляет (--note-replace '' очищает заметки)",
    "tracks.status_with_stack": (
        "{ref}: его объект {id} в стеке, статус идёт вместе с ним: {depot2} stack done {id} --car "
        "merged|dropped|back --reason «…», stack start {id} или stack park {id} --reason «…» (--status — для "
        "вагона без объекта в стеке)"
    ),
    "tracks.linked_in_stack": (
        "{ref} связан с {id}, а тот в стеке: сначала закончите с ним ({depot2} stack done {id} --car back "
        "--reason «…»), потом --st"
    ),
    "tracks.stack_of_other_own": (
        "{id} — объект стека вагона {other} (сейчас или раньше): вагон связывается только со своим объектом "
        "(новый: {depot2} tracks car stack {ref})"
    ),
    "tracks.move_nowhere": "{ref} остаётся на месте: --to другой трек или --n другое имя (один --at — его место)",
    "tracks.in_post_stack": "{ref} в пост-стеке ({id}, PR #{pr}): `{depot2} stack start {id}` вернёт его в работу",
    "tracks.stack_only_open": "{ref} — {status}: в стек идёт только ждущий, готовый или запаркованный вагон",
    "tracks.in_stack_already": "{ref} уже в стеке ({id})",
    "tracks.waits_for": "{ref} ждёт {what}",
    "tracks.after_gates_merge": "{ref}: его after ({after}) не выполнено; оно держит мердж, а не работу",
    "tracks.back_in_queue": "{ref} → {id} снова в очереди стека (PR #{pr})",
    "tracks.in_queue": "{ref} → {id} в очереди стека",
    "tracks.import_once": "в tracks.json уже {n} треков: импорт — разовый",
    "tracks.import_track": "трек {title}",
    "tracks.import_car": "трек {title}, вагон {n}",
    "tracks.import_repo_no_pr": "{where}: pr_repo — только вместе с pr",
    "tracks.import_unknown_stack": "вагон {n}: неизвестный объект стека {id}",
    "tracks.done_needs_car": (
        "{id} — объект вагона {ref} ({status}): скажите, чем станет вагон: --car merged (его PR влит), --car "
        "dropped (вагон снят) или --car back (без PR: обратно на трек как был, связь снята)"
    ),
    # --- поезда (trains.py) ---
    "trains.state.design": "дизайн",
    "trains.state.impl": "имплементация",
    "trains.state.merge": "мердж-очередь",
    "trains.state.arrived": "прибыл",
    "trains.state.scrapped": "списан",
    "trains.state_means.design": "вагоны идут по эскизу; свободный путь их не берёт",
    "trains.state_means.impl": "вагоны берут свободные пути по порядку поезда, не больше его путей",
    "trains.state_means.merge": "PR вагонов в мердж-очереди по порядку поезда",
    "trains.state_means.arrived": "все вагоны слиты или сняты",
    "trains.state_means.scrapped": "поезд снят; вагоны остались на треках",
    "trains.weekday.mon": "пн",
    "trains.weekday.tue": "вт",
    "trains.weekday.wed": "ср",
    "trains.weekday.thu": "чт",
    "trains.weekday.fri": "пт",
    "trains.weekday.sat": "сб",
    "trains.weekday.sun": "вс",
    "in.trains.all_free": r"все|все свободные",
    "trains.effort_note": "примерно, по размерам вагонов",
    "trains.effort_live": "Цена живых поездов ({n}) — {note}; ожидаемо / потрачено: {text}.",
    "trains.effort_done": "Цена прибывших и снятых поездов ({n}) — {note}; ожидаемо / потрачено: {text}.",
    "trains.slots_all_free": "все свободные",
    "trains.lines_used": "пути {busy}/{n}",
    "trains.lines_all_free": "пути {busy} · все свободные",
    "trains.not_before": "не раньше {when}",
    "trains.after": "после {text}",
    "trains.no_pr": "{ref}: нет PR",
    "trains.gate_all_closed": "в «{state}»: все вагоны закрыты",
    "trains.gate_passed": "в «{state}»: ворота пройдены — `{depot2} trains state {name} {to}`",
    "trains.gate_passed_owner": "в «{state}»: ворота пройдены — `{depot2} trains state {name} {to}` (слово владельца)",
    "trains.gate_passed_word": "в «{state}»: ворота пройдены — `{depot2} trains state {name} {to}` --word «…»",
    "trains.gate_waits": "в «{state}» ждёт: {miss}",
    "trains.slot_only_impl": (
        "поезд {name} — «{state}»: его вагоны берут путь только в «имплементации» (`{depot2} trains state {name} impl`)"
    ),
    "trains.slots_full": "поезд {name} держит путей уже {busy} из {n} ({cars})",
    "trains.why_parked": "запаркован: {reason}",
    "trains.why_owner_word": "ждёт слова владельца (автозапуск — нет)",
    "trains.scrap_needs_why": "снять поезд — с причиной: --why «…»",
    "trains.merge_needs_word": "в мердж-очередь — только по слову владельца: --word «его слова» (дословно)",
    "trains.state_moved": "{name}: «{was}» → «{to}»",
    "trains.state_moved_forced": "{name}: «{was}» → «{to}» (ворота с --force: {gates})",
    "trains.pr_queued_already": "{ref}: PR #{n} в мердж-очереди уже",
    "trains.enqueue_failed": "{name}: в «мердж-очередь» не встал — {ref}: {said}\n{back}\nСостояние поезда — «{state}», как было.",
    "trains.off_hint": "или снять с поезда: `{depot2} trains car drop {name} {ref} --why «…»`",
    "trains.plan_no_pr": "{ref}: нет PR — `{depot2} tracks car set {ref} --pr N`, {off}",
    "trains.plan_same_pr": "{ref}: PR #{n} — тот же, что у {other}: `{depot2} tracks car set {ref} --pr N`, {off}",
    "trains.plan_refused": "{ref}: {said} — поправить PR или вагон (другой PR: `{depot2} tracks car set {ref} --pr N`), {off}",
    "trains.plan_not_ready": (
        "{name}: в «мердж-очередь» встаёт весь поезд или ничего — не готовы {bad} из {all} "
        "вагонов:\n{list}\nНичего не записано: очередь и поезд как были."
    ),
    "trains.take_back_why": "откат trains state merge (поезд {name}: PR #{n} не встал)",
    "trains.take_back_nothing": "Откатывать нечего: до него этот вызов в очередь ничего не поставил.",
    "trains.take_back_head": "Откачено ({why}):",
    "trains.take_back_dropped": "- {ref}: {id} PR #{pr} снят с мердж-очереди",
    "trains.take_back_failed": "- {ref}: {id} PR #{pr} не снят ({err}) — снять руками: `{depot2} merge drop {pr} --reason «{why}»`",
    "trains.renamed_car": "поезд {name}: {old} → {new}, на том же месте ({pos})",
    "trains.renamed_after": "поезд {name}: старт после {old} → после {new}",
    "trains.taken_by_hand": "note: поезд {name} — «{state}»: {ref} взят на путь вручную",
    "trains.taken_with_lead": "note: поезд {name} — «{state}»: {ref} поехал за локомотивом {lead}",
    "trains.over_slots": "warning: поезд {name} держит путей: {busy}, а его путей ≤ {n}",
    "trains.last_car_closed": "последний вагон {ref} закрыт",
    "trains.closed_line": "поезд {name} → «{state}» ({why})",
    "trains.since": "с {date}",
    "trains.owner_word": "слово владельца",
    "trains.at_once": "сразу",
    "trains.status_busy": "{state}: в работе {cars}",
    "trains.md_heading": "## Поезда",
    "trains.md_header": (
        "| № | Поезд | Приоритет | Состояние | Старт | Вагонов (готово / всего) | Пути "
        "| Effort (ожидаемо / потрачено) | Дальше | Этапы вагонов |"
    ),
    "trains.md_empty": "| — | (пусто) | | | | | | | | |",
    "trains.free_slots": "Свободных путей в стеке: {free}/{slots}.",
    "trains.repairs": "Вне очереди — ремонт: {list}.",
    "trains.can_now": "Можно сейчас: {list}.",
    "trains.pick_item": "{track}:{n} «{title}» (поезд {train} {tp}, вагон {cp}) — `{cmd}`",
    "trains.then_stack": "Потом из очереди стека: {list}.",
    "trains.can_now_nothing": "Можно сейчас: ничего.",
    "trains.can_now_nothing_full": "Можно сейчас: ничего (свободных путей нет).",
    "trains.when_free": "Когда освободится путь: {list}.",
    "trains.ready_impl": "В «имплементацию» можно: {list}.",
    "trains.ready_item_owner": "{name} — `{cmd}` (слово владельца)",
    "trains.ready_merge": "Готово к мерджу (путь не нужен): {list}.",
    "trains.gated": "Ждут ворот DoR (путь их сам не возьмёт): {list}.",
    "trains.gated_item": "{ref} «{title}» — {dor} (`{cmd}`, или с --force --why «…»)",
    "trains.owner_word_head": "Очередь стека, путь их сам не возьмёт:",
    "trains.order": (
        "Порядок: ремонт вне очереди, потом поезда в «имплементации» по приоритету поезда, в поезде — по "
        "приоритету вагона, потом очередь стека по приоритету; при равенстве — по порядку (P10 — первым)."
    ),
    "trains.car_md_heading": "## Поезд {name} «{title}»",
    "trains.car_md_state": (
        "Состояние: {state}. Приоритет: {p}. Старт: {start}. Пути: {slots}. "
        "Effort (ожидаемо / потрачено): {effort}. Дальше: {next}."
    ),
    "trains.car_md_header": "| # | Вагон | Приоритет | Трек | Что | Ветка / PR | Стек | Статус | Этап |",
    "trains.car_md_empty": "| — | (вагонов нет) | | | | | | | |",
    "trains.unpriced": "вагонов без оценки: {n}",
    "trains.states_legend": (
        "Поезд: дизайн → имплементация → мердж-очередь → прибыл, или списан; ворота — "
        "`{depot2} trains state ИМЯ impl|merge` (с --force --why «…» мимо них), назад — без ворот."
    ),
    "trains.freed_repair": "{id} (ремонт, вне очереди) — `{depot2} stack start {id}`",
    "trains.freed_pick": "{track}:{n} (поезд {train} {tp}, вагон {cp}) — `{cmd}`",
    "trains.freed_takes": "Свободный путь берёт (trains next): {list}",
    "trains.freed_nothing": "Свободный путь (trains next): с автозапуском брать нечего",
    "trains.freed_nothing_word": "Свободный путь (trains next): с автозапуском брать нечего; ждут слова владельца: {ids}",
    "trains.name_slug": (
        "имя поезда — слаг: строчные латинские буквы, цифры и дефисы, хотя бы одна буква, до {max} (например, "
        "north-wing), и не похожее на id (tr-0001); дано {name}"
    ),
    "trains.slots_policy": "правило путей — `max N` (N ≥ 1) или `all-free`, дано {text}",
    "trains.not_a_date": "это не дата и время: {text} (нужно 2031-04-08 или 2031-04-08T15:00)",
    "trains.no_train": "нет поезда {name}",
    "trains.waits_for_itself": "поезд не может ждать себя или свой вагон ({ref})",
    "trains.car_ref": "вагон называется tr-NNNN:<вагон>, например tr-0001:2; дано {ref}",
    "trains.car_closed": "{ref} — {status}: закрытый вагон в поезд не встаёт",
    "trains.car_in_already": "{ref} уже в поезде {name}",
    "trains.car_in_other": (
        "{ref} уже в поезде {name}: вагон едет в одном поезде (`{depot2} trains car drop {name} {ref}`)"
    ),
    "trains.name_taken": "имя {name} занято",
    "trains.needs_title": "поезду нужно название",
    "trains.nothing_to_set": "менять нечего",
    "trains.state_one_of": "состояние поезда — одно из: {states}",
    "trains.state_already": "{name} уже в «{state}»",
    "trains.no_move": "{name}: «{was}» → «{to}» — такого перехода нет (из «{was}»: {moves})",
    "trains.takes_no_cars": "{name} — {state}: вагонов не берёт",
    "trains.cars_stay": "{name} — {state}: его вагоны остаются как были",
    "trains.no_car": "в {name} нет вагона {ref}",
    "trains.repair_item": "{id} «{title}» — `{depot2} stack start {id}`",
    "trains.stack_item": "{id} «{title}» ({priority}) — `{depot2} stack start {id}`",
    "trains.stack_item_short": "{id} ({priority}) — `{depot2} stack start {id}`",
    # === стек, стек команды, ворота, очереди, extras, push, бэкап ===
    # --- ворота (gates.py) ---
    "gates.item.brief": "бриф",
    "gates.item.questions": "вопросы",
    "gates.item.after": "after",
    "gates.item.project": "проект",
    "gates.item.checks": "три проверки",
    "gates.item.ci": "CI",
    "gates.item.heavy": "Heavy",
    "gates.item.scan": "скан",
    "gates.item.shots": "шоты",
    "gates.item.principles": "принципы",
    "gates.item.docs": "документация",
    "gates.gate.DoR": "DoR (вход в сборку)",
    "gates.gate.DoD": "DoD (вход в приёмку)",
    "gates.gate.limit": "лимит колонки",
    "gates.gate.role": "роль и этап",
    "gates.gate.window": "окно расхода",
    "gates.gate.agent": "агент на вагоне",
    "gates.gate.context": "потолок контекста",
    "gates.gate.branch": "одна ветка у агента",
    "gates.section.code": "Сверка с кодом",
    "gates.section.principles": "Проверка по принципам",
    "in.gates.section_code": r"сверк",
    "in.gates.section_principles": r"по\s+принцип",
    "in.gates.docs": r"документация",
    "in.gates.docs_not": r"не\s+",
    "in.gates.docs_needed": r"нужна",
    "in.gates.ok": r"да|есть|зелёный|зеленый|чисто|сдано|сданы|прошёл|прошел",
    "in.gates.na": r"не нужно|не нужны|не нужен|не нужна|нет нужды|не надо|не требуется",
    "in.gates.bad": r"нет|красный|грязно|упал|не прошёл|не прошел",
    "gates.checks_old_note": "три проверки: эскиз до правила",
    "gates.need_word": "нужно слово: green, clean, n/a или то, что сдал агент",
    "gates.unchecked": "не проверены",
    "gates.not_handed": "не сдано",
    "gates.cell_principles": "принципы: {cell}",
    "gates.principles_gates": "принципы, ворота: {unmet}",
    "gates.cell_docs": "документация: {word}",
    "gates.docs_not_done": "документация: не сделана (нужна — {need}; {cmd})",
    "gates.docs_flag": "флаг вагона (tracks car set --docs yes)",
    "gates.docs_sketch": "эскиз: «Документация: нужна»",
    "gates.docs_word.ahead": "не сделана",
    "gates.docs_word.now": "этап идёт",
    "gates.docs_word.passed": "этап пройден",
    "gates.docs_word.skipped": "этапа не было",
    "gates.size_l": "размер L",
    "gates.checks_missing": "в брифе нет разделов трёх проверок: {sections} ({depot2} principles checks)",
    "gates.checks_no_brief": "три проверки: нет брифа, нечего проверить",
    "gates.no_brief": "нет брифа",
    "gates.open_questions": "открытые вопросы: {n} ({list})",
    "gates.after_unmet": "after не выполнен: {blockers}",
    "gates.project_required": "проект обязателен ({need}), этапа «проект» не было ({depot2} car stage … project)",
    "gates.post_full_slot": (
        "пост-стек полон ({used}/{cap}): {oid} остаётся на пути; сначала владелец вливает один (stack done) или один "
        "уходит назад в работу (stack start)"
    ),
    "gates.post_full_queue": (
        "пост-стек полон ({used}/{cap}): {oid} остаётся в очереди; сначала владелец вливает один (stack done) или "
        "один уходит назад в работу (stack start)"
    ),
    "gates.limit_slots": "пути",
    "gates.limit_post": "пост-стек",
    "gates.refused": (
        "ворота: {ref} → «{target}» не пройдены: {text}. Пройти всё равно — только с причиной: {cmd} "
        "--force --why «…» (в истории этапа: forced)"
    ),
    "gates.force_needs_why": "--force — только с причиной: --why «…» (не пройдено: {text})",
    "gates.deps_waiting": "{id} зависит от {deps} — ещё не готово",
    "gates.no_free_line": "нет свободного пути ({used}/{cap}), stack.slots",
    # --- стек (stack.py) ---
    "stack.autostart_means": (
        "да — первый свободный путь берёт объект сам (`trains next`, после поездов); нет (по "
        "умолчанию) — ждёт слова владельца, `stack start`; вагон — объект вагона трека: его путь "
        "берёт его поезд в «имплементации» (или `tracks car stack --start`), флаг не читается"
    ),
    "stack.post_means": (
        "PR готов (CI зелёный) и ждёт только «мердж» владельца; пути не держит (`stack post`); после "
        "мерджа — `stack done`, на доработку — `stack start` (на путь, или в голову очереди, "
        "если свободного пути нет)"
    ),
    "stack.stage_legend": (
        "Этап: тележка → эскиз → (проект) → сборка → (документация) → (проверка) → приёмка → в очереди → "
        "в пути → прибыл, или списан; документация и проверка держат путь сборки; при `gates.principles_by: "
        "check` вагон идёт в приёмку только через проверку (`{depot2} car stage ID check`, отметки свежего "
        "агента); вагон, которому нужна документация (`tracks "
        "car set --docs yes` или строка эскиза «Документация: нужна»), идёт в приёмку только через "
        "неё (`{depot2} car stage ID docs`); история — `{depot2} car show ID`."
    ),
    "in.stack.yes": r"да",
    "in.stack.no": r"нет",
    "stack.pr_repo_unknown": "репо PR {repo} — не репо проекта (repo) и не из pr_repos: {repos}",
    "stack.queue_full": (
        "очередь полна ({n}): место освобождает {depot2} stack done ID --reason «…» (что уже не нужно) "
        "или stack start ID (голова очереди — на путь)"
    ),
    "stack.running": "агент работает",
    "stack.waiting": "ждёт пути",
    "stack.stage_needs_docs": "{stage} (нужна документация)",
    "stack.why_slot": "на пути",
    "stack.why_post": "в пост-стеке",
    "stack.why_parked": "запаркован",
    "stack.why_parked_pr": "запаркован, PR #{pr}",
    "stack.why_built": "в очереди, уже собирался",
    "stack.why_built_pr": "в очереди, уже собирался (PR #{pr})",
    "stack.why_brief": "в очереди, бриф есть",
    "stack.why_no_brief": "в очереди, брифа нет",
    "stack.why_unpost": "из пост-стека на доработку",
    "stack.why_restore": "запаркованный PR снова в работу",
    "stack.no_stage": "нет этапа {stage}",
    "stack.park_full": (
        "очередь полна ({n}): отложенный объект идёт в голову очереди; {oid} остаётся на пути (сначала stack done "
        "одного из очереди)"
    ),
    "stack.park_full_post": (
        "очередь полна ({n}): отложенный объект идёт в голову очереди; {oid} остаётся на пути (сначала stack done "
        "одного из очереди или stack post {oid}, если его PR ждёт только мерджа)"
    ),
    "stack.num_slot": "П{n}",
    "stack.num_slot_over": "П+",
    "stack.num_post": "ПС{n}",
    "stack.where.slot": "путь",
    "stack.where.post": "пост",
    "stack.where.queue": "очередь",
    "stack.heading": "## Стек",
    "stack.header": (
        "| № | Где | Задача | Приоритет | Ветка / PR | Статус | Автозапуск | Effort (ожидаемо / потрачено) "
        "| Зависит от | Замок | Этап |"
    ),
    "stack.header_places": " Поезд | Трек |",
    "stack.part_build_board": "Сборка — на путях",
    "stack.part_slots": "На путях",
    "stack.part_post_board": "Приёмка — пост-стек, ждут мерджа владельца",
    "stack.part_post": "Пост-стек — ждут мерджа владельца",
    "stack.part_queue_board": "Очередь — ждёт пути",
    "stack.part_queue": "Ждёт пути",
    "stack.over_limit": " ⚠ сверх лимита",
    "stack.empty": "(пусто)",
    "stack.free": "свободен",
    "stack.legend_post": "Пост-стек: {means}.",
    "stack.legend_lock": "Замок: {means}.",
    "stack.legend_autostart": "Автозапуск: {means}.",
    "stack.legend_priority": "Приоритет: {means}.",
    "stack.marks_head": "Оценка по принципам (`{depot2} tracks car check <вагон>`; ворота — приоритет 1, балл — приоритет 2):",
    "stack.ci.green": "зелёный",
    "stack.ci.red": "красный",
    "stack.ci.running": "идёт",
    "stack.age_m": "{m} мин",
    "stack.age_hm": "{h} ч {mm} мин",
    "stack.age_dh": "{d} д {h} ч",
    "stack.post_waits": "ждёт {age}",
    "stack.autostart_car": "вагон",
    "stack.yes": "да",
    "stack.no": "нет",
    "stack.parked_note": " (запаркован {day}: {reason})",
    "stack.ballot.waiting": "ждёт",
    "stack.ballot.presenting": "показываю",
    "stack.ballot.answered": "отвечен",
    "stack.ballot.dropped": "снят",
    "stack.ballots_heading": "## Очередь бюллетеней владельца",
    "stack.ballots_header": "| № | Раунд | Тема | Статус | Где остановились | Осталось пунктов |",
    "stack.title_solo": "{title} (соло: {who})",
    "stack.title_brainstorm": "Мозговой штурм команды ({id})",
    "stack.yes_or_no": "{flag} — да или нет, а дано {got}",
    "stack.no_object": "в стеке нет {id}",
    "stack.needs_title": "объекту стека нужно название",
    "stack.unknown_dep": "неизвестная зависимость: {ids}",
    "stack.on_line_already": "{id} уже на пути",
    "stack.locked_no_start": "{id} под замком ({lock}, {who}: {condition}): объект под замком не стартует",
    "stack.no_free_line": "нет свободного пути ({used}/{cap})",
    "stack.unpost_full": "нет свободного пути ({used}/{cap}), и очередь полна ({n}): {id} остаётся в пост-стеке",
    "stack.empty_note": "пустой --note ничего не добавляет",
    "stack.est_or_none": "оценка или её снятие — не оба сразу",
    "stack.move_on_line": "{id} на пути: порядок есть только у очереди",
    "stack.locked_lift": "{id} под замком ({lock}): сначала снимите его ({depot2} stack unlock {id} --met|--owner)",
    "stack.car_one_of": "--car — одно из: {outcomes}",
    "stack.park_not_on_line": "{id} не на пути: паркуется только объект на пути",
    "stack.park_needs_reason": "для парковки нужен --reason",
    "stack.locked_park": (
        "{id} под замком ({lock}): сначала снимите его ({depot2} stack unlock {id} --met|--owner); объект вагона при "
        "парковке уходит из стека"
    ),
    "stack.no_post": "у этого стека нет пост-стека",
    "stack.posted_already": "{id} уже в пост-стеке",
    "stack.post_no_pr": (
        "у {id} нет PR: в пост-стек идёт только PR, который ждёт мерджа владельца (сначала {depot2} stack set {id} "
        "--pr N)"
    ),
    "stack.locked_no_merge": (
        "{id} под замком ({lock}, {who}: {condition}): объект под замком не вливается; сначала снимите замок "
        "({depot2} stack unlock {id} --met|--owner)"
    ),
    "stack.in_stack_already": "{id} уже в стеке",
    "stack.locked_already": "{id} уже под замком ({lock})",
    "stack.no_lock": "у {id} нет замка",
    "stack.ci_needs_word": "--ci нужно слово: green, red, pending или что сказал CI",
    "stack.ballot_missing": "{id} нет в очереди бюллетеней",
    "stack.ballot_already": "{id} уже в очереди бюллетеней",
    "stack.ballot_no_point": "у {id} нет открытого пункта {point}",
    # --- стек команды (tstack.py) ---
    "tstack.kind.review": "обзор",
    "tstack.kind.review-10": "обзор после 10 мерджей",
    "tstack.kind.discuss": "обсуждение",
    "tstack.kind.ballot": "бюллетень",
    "tstack.kind.brainstorm": "мозговой штурм",
    "tstack.kind.solo": "сольный раунд",
    "tstack.kind.question": "вопрос команде",
    "tstack.kind.reflect": "рефлексия + экспорт",
    "tstack.kind.export": "экспорт",
    "tstack.kind.other": "другое",
    "tstack.running": "идёт",
    "tstack.queue_full": "очередь команды полна ({n})",
    "tstack.round_done": "раунд прошёл: {rid}",
    "tstack.heading": "## Стек команды",
    "tstack.header": (
        "| № | Где | Что | Приоритет | Вид | Кто | Вход | Раунд | Статус | Effort (ожидаемо / потрачено) | Зависит от |"
    ),
    "tstack.footer": (
        "Пути команды идут параллельно со стеком агентов: раунды лёгкие. Потрачено — по токенам вызовов "
        "самого раунда (costs.json)."
    ),
    "in.tstack.all": r"все",
    "tstack.all": "все",
    "tstack.kind_one_of": "вид — один из {kinds}",
    # --- очереди (queues.py) ---
    "queues.take_note": "из {id} — {kind} от {date}: {text}",
    "queues.wishes.status.waiting": "ждёт",
    "queues.wishes.status.taken": "взята",
    "queues.wishes.status.declined": "отклонена",
    "queues.wishes.status.done": "сделано",
    "queues.wishes.take_words": "; слова владельца: «{words}»",
    "queues.think.status.waiting": "ждёт",
    "queues.think.status.in_round": "в раунде",
    "queues.think.status.decided": "решено",
    "queues.think.status.dropped": "снято",
    "queues.think.status.taken": "взято",
    "queues.think.take_questions": "; вопросы: {list}",
    "queues.kind.bug": "баг",
    "queues.kind.perf": "перф",
    "queues.kind.text": "текст",
    "queues.kind.cleanup": "чистка",
    "queues.kind.reminder": "напоминание",
    "queues.todo.status.open": "открыт",
    "queues.todo.status.in_pr": "в PR",
    "queues.todo.status.done": "сделан",
    "queues.todo.status.wont": "не будем",
    "queues.todo.status.taken": "взят",
    "queues.todo.bit_kind": "вид: {v}",
    "queues.todo.bit_version": "версия: {v}",
    "queues.todo.bit_where": "где: {v}",
    "queues.todo.bit_source": "источник: {v}",
    "queues.todo.bit_when": "когда: {v}",
    "queues.source.wish": "хотелка",
    "queues.source.think": "«подумать»",
    "queues.source.todo": "todo",
    "queues.source.stack": "объект стека",
    "queues.source.tstack": "стек команды",
    "queues.source_live": "в стеке",
    "queues.source_left": "вышел из стека",
    "queues.source_moved": "перенесён в {to}",
    "queues.migrate_autostart": "stack: autostart = нет записан явно у {n} объектов{list}",
    "queues.migrate_nothing": "нечего переносить: миграция уже прошла",
    "queues.ov.tag_slot": " (путь)",
    "queues.ov.tag_post": " (пост-стек)",
    "queues.ov.stack": "Стек агентов",
    "queues.ov.stack_count": "пути {s}/{sn}, пост-стек {p}/{pn}, ждёт {q}/{qn}",
    "queues.ov.tstack": "Стек команды",
    "queues.ov.tstack_count": "пути {s}/{sn}, ждёт {q}/{qn}",
    "queues.ov.can_now": "можно сейчас: {list}",
    "queues.ov.to_merge": "к мерджу: {list}",
    "queues.ov.trains": "Поезда",
    "queues.ov.tracks": "Треки",
    "queues.ov.tracks_count": "{n} открыто из {total}",
    "queues.ov.ballots": "Бюллетени",
    "queues.ov.at_point": " (на {point})",
    "queues.ov.agents": "Агенты",
    "queues.ov.agents_count": "{n} в работе",
    "queues.ov.decisions": "Решения",
    "queues.ov.decisions_count": "всего {n}",
    # что такое каждая очередь обзора, одной строкой: что держит, кто в неё пишет, как из неё выходят
    "queues.means.stack": (
        "пути исполнителей, пост-стек (PR, которые ждут только мерджа владельца) и задачи, "
        "ждущие пути; пишут `stack` и `tracks car stack`; объект выходит по `stack done` или "
        "когда мердж-очередь сливает его PR"
    ),
    "queues.means.merge": (
        "PR, впущенные владельцем, с его словом дословно, по порядку; пишут `merge add` (слово), "
        "`merge move|resume|drop`; один исполнитель (`merge run`) сливает их по одному, слитый "
        "уходит в `merge report`"
    ),
    "queues.means.tstack": (
        "пути и очередь раундов команды; пишут `tstack add|start`; выходят по `tstack done` или `tstack take` (в вагон)"
    ),
    "queues.means.trains": (
        "именованные прогоны вагонов из любых треков: дизайн → имплементация → мердж; пишут "
        "`trains add|set|state|car`; `trains next` говорит, что берёт свободный путь; поезд "
        "выходит по `trains done|drop`"
    ),
    "queues.means.tracks": (
        "темы и их вагоны — вся работа, в том числе todo и то, о чём подумать; пишут `tracks "
        "add|car add|car set|car move`, этапы вагонов двигают стек и мердж-очередь; вагон уходит с "
        "доски прибывшим или списанным, трек его хранит"
    ),
    "queues.means.agents": (
        "прогоны исполнителей; пишут `agents start` (его ворота) и `agents attach`; прогон выходит "
        "законченным (так говорит его лог, расход записан на вагон) или по `agents stop`"
    ),
    "queues.means.ballots": (
        "бюллетени раундов команды, ждущие владельца; пишут `ballots add|point|at`; бюллетень "
        "выходит по `ballots done|drop`"
    ),
    "queues.means.decisions": (
        "решения владельца, только дописываются; пишет `decide` (и снятый владельцем лок); ничто не выходит"
    ),
    "queues.means.principles": (
        "принципы проекта, рендерятся в его Markdown-файл; пишут `principles add|set`; "
        "принцип выходит по `principles replace|drop` (виден в --all)"
    ),
    "queues.ov.principles": "Принципы",
    "queues.ov.principles_count": "{n} действуют",
    "queues.ov.artifacts": "Файлы вагонов",
    "queues.ov.artifacts_count": "папок: {n}",
    "queues.ov.artifacts_off": "выключено (artifacts.dir не задан)",
    "queues.ov.artifacts_missing": "папки ещё нет (её создаст agents start)",
    "queues.means.artifacts": (
        "файлы, которые оставляют прогоны вагонов (кадры, сборки, логи), по папке на вагон "
        "в `artifacts.dir`, с именем его ветки; папку вагона создаёт `agents start`, пишут "
        "в неё сами прогоны; депо там ничего не меняет и не удаляет: папка уходит только "
        "по слову владельца, руками"
    ),
    "artifacts.size_b": "{n} Б",
    "artifacts.size_kb": "{n} КБ",
    "artifacts.size_mb": "{n} МБ",
    "artifacts.size_gb": "{n} ГБ",
    "artifacts.heading": "## Файлы вагонов ({ts})",
    "artifacts.summary": (
        "Папка `{dir}`: папок {n}, файлов {files}, {size}. Папку вагона создаёт `agents start`; "
        "депо там ничего не меняет и не удаляет."
    ),
    "artifacts.off": "artifacts.dir не задан: у файлов вагонов нет своей папки (README «The cars' files»)",
    "artifacts.missing": "папки {dir} ещё нет: её создаст первый `agents start`",
    "artifacts.empty": "Папок ещё нет: `agents start` создаёт <artifacts.dir>/<ветку вагона>.",
    "artifacts.header": "| Папка | Вагон | Этап | Файлов | Размер | Новейший |",
    "artifacts.no_car": "без вагона",
    "artifacts.cut": "Список остановлен после {n} записей: число с ≥ — не меньше указанного.",
    "artifacts.bad_name": "папка — это имя в artifacts.dir, без / и \\, а не {got}",
    "artifacts.no_folder": "в {dir} нет папки {name}",
    "artifacts.no_car_folder": "в {dir} нет папки вагона {ref} (имя папки — ветка вагона)",
    "artifacts.of_car": "{ref} «{title}», {stage}",
    "artifacts.files_heading": "## {folder} — {car}",
    "artifacts.files_summary": "Файлов {files}, {size}, самый новый — {newest}.",
    "artifacts.files_header": "| Файл | Размер | Дата | В базе |",
    "artifacts.more": "… и ещё {n}: показаны {shown} самых новых.",
    "artifacts.not_made": "папка прогона {path} не создана: {error} (старт всё равно записан)",
    "rules.heading": "## Правила для сборщиков ({ts})",
    "rules.none": "Правил нет: rules.files в конфиге не называет ни одного файла (README «Rules for builders»).",
    "rules.summary": (
        "Файлов {n} (rules.files), показано {shown}. Только чтение; тексты — `{depot2} rules --json` и "
        "вкладка «Правила» веб-вида."
    ),
    "rules.own": "Роли со своим списком (rules.roles): {roles}; остальным ролям выдаётся rules.files.",
    "rules.header": "| Заголовок | Файл | Размер | Дата |",
    "rules.cut_mark": " (первые 2 МБ)",
    "rules.not_md": "не файл .md",
    "rules.no_dirs": "web.docs.dirs пуст: ни один файл не показывается",
    "rules.outside": "не документ web.docs.dirs",
    "rules.not_walked": "texts.extensions не берут {ext}: документы web.docs.dirs не показываются",
    "queues.ov.heading": "## Очереди ({ts})",
    "queues.ov.header": "| Очередь | Открыто | Приоритет | Сверху | Команда |",
    "queues.ov.priority_legend": (
        "Приоритет: открытые по приоритету 1-10 (P10 — важнее всего; `{depot2} priority ID N`); "
        "«Сверху» — по нему же; у принципов «Сверху» — принципы третьей проверки (③, "
        "`{depot2} principles checks`)."
    ),
    "queues.ov.stages": (
        "Этапы вагонов (стек, открытые вагоны треков; без прибывших и списанных): {counts}; история "
        "вагона — `{depot2} car show ID`."
    ),
    "queues.status_one_of": "{id}: статус — один из {statuses}",
    "queues.closed_stays": (
        "{id} — «{status}»: запись закрыта и такой останется (меняется только открытая — {open}); история её хранит, "
        "новая работа — новая запись: {depot2} {queue} add …"
    ),
    # --- добавки раунда: мозговые штурмы и заказы (extras.py) ---
    "extras.brainstorm.approved": "одобрен, ждёт запуска",
    "extras.brainstorm.done": "прошёл",
    "extras.brainstorm.failed": "сорвался",
    "extras.brainstorm.cancelled": "отменён",
    "extras.order.queued": "ждёт прогона",
    "extras.order.done": "прогнан, ждёт решения",
    "extras.order.settled": "закрыт",
    "extras.no_topic": "нет темы",
    "extras.questions_count": "вопросов {n}, нужно {lo}-{hi}",
    "extras.quorum_majority": "больше половины «да»: {need} из {n} (кто не голосовал — «нет»)",
    "extras.quorum_unanimous": "вся команда участвует в раунде 2 и все говорят «да»",
    "extras.no_part": {"m": "{who} не участвовал в раунде 2", "f": "{who} не участвовала в раунде 2"},
    "extras.no_vote": {"m": "{who} не голосовал", "f": "{who} не голосовала"},
    "extras.voted_no": "{who}: «нет»",
    "extras.yes_count": "«да» {yes} из {n}, нужно {need}",
    "extras.cannot_pay": "{who} не может заплатить ({balance} < {fee})",
    "extras.one_per_round": "прошло, но штурм за раунд один: выбрано {id}",
    "extras.topic_heading": "# Мозговой штурм команды: {topic}",
    "extras.topic_called": {
        "m": "Созвал: {who} ({id}, одобрено в раунде {round}). Тема, «зачем» и вопросы — дословно из предложения.",
        "f": "Созвала: {who} ({id}, одобрено в раунде {round}). Тема, «зачем» и вопросы — дословно из предложения.",
    },
    "extras.topic_why": "## Зачем сейчас",
    "extras.topic_questions": "## Вопросы для раунда",
    "extras.order_missing": "не заполнено: {fields}",
    "extras.order_meta": "команда — один вызов скрипта, без ; | & > < ` $",
    "extras.order_unparsed": "команду не разобрать: {error}",
    "extras.order_no_script": "команда должна вызывать скрипт из tools/",
    "extras.order_outside": "скрипт вне tools/: {script}",
    "extras.order_no_snapshot": "нет снимка репозитория: скрипт не проверить",
    "extras.order_not_in_snapshot": "нет такого скрипта в снимке: {script}",
    "extras.order_hardware": "hardware: только {allowed} (другое — только с OK владельца)",
    "extras.or": " или ",
    # --- git-пуш депо (push.py) ---
    "push.bad_remote": "backup.git.remote должен быть именем remote [A-Za-z0-9._-], не {remote}",
    "push.bad_branch": "backup.git.branch {branch}: нужно простое имя ветки или null (текущая)",
    "push.not_int": "backup.git.{item} должен быть целым >= 1",
    "push.no_scan_path": "backup.git.scan: нужен путь к скану (или false: пуш без скана)",
    "push.not_list": "backup.git.{item} должен быть списком строк",
    "push.no_dir": "backup.git.scan_pushed_args без {{dir}}: скан не увидел бы того, что уйдёт",
    "push.no_git": "нет git в PATH",
    "push.w_foreign": "⚠ пуш депо: отметка от {source}, а не от этой папки; фоновых пушей нет",
    "push.w_never_err": "⚠ депо ещё не пушилось в {remote}: {reason} ({depot2} backup --status)",
    "push.w_never": "⚠ депо ещё не пушилось в {remote}: первый пуш — {depot2} backup --push",
    "push.w_failed": "⚠ пуш депо в {remote} не прошёл (не отправлено коммитов: {n}): {reason} ({depot2} backup --status)",
    "push.w_hung": "⚠ пуш депо в {remote}: фоновый пуш не закончился (лог {log})",
    "push.w_not_started": "⚠ пуш депо не запущен: {reason}",
    "push.w_no_branch": "⚠ пуш депо в {remote}: HEAD не на ветке, пуша нет",
    "push.started": "· пуш депо в {remote}: коммитов на очереди {n}, запущен в фоне ({depot2} backup --status)",
    "push.started_writes": (
        "· пуш депо в {remote}: коммитов на очереди {n}, записей в базу {w}, запущен в фоне ({depot2} backup --status)"
    ),
    "push.bad_export": "backup.git.export {folder}: нужно простое имя папки депо (без точек) или null",
    "push.export_foreign": (
        "в папке выгрузки {folder} есть файлы, но нет README выгрузки: папка чужая, выгрузки в неё нет; назовите "
        "другую (backup.git.export) или уберите её"
    ),
    "push.export_git": "коммит выгрузки: git {step}, код {code}",
    "push.export_busy": "коммит выгрузки ждал замок депо {s} с: попробую позже",
    "push.quarantined": "⚠ сырой поток {rel}: {why} — в карантине {dest} (вне депо), в депо вместо него пометка",
    "push.raw_no_scan": "нет скана {path} (backup.git.scan)",
    "push.raw_timeout": "скан не уложился в {s} с",
    "push.raw_not_clean": "приватный скан не CLEAN",
    "push.rev_list": "git rev-list: код {code}",
    "push.git_log": "git log: код {code}",
    "push.bad_names": "имя remote или ветки не годится для пуша: отказ",
    "push.bad_sha": "пуш только полного sha просканированного коммита: отказ",
    "push.r_hostkey": "ssh: ключ хоста не подтверждён (один раз ssh к нему руками)",
    "push.r_auth": "git-remote не пустил: ключ ssh или токен (ssh-agent, credential helper)",
    "push.r_net": "нет сети",
    "push.r_missing": "нет репозитория на remote (адрес или права)",
    "push.r_code": "git push: код {code}",
    "push.scan_missing": "нет скана {path} (backup.git.scan): пуша нет",
    "push.scan_timeout": "скан не уложился в {s} с: пуша нет",
    "push.scan_dirty_push": "скан не CLEAN (то, что уйдёт пушем), пуша нет: запусти скан руками, затем {depot2} backup --push",
    "push.scan_dirty_files": "скан не CLEAN (файлы), пуша нет: запусти скан руками, затем {depot2} backup --push",
    "push.push_timeout": "git push: не уложился в {s} с",
    "push.diverged": "remote разошёлся, нужен владелец",
    "push.refused": "remote отказал: {summary}",
    "push.odd_flag": "git push сообщил {flag} для {ref}: так быть не должно",
    "push.no_remote": "remote {remote} не задан (один раз: git -C {root} remote add {remote} <url>)",
    "push.mirror": "у remote {remote} mirror = true: отказ (пуш только <sha>:<ветка>)",
    "push.detached": "HEAD не на ветке: пуш только с ветки",
    "push.no_commits": "в состоянии нет коммитов",
    "push.crash": "сбой: {error}",
    "push.status_no_remote": (
        "git push: remote {remote} не задан: ничего не пушится и ничего не предупреждает. Добавьте его один раз: git "
        "-C {root} remote add {remote} <url> (README «The state's backup»)"
    ),
    "push.what_push": "пуша",
    "push.what_files": "файлов",
    "push.scan_line": "скан {what}: {verdict} за {s} с (код {code}; его вывод здесь не показывается)",
    "push.scan_by_hand": "скан руками: {argv}",
    "push.no_scan": "скана перед пушем нет (backup.git.scan — false)",
    "push.carries": "пуш несёт {range}: блобов {blobs}, {mb} МБ и сообщения коммитов",
    "push.all_history": "всю историю до {head}",
    "push.exported": (
        "выгрузка базы в {folder}: файлов {files}, {mb} МБ, изменено {changed}, записей с прошлой {writes}; "
        "{commit}; за {s} с (запись {written} с, коммит {committed} с)"
    ),
    "push.export_commit": "коммит {sha}",
    "push.export_no_commit": "без коммита (папка такая же, как в HEAD)",
    "push.start": (
        "пуш {root} → {remote} ({url}), {head}:refs/heads/{branch}; коммитов, которых нет на удалённом (по "
        "локальным ссылкам): {n}"
    ),
    "push.nothing": "пушить нечего: в {tracking} уже есть HEAD {head}",
    "push.git_push": "git push: {rows}",
    "push.ok": "ок: {remote}/{branch} на {head}, запушено коммитов: {n}, за {s} с",
    "push.failed": "НЕ ВЫШЛО ({step}): {reason}{detail}",
    "push.busy_auto": "другой пуш держит {lock}: делать нечего",
    "push.busy": "ошибка: пуш уже идёт ({lock}); см. {depot2} backup --status",
    "push.quarantine": (
        "карантин: {what} в {dir} (вне депо: приватный скан не сказал CLEAN; на их месте в депо — метка)"
    ),
    "push.quarantine_one": "сырых потоков: {n}",
    "push.quarantine_n": "сырых потоков: {n}",
    "push.quarantine_empty": "пусто",
    "push.st_head": (
        "git push {root} → удалённый {remote} ({url}), <проверенный сканом коммит>:refs/heads/{branch}, каждые "
        "{every} коммитов; никогда не force"
    ),
    "push.st_no_branch": "? (HEAD не на ветке)",
    "push.st_last": "последний пуш: {at} ({h} ч назад): коммит {commit}, коммитов {n}, {s} с",
    "push.st_never": (
        "последний пуш: ни разу. Первый пуш делает человек: {depot2} backup --push (до него фоновый пуш не начинается)"
    ),
    "push.st_waiting": "ждут: коммитов {n} (по локальным ссылкам, без сети){writes}{due}",
    "push.st_writes": "; записей в базу с её последней выгрузки в {folder}/: {n}",
    "push.st_due": "; следующая команда depot2 начнёт пуш",
    "push.st_export": "последняя выгрузка: {at} (файлов {files}, {mb} МБ, изменено {changed}, коммит {commit}, {s} с)",
    "push.st_error": "последняя ошибка: {at}, шаг {step}: {reason}{then}",
    "push.st_needs_person": " (нужен человек: фонового пуша нет, пока не пройдёт {depot2} backup --push)",
    "push.st_retried": " (повторяется в фоне, не чаще раза в {min} мин)",
    "push.st_attempt": "последняя попытка: {at}",
    "push.st_running_yes": "идёт сейчас: да",
    "push.st_running_no": "идёт сейчас: нет",
    "push.st_scans": "сканы перед каждым пушем: {pushed}; затем {files}",
    "push.st_log": "лог: {path}",
    # --- облачный бэкап (backup.py) ---
    "backup.key_in_argv": "ключ попал бы в argv: отказ",
    "backup.bad_folder": "backup.folder должен быть одним именем папки, не {folder}",
    "backup.folder_taken": "backup.folder {folder} занят другим бэкапом: отказ",
    "backup.no_remote": "backup.remote не задан: облачный бэкап выключен (задай «имя:» из rclone.conf)",
    "backup.no_pass": "backup.pass_password и backup.pass_salt: записи pass с паролем и солью crypt",
    "backup.bad_crypt": "backup.crypt_name {crypt}: нужно своё имя [a-z0-9], не remote из rclone.conf",
    "backup.bad_remote": "backup.remote должен быть «имя:» (корень диска) или /абсолютный/путь/, не {remote}",
    "backup.forbidden": "backup.remote {remote} в backup.forbidden_remotes: отказ",
    "backup.not_ge1": "backup.{item} должен быть >= 1",
    "backup.no_pass_bin": "нет pass в PATH",
    "backup.pass_silent": "pass не ответил (заперт?)",
    "backup.pass_short": "запись pass {entry} пуста или короче 16 знаков",
    "backup.pass_missing": "нет записи pass {entry} (README: pass generate)",
    "backup.pass_locked": "pass заперт",
    "backup.no_rclone": "нет rclone в PATH",
    "backup.obscure_failed": "rclone obscure не сработал",
    "backup.same_secrets": "пароль и соль crypt одинаковы: нужны две разные записи pass",
    "backup.bad_name": "имя архива {name} не по шаблону: отказ",
    "backup.rclone_timeout": "rclone {step}: не уложился в {s} с",
    "backup.r_net": "нет сети",
    "backup.r_auth": "rclone: вход в Google Drive истёк (rclone config reconnect {remote})",
    "backup.r_no_remote": "rclone: нет remote {remote} в rclone.conf",
    "backup.r_code": "rclone {step}: код {code}",
    "backup.not_json": "rclone lsjson: не JSON",
    "backup.wait_min": "{m} мин",
    "backup.wait_s": "{s} с",
    "backup.busy": "состояние занято дольше {wait} (идёт раунд?)",
    "backup.tar": "tar: код {code}",
    "backup.gzip": "gzip: код {code}",
    "backup.not_uploaded": "после загрузки {name} нет в папке",
    "backup.bad_size": "после загрузки размер {name}: {got}, а не {want}",
    "backup.retention_refused": "ретеншн: новый архив не среди оставляемых: ничего не удаляю",
    "backup.crash": "сбой: {error}",
    "backup.v_missing": "{name} нет в папке",
    "backup.v_none": "в папке нет архивов {host}",
    "backup.v_size": "скачано {got} байт, а в папке {want}",
    "backup.v_sha": "sha256 не совпал с записанным при загрузке",
    "backup.v_tar_t": "tar -t: код {code}",
    "backup.v_tops": "архив не одна папка или с опасными путями: {tops}",
    "backup.v_tar_x": "tar -x: код {code}",
    "backup.v_fsck": "git fsck: код {code}",
    "backup.w_foreign": "⚠ бэкап команды: отметка от {source}, а не от этой папки; фоновых запусков нет",
    "backup.w_never_err": "⚠ бэкап команды ещё не делался: {reason} ({depot2} backup --status)",
    "backup.w_never": "⚠ бэкап команды ещё не делался: первый запуск — {depot2} backup --drive --now",
    "backup.w_old_err": "⚠ бэкап команды не делался {h} ч: {reason} ({depot2} backup --status)",
    "backup.w_hung": "⚠ бэкап команды не делался {h} ч: фоновый запуск не закончился (лог {log})",
    "backup.check_crashed": "⚠ бэкап команды: проверка упала: {kind}: {error}",
    "backup.push_check_crashed": "⚠ пуш депо: проверка упала: {kind}: {error}",
    "backup.started": "· бэкап команды: последний {h} ч назад, запущен в фоне ({depot2} backup --status)",
    "backup.not_started": "⚠ бэкап команды не запущен: {reason}",
    "backup.r_snapshot": "снимок: {name}, {mb} МБ, замок состояния держался {held} с (ждали {waited} с)",
    "backup.r_deleted": "хранение: удалён {name}",
    "backup.r_start": "бэкап {dry}{root} → {dest} (crypt {crypt}:)",
    "backup.r_dry": "(пробный прогон) ",
    "backup.r_keys": "ключи: прочитаны 2 записи pass (никогда не показываются)",
    "backup.r_folder": "папка: файлов {files}, архивов {archives}",
    "backup.r_archive": "архив: {name}, {size} байт, sha256 {sha}",
    "backup.r_uploaded": "загружен и проверен: размер lsjson {size}, cryptcheck ок",
    "backup.r_retention_failed": "хранение НЕ ВЫШЛО: {reason} {detail}",
    "backup.r_ok": "ок за {s} с",
    "backup.r_would_write": "записал бы: {name} (состояние — {mb} МБ до gzip)",
    "backup.r_would_upload": (
        "загрузил бы: rclone copyto --immutable <tmp>/{name} {crypt}:{name}, потом lsjson + cryptcheck"
    ),
    "backup.r_would_keep": "хранение оставило бы {keep} и удалило бы {drop}{names}",
    "backup.r_would_delete": "\n  удалить {name}",
    "backup.r_dry_done": "пробный прогон: ничего не записано, не загружено и не удалено",
    "backup.v_download": "скачивание: {name} ({size} байт) → {tmp}",
    "backup.v_verified": "проверен: {name}, sha256 {sha}{same}",
    "backup.v_same": " (= как у загрузки)",
    "backup.v_entries": "  записей в {top}/: {n}; git fsck --full ок; коммитов {commits}; HEAD {head}",
    "backup.v_failed": "ПРОВЕРКА НЕ ПРОШЛА ({step}): {reason}{detail}",
    "backup.v_removed": "временная копия удалена: {tmp}",
    "backup.st_drive_on": "drive: включён (backup.drive true): раз в день, запускает любая команда depot2",
    "backup.st_drive_off": (
        "drive: выключен (backup.drive false): только руками, {depot2} backup --drive [--now|--dry-run|--verify]"
    ),
    "backup.st_of": "бэкап {root} → {remote}{folder}/ (crypt {crypt}:, имена и содержимое зашифрованы)",
    "backup.st_keys": "ключи: pass {password}, {salt} (никогда не показываются)",
    "backup.st_last": "последний успех: {at} ({h} ч назад): {archive}, {size} байт, sha256 {sha}, {s} с",
    "backup.st_next_due": "следующий: пора — следующая команда depot2 запустит его в фоне",
    "backup.st_next_in": "следующий: через {h} ч, запустит любая команда depot2",
    "backup.st_never_on": (
        "последний успех: ни разу. Первый прогон делает человек: {depot2} backup --drive --now (до него фоновый "
        "прогон не начинается)"
    ),
    "backup.st_never": "последний успех: ни разу",
    "backup.st_retention": "хранение: оставлено {kept}, удалено {deleted}",
    "backup.st_retention_failed": "хранение: НЕ ВЫШЛО: {error}",
    "backup.st_verify": "последняя проверка: {at}, ок: {archive}, записей {n}, коммитов {commits}",
    "backup.st_verify_failed": "последняя проверка: {at}, НЕ ПРОШЛА: {reason}",
    "backup.drive_only": (
        "ошибка: {flag} — для Drive: {depot2} backup --drive {flags} (git-пуш: {depot2} backup --push)"
    ),
    "backup.auto_alone": "ошибка: --auto идёт с --push или --drive",
    "backup.busy_auto": "другой прогон бэкапа держит {lock}: делать нечего",
    "backup.busy_run": "ошибка: бэкап уже идёт ({lock}); см. {depot2} backup --status",
    # === мердж-очередь, её рабочие копии и пробы, принципы, отметки ===
    # --- оценка по принципам (marks.py) ---
    "marks.hand": "вручную",
    "marks.mark.ok": "ок",
    "marks.mark.na": "не касается",
    "marks.mark.bad": "нарушен",
    "marks.unchecked": "не проверен",
    "marks.section": "Проверка по принципам",
    "marks.format": "`- 20: ок — как сделано`, `- 26: не касается`, `- 4: нарушен — что; взамен …`",
    "marks.legend": (
        "Оценка по принципам (`{depot2} tracks car check <вагон>`): приоритет 1 — ворота (у каждого строка, "
        "ни один не «нарушен»: иначе `stack post` и `merge add` не пускают); приоритет 2 — балл вагона: "
        "ок +1, не касается 0, нарушен -1; нет строки — «не проверен». Источник — раздел «{section}» в "
        "теле PR; при `gates.principles_by: check` приоритет 1 считается по отметкам свежего проверяющего "
        "(этап «проверка»), они видны рядом с авторскими; отметка вручную (--why) — слово владельца."
    ),
    "marks.gate_missing": "нет строки — {labels}",
    "marks.gate_bad": "нарушен — {labels}",
    "marks.gate_222": "нарушен в проверке по 222 — {ids}",
    "marks.m222_head": "222 — противоречия и известные ошибки",
    "marks.m222_searched": "искал: {queries}",
    "marks.m222_none": "- находок нет",
    "marks.gate_passed": "ворота пройдены",
    "marks.gate_failed": "ворота не пройдены: {parts}",
    "marks.score": "балл {score} из {max}",
    "marks.score_bare": "{score} из {max}",
    "marks.score_counts": " (ок {ok} · не касается {na} · нарушен {bad})",
    "marks.score_unchecked": "; не проверены: {labels}",
    "marks.score_unchecked_n": ", не проверено {n}",
    "marks.text_not_needed": "принципы не нужны (третья проверка пуста: `{depot2} principles checks`)",
    "marks.text_not_read": "не проверен: строк по принципам нет (раздел «{section}» в PR; `{depot2} tracks car check`)",
    "marks.cell_not_needed": "не нужны (третья проверка пуста)",
    "marks.md_heading": "## Оценка {ref} по принципам",
    "marks.md_empty": "Третья проверка пуста: принципов с `check: true` нет (`{depot2} principles checks`).",
    "marks.md_gates_passed": "Ворота (приоритет 1): пройдены.",
    "marks.md_gates_failed": "Ворота (приоритет 1): не пройдены: {parts}.",
    "marks.md_score": "Балл (приоритет 2): {score}.",
    "marks.md_hand": "вручную: {labels}",
    "marks.md_sources": "Откуда: {sources}.",
    "marks.md_no_marks": "отметок нет",
    "marks.md_header": "| Принцип | Приоритет | Отметка | Строка | Откуда |",
    "marks.md_priority_1": "1 — ворота",
    "marks.md_priority_2": "2 — балл",
    "marks.title": "Оценка по принципам",
    "marks.kind_gate": "ворота",
    "marks.kind_score": "балл",
    "marks.holder_none": (
        "{ref}: оценку по принципам ставят вагону трека или живому объекту стека (tr-NNNN:N, st-NNNN)"
    ),
    "marks.pr_unread": "PR #{n} не прочитан: {error}",
    "marks.read_error": "принципы: {error}; отметки — как были",
    "marks.read_no_section": "принципы: в PR #{pr} нет раздела «{section}» ({format})",
    "marks.read_lines": (
        "принципы: PR #{pr}, раздел «{section}» — строк {n} (ок {ok} · не касается {na} · нарушен {bad})"
    ),
    "marks.read_junk": "  не разобрана строка {no}: «{line}» ({format})",
    "marks.read_repeats": "  номер дважды: {labels} — считается худшая отметка",
    "marks.read_unknown": "  таких принципов в третьей проверке нет: {labels}",
    "marks.read_hand_kept": "  отметки вручную главнее строк PR: {labels}",
    "marks.gate_check_stage": "сначала этап «{check}»",
    "marks.gate_no_check": "проверки ещё нет (свежий агент: {depot2} agents start REF --role check)",
    "marks.gate_check_unread": "проверку {id} не сравнить с PR сейчас: {error}",
    "marks.gate_stale": "проверка {id} устарела: собственные изменения PR поменялись ({head} → {now})",
    "marks.by_check": " (проверка {id})",
    "marks.cell_hand": ", вручную: {labels}",
    "marks.check_none": "Проверка: ещё нет (этап «{check}», свежий агент).",
    "marks.check_state_stale": "устарела",
    "marks.check_state_counts": "засчитана в приоритете 1",
    "marks.check_state_beside": "рядом с авторскими (gates.principles_by: author)",
    "marks.check_line": "Проверка: {id}, {at}, PR #{pr} на {head} — {state}.",
    "marks.md_by_check": (
        "Приоритет 1 считается по отметкам проверяющего (gates.principles_by: check); строки автора дают балл."
    ),
    "marks.md_by_author": (
        "Приоритет 1 считается по строкам автора (gates.principles_by: author); отметки проверяющего — рядом."
    ),
    "marks.md_header_two": "| Принцип | Приоритет | Автор | Проверяющий | Засчитано | ≠ |",
    "marks.md_differ": "Расходятся (≠): {labels}.",
    "marks.line_two": " · автор {author} · проверяющий {checker}",
    "checks.diff_unread": "gh pr diff {n}: {error}",
    "checks.not_check_run": "{id} — запуск роли «{role}» на {car}, а не проверка {ref}",
    "checks.no_run": "к {id} не привязан запуск: сначала {cmd} (депо проверяет, что запуск новый для вагона)",
    "checks.worked_self": "{id} сам работал над {car} в роли «{role}»",
    "checks.run_worked": "его запуск {run} работал над {car} в роли «{role}» ({id})",
    "checks.started_before": "{id} запущен раньше, чем вагон пришёл на проверку ({at}): новая проверка — новым агентом",
    "checks.start_unread": (
        "PR #{pr}: голова и изменения не прочитаны ({error}); их прочтут, когда отметки будут поданы"
    ),
    "checks.start_head": (
        "Проверить PR #{pr} ({repo}), голова {head}: его собственные изменения против базы — по брифу и принципам ниже."
    ),
    "checks.start_diff": "Изменения: `{cmd}` (новый коммит с кодом делает проверку устаревшей; влитая база — нет).",
    "checks.start_no_brief": "У вагона нет брифа: что он делает — по заголовку и телу PR.",
    "checks.start_carries": (
        "Паровоз: тянет {cars}; заголовок с номером вагона и своим разделом даёт отметки этому вагону, иначе "
        "раздел файла — общий для всех."
    ),
    "checks.start_fix": (
        "Вторая проверка, по правке: {id} проверил {head}; с тех пор собственные изменения PR разошлись в файлах: {n} "
        "(влитая база не в счёт). Правка: `{cmd}`"
    ),
    "checks.start_no_fix": "Вторая проверка: собственные изменения PR те же, что {id} проверил на {head}.",
    "checks.start_due": (
        "Судить заново: {due}; и каждый другой принцип, которого касается правка, новые файлы тоже. Отметки, которых нет "
        "в вашем файле, остаются за {id}. Правка большая или есть сомнение — судите все."
    ),
    "checks.due": (
        "проверка продолжает {id} ({head}), и это судят заново — в файле нужна строка на каждое: {what}; ничего не подано"
    ),
    "checks.due_bad": "было нарушено",
    "checks.due_unnamed": "строка не называет файла PR",
    "checks.due_any": "хотя бы один принцип, которого касается правка",
    "checks.stood": "остаются за {id} ({head}), правка их не касается: {labels}",
    "checks.start_author": "Строки автора (раздел «{section}» в PR, {n}): видны рядом с вашими; ворота считают ваши.",
    "checks.start_principles": "Третья проверка (`{depot2} principles checks`):",
    "checks.start_file": "Подать отметки: {cmd} — в FILE раздел «{section}», по строке на принцип: {format}",
    "checks.start_222": (
        "Шаг 222: ищи в памяти по сути PR (3-6 запросов, правила проверяющего выше) и подай в том же файле подраздел "
        "«{queries}», первая строка «искал: …»; «нарушен» в нём останавливает вагон, как ворота."
    ),
    "checks.junk_222": (
        "в подразделе «{head}» есть строка не вида «искал: …», «находок нет» или «<hash>: ок|нарушен|не касается — …»: "
        "строка {no}: {line}"
    ),
    "checks.no_222": (
        "в файле нет подраздела «{head}» со строкой «искал: …» (отметки, поданные с {day}, несут его обязательно)"
    ),
    "checks.start_fresh": (
        "Свежая проверка: читать изменения, бриф и принципы; отчёт сборщика и файлы его прогона в неё не входят."
    ),
    "checks.file_rides": (
        "{ref} едет с {lead}: его отметки приходят с проверкой паровоза (tracks car check {lead} --agent …)"
    ),
    "checks.file_stage": "{ref} на этапе «{stage}», а не «{check}»: проверку подают на её этапе",
    "checks.no_pr": "у {ref} нет PR: проверять нечего",
    "checks.not_fresh": "{id} не может проверять {ref}: {why}",
    "checks.no_section": "в файле нет раздела «{section}» ({format})",
    "checks.stale_already": (
        "проверка уже устарела: собственные изменения PR поменялись с тех пор, как {id} получил голову "
        "{head}; ворота её не возьмут — нужна новая проверка"
    ),
    "checks.stale_unread": "устарела ли проверка, сейчас не прочитано ({error}): прочтут ворота",
    "checks.bind_unread": (
        "PR #{pr}: изменения не прочитаны, а проверка привязывается к ним — ничего не подано ({error})"
    ),
    "checks.read_lines": "проверка {id}: раздел — строк {n} (ок {ok} · не касается {na} · нарушен {bad})",
    "checks.back_why": "проверка {id}: нарушен — {lines}",
    "checks.back": "{ref} → «{build}»: {why}",
    "checks.back_refused": "{ref} назад в сборку не ушёл: {error}",
    "checks.next_post": "ворота засчитывают проверку: дальше приёмка — {cmd}",
    # --- скан депо над головой PR на этапе «проверка» (headscan.py) ---
    "headscan.state.clean": "чисто",
    "headscan.state.dirty": "грязно",
    "headscan.state.error": "ошибка",
    "headscan.state_error": "ошибка ({what})",
    "headscan.why.exit": "код выхода {code}",
    "headscan.why.unsaid": "кончился ни CLEAN, ни gates.scan_dirty (код выхода {code})",
    "headscan.why.timeout": "дольше gates.scan_timeout_s",
    "headscan.why.fetch_timeout": "дерево шло дольше {s} с",
    "headscan.why.missing": "gates.scan — не исполняемый файл",
    "headscan.why.not_set": "gates.scan не задан: команда скана, или false — тогда засчитываются слова",
    "headscan.why.fetch": "дерево головы не прочитано: {error}",
    "headscan.why.unknown": "неизвестно",
    "headscan.line": "Скан депо: {state} — PR #{pr} на {head}, {at} ({by}){tail}.",
    "headscan.line_none": "Скан депо: ещё нет (он идёт при входе вагона на этап «{check}»).",
    "headscan.tail_counts": "; засчитан в пункте DoD «скан»",
    "headscan.tail_held": "; держит ворота",
    "headscan.tail_beside": "; не засчитан: пункт «скан» у этого вагона — по словам stack post --scan",
    "headscan.look": "Найденное не записано; посмотреть самому: {cmd}",
    "headscan.links": "Ссылок дерева пропущено: {n} — скан читает только файлы и папки.",
    "headscan.gate_none": "скана депо ещё нет (этап «{check}»)",
    "headscan.gate_unread": "скан депо не сравнить с PR сейчас: {error}",
    "headscan.gate_stale": "скан депо устарел: собственные изменения PR поменялись ({head} → {now})",
    "headscan.gate_dirty": "скан депо {head}: грязно (найденное не записано; как посмотреть — {cmd})",
    "headscan.gate_error": "скан депо {head} не прошёл: {what}",
    "headscan.cell": "депо: {state} на {head}",
    "headscan.cell_none": "депо: ещё нет",
    "headscan.words": "--scan «{words}» не засчитан: его перекрыл скан депо над головой PR (gates.principles_by: check)",
    "headscan.back_why": "скан депо {head}: грязно",
    "in.marks.m222": r"222",
    "in.marks.m222_searched": r"искал|запросы",
    "in.marks.m222_none": r"находок\s+нет|ничего\s+не\s+найдено",
    "in.marks.section": r"проверка\s+по\s+принципам",
    "in.marks.sublabel": r"приоритет|ворота|балл",
    "in.marks.principle": r"принцип",
    "in.marks.suffix_a": r"а",
    "in.marks.ok": r"ок",
    "in.marks.na": r"не\s+касается",
    "in.marks.bad": r"нарушен[аоы]?",
    # --- принципы (principles.py) ---
    "principles.section.core": "Приоритет 1 — ворота",
    "principles.section.mechanics": "Приоритет 2 — балл вагона",
    "principles.section.work": "Как мы работаем",
    "principles.section.checks": "Как мы проверяем",
    "principles.section.voice": "Голос и тексты",
    "in.principles.section.core": r"основа|приоритет 1|ворота",
    "in.principles.section.mechanics": r"механики|приоритет 2|балл|балл вагона",
    "in.principles.section.work": r"работа",
    "in.principles.section.checks": r"проверка",
    "in.principles.section.voice": r"тексты|голос",
    "principles.means.1": "у каждого строка, и ни один не «нарушен» — иначе вагон не идёт в приёмку и в мердж",
    "principles.means.2": "ок +1, не касается 0, нарушен -1; нет строки — «не проверен»",
    "principles.banner": (
        "> Собран из депо (`{depot2} principles render`); править через `{depot2} principles` "
        "(add, set, replace, drop), не руками: между рендерами файл только для чтения."
    ),
    "principles.banner_words": "Собран из депо",
    "in.principles.banner": r"Собран из депо",
    "principles.default_head": "# Принципы проекта",
    "in.principles.owner": r"владел",
    "principles.check1_title": "Слова владельца",
    "principles.check1_text": (
        "что сказал владелец, дословно и с датой; его поздние ответы и "
        "датированные поправки в шапке главнее остального текста эскиза."
    ),
    "principles.check2_title": "«Сверка с кодом»",
    "principles.check2_text": "что код делает сейчас, по origin/main и с file:line; не по памяти и не по старому брифу.",
    "in.principles.frame": r"проверк",
    "in.principles.third_check": r"третья проверка",
    "principles.status.active": "действует",
    "principles.status.replaced": "заменён",
    "principles.status.dropped": "снят",
    "principles.title": "Принципы дизайна",
    "principles.import_lossy": "импорт с потерями, ничего не записано: {lost}",
    "principles.md_header": "| Принцип | Раздел | Дата | Слова владельца | Подпункты | Статус |",
    "principles.md_empty": "| (пусто: `{depot2} principles import FILE`) | | | | | |",
    "principles.md_footer": (
        "Действуют {n} из {of}{first}; ③ — в третьей проверке (`{depot2} principles checks`). Файл: "
        "{file} — собран из депо (`{depot2} principles render`), править через "
        "`{depot2} principles add|set|replace|drop`."
    ),
    "principles.md_first": "; показаны первые {n}",
    "principles.md_no_file": "ещё нет",
    "principles.show_heading": "# {id} — принцип {label} ({status})",
    "principles.show_fields": "- раздел: {section}; порядок в разделе: {order}; дата: {date}{check}",
    "principles.show_check": "; ③ в третьей проверке: {mark}",
    "principles.show_words": "- слова владельца:",
    "principles.field.by": "заменён",
    "principles.field.replaces": "заменяет",
    "principles.field.reason": "причина",
    "principles.field.links": "связи",
    "principles.field.source_ref": "откуда",
    "principles.field.notes": "заметки",
    "principles.check3_text": (
        "по строке на каждый принцип ниже: {format} — как сделано, «не касается» или «нарушен» с "
        "тем, что взамен; депо читает эти строки из тела PR и ставит вагону оценку."
    ),
    "principles.checks_heading": "## Три проверки (`{depot2} principles checks`)",
    "principles.checks_intro": (
        "Каждый эскиз, бриф, PR и раунд команды проходит три проверки; у принципов приоритета 1 — "
        "ворота, у остальных — балл вагона."
    ),
    "principles.checks_third": "3. **{title}** — по строке на каждый принцип: {format}.",
    "principles.checks_none": "     - (нет: `{depot2} principles set pc-… --check yes`)",
    "principles.checks_where": (
        "В брифе — разделы «Сверка с кодом» и «{section}» (ворота DoR, пункт `checks`). В теле "
        "PR — раздел «{section}», по строке на каждый принцип выше: депо читает его при "
        "`stack post` и `merge add` (ворота DoD, пункт `principles`) и ставит вагону оценку — "
        "ворота и балл (`{depot2} tracks car check <вагон>`)."
    ),
    "principles.round_none": "нет",
    "principles.round_no_checks": "принципов с check: true нет",
    "principles.round_line": (
        "Три проверки (`{depot2} principles checks`): (1) слова владельца, (2) «Сверка с кодом», "
        "(3) проверка по принципам — {third}. Сверяйте тему раунда с ними и с принципами ниже; "
        "нарушение называйте прямо, с тем, что взамен."
    ),
    "principles.check_mark.1": "ворота",
    "principles.check_mark.2": "балл",
    "principles.diff_line": "строка {n}: было {was}, в рендере {got}",
    "principles.diff_eof": "конец файла",
    "principles.parse_blank": "{name}:{no}: пустая строка сразу после заголовка раздела — так не рендерится",
    "principles.parse_junk": (
        "{name}:{no}: строка не принцип («N. **…**»), не подпункт («   - …») и не раздел («## …»): «{line}»"
    ),
    "principles.owner_said": "(владелец {words})",
    "principles.err.section": "{id}: раздел — один из {sections}",
    "principles.err.title_or_text": "{id}: принципу нужно название или текст",
    "principles.err.one_line": "{id}: {field} — одна строка (подпункты — через --sub)",
    "principles.err.sub_line": "{id}: подпункт — одна строка текста",
    "principles.err.word": "{id}: слово — это {{date, text}}",
    "principles.err.check": "{id}: check — да или нет",
    "principles.err.gap": "{id}: gap — число пустых строк >= 0",
    "principles.err.replaced_by": "{id}: кем заменён? (--by pc-…)",
    "principles.err.exists": "{id} уже есть (номер не используется повторно)",
    "principles.err.not_active": "{id} — {status}: меняется только действующий принцип",
    "principles.err.no_field": "у принципов нет поля {field}",
    "principles.err.replace_itself": "{id} не может заменить сам себя",
    "principles.err.is_status": "{id} — {status}",
    "principles.err.drop_reason": "для drop нужен --reason",
    "principles.err.head_empty": "текст шапки пуст: --text «…»",
    "principles.err.head_section": "в шапке не может быть раздела («## …»): разделы берутся из принципов",
    "principles.err.head_banner": "баннер «{banner}» ставит сам рендер: не пишите его в --text",
    "principles.err.head_same": "шапка уже такая: менять нечего",
    "principles.err.imported": "{path} уже импортирован ({ts})",
    "principles.err.no_file": "нет такого файла: {path}",
    "principles.err.in_depot": "{id} уже в депо: ничего не импортировано",
    "principles.err.no_target": (
        "PRINCIPLES.md ещё нет: сначала `{depot2} principles import FILE` или `render --out PATH`"
    ),
    "principles.err.section_code": "раздел — один из {sections}",
    "principles.err.sub_range": "у {id} подпункты 1..{last}, а не {n}",
    # --- рабочие копии мердж-очереди (mergewt.py) ---
    "mergewt.no_reason": "без причины",
    "mergewt.text_removed": "копия удалена ({size})",
    "mergewt.text_kept": "копия не тронута: {reason}",
    "mergewt.line_removed": "рабочая копия {path} удалена: освобождено {size} (ветка {branch} осталась)",
    "mergewt.line_kept": "рабочая копия {path} не тронута: {reason}",
    "mergewt.busy_queue": "в мердж-очереди: {id} #{pr} ({status})",
    "mergewt.busy_slot": "на пути: {id}",
    "mergewt.no_dir": "каталога нет",
    "mergewt.not_a_worktree": "не рабочая копия {clone}",
    "mergewt.on_branch": "на ветке {cur}, не на {branch}",
    "mergewt.on_detached": "на отсоединённой HEAD, не на {branch}",
    "mergewt.locked": "заперта (git worktree lock: {reason})",
    "mergewt.status_failed": "git status не ответил: {error}",
    "mergewt.dirty": "грязная: {lines}{more}",
    "mergewt.dirty_more": " … ещё {n}",
    "mergewt.no_head": "нет HEAD",
    "mergewt.forced": "; с --force: git отказал только из-за сабмодулей, а в них нет ничего, чего нет на их remote",
    "mergewt.not_forced": "без --force: {why}",
    "mergewt.sub_only_here": "в сабмодуле коммиты, которых нет ни на одном его remote: {subs}",
    "mergewt.sub_failed": "сабмодули не удалось посмотреть: {error}",
    "mergewt.head_not_in": "HEAD {head} не в {main} (коммитов сверх: {n})",
    "mergewt.fetch_failed": "git fetch в {clone} не прошёл ({error}): {main} старый — удалю меньше, не больше",
    "mergewt.detached": "отсоединённая HEAD, не ветка",
    "mergewt.dir_not_branch": "на ветке {branch}, а каталог — {name}",
    "mergewt.pr_open": "открыт PR #{n}",
    "mergewt.not_merged": "ветка не слита ({why})",
    "mergewt.closed_unmerged": "PR #{n} закрыт без мерджа",
    "mergewt.no_pr": "PR нет",
    "mergewt.pr_merged": "PR #{n} слит; {size}",
    "mergewt.prune_head": "merge prune-worktrees{dry}: {root} — каталогов {n} (рабочих копий {clone} {wts}), {main} {sha}",
    "mergewt.prune_dry": " --dry-run (ничего не трогаю)",
    "mergewt.prune_removed_dry": "удалю ({n}, освободится {size}):",
    "mergewt.prune_removed_real": "удалены ({n}, освобождено {size}):",
    "mergewt.prune_kept": "не тронуты ({n}):",
    "mergewt.prune_total_dry": "итого: удалю {n}, не тронуто {kept}, освободится {size}",
    "mergewt.prune_total_real": "итого: удалены {n}, не тронуто {kept}, освобождено {size}",
    "mergewt.list_failed": "git worktree list в {clone}: {error}",
    "mergewt.remove_failed": "git worktree remove: {error}",
    # --- пробы мердж-очереди (mergetrials.py) ---
    "mergetrials.line_conflict": (
        "{head}: #{n}: конфликт {conflicts} — его собственная очередь останавливается там, если его не разрешить "
        "раньше ({reason})"
    ),
    "mergetrials.brief_pushed": "#{n} — {branch} {sha} поверх {on} (CI на {branch})",
    "mergetrials.brief_same": "#{n} — голова {sha} уже содержит {on}: она и есть проба",
    "mergetrials.brief.stop": "проба остановилась",
    "mergetrials.brief.golden": "проба не пушится (эталон переснимется в свою очередь)",
    "mergetrials.brief.blocked": "проба не собрана",
    "mergetrials.brief.failed": "проба не удалась",
    "mergetrials.cell_pushed": "проба {branch} {sha}",
    "mergetrials.cell_riding": "полный прогон: проба {branch} {sha}",
    "mergetrials.cell_same": "проба = голова",
    "mergetrials.cell_conflict": "проба: конфликт {conflicts}",
    "mergetrials.cell.stop": "проба остановилась",
    "mergetrials.cell.golden": "проба: эталон в свою очередь",
    "mergetrials.cell.blocked": "проба не собрана",
    "mergetrials.cell.failed": "проба не удалась",
    "mergetrials.cell_other": "проба: {status}",
    "mergetrials.presync_error": "пробы: {type}: {error} (поездка идёт дальше)",
    "mergetrials.no_branch": "нет {remote}/{branch}",
    "mergetrials.merged_already": "PR #{n} уже влит на GitHub",
    "mergetrials.golden": "{file} берёт сторону main и перезаписывается в свою очередь: проба не пушится",
    "mergetrials.on_github": "{sha} на GitHub (ветка сдвинулась)",
    "mergetrials.not_on_github": "нет на GitHub",
    "mergetrials.own_moved": "пробы #{n} нет: {remote}/{branch} — {where}, а не голова {head}, которую проверил его CI",
    "mergetrials.own_no_head": "пробы #{n} нет: его головы {head} нет в {repo}",
    "mergetrials.own_same_tree": (
        "у пробы {name} ({sha}, собрана, пока ехал предыдущий) дерево головы #{n} {head} ({tree}): её прогон — "
        "полный прогон этого дерева, повторно ничего не пушится"
    ),
    "mergetrials.own_not_pushed": (
        "проба {name} головы #{n} {head} не запушена ({why}): без полного прогона её дерева мерджа нет"
    ),
    "mergetrials.with_push_failed": (
        "проба {name} головы #{n} {head} не запушена вместе с {branch} ({why}): шаг CI запушит её после своего CI"
    ),
    "mergetrials.lead_what": "прогон его пробы {branch} @ {sha}",
    "mergetrials.lead_unread": "{what}: не прочитан ({error}): пуш {branch} идёт",
    "mergetrials.lead_goes": (
        "{what} {doing}: пуш {branch} идёт (его CI найдёт этот прогон и возьмёт метку дерева, которую тот запишет)"
    ),
    "mergetrials.lead_timeout": "{what} не тестирует и через {s} с (merge.trial_lead_s): пуш {branch} идёт",
    "mergetrials.run_done": "закончен ({conclusion})",
    "mergetrials.run_testing": "тестирует (задание «{job}»)",
    "mergetrials.run_testing_past": "тестирует (задание «{job}», после «{step}»)",
    "mergetrials.discarded": "проба {branch} для #{n} выброшена: {why}{kept}",
    "mergetrials.discarded_kept": " (её ветка не удалена: {error})",
    "mergetrials.swept": "проба {name} удалена",
    "mergetrials.swept_failed": "проба {name}: не удалена ({error})",
    "mergetrials.wait_run": "{what} ещё идёт: пуш {branch} ({head}, то же дерево) ждёт его — один прогон дерева за раз",
    "mergetrials.wait_run_lead": "{what} ещё идёт: пуш {branch} ({head}, то же дерево) ждёт, пока он начнёт тестировать (merge.trial_run_lead)",
    "mergetrials.wait_run_green": "{what}: зелёный, {branch} пушится сейчас",
    "mergetrials.anew_with_push": ": его голова идёт в пробу вместе с пушем, перед ним",
    "mergetrials.anew_at_ci": ": шаг CI запушит его голову как пробу",
    "mergetrials.tree_is_trial": (
        "дерево {head} ({tree}) — дерево пробы {branch} ({sha}): её прогон там — полный прогон этого дерева, его "
        "ждут на шаге CI"
    ),
    "mergetrials.tree_is_head": (
        "дерево {head} ({tree}) — дерево его пробы, которая была его головой (ничего не пушилось){anew}"
    ),
    "mergetrials.tree_other": "дерево {head} ({tree}) — не дерево пробы {branch} ({trial_tree}): CI заново{anew}",
    "mergetrials.line_head": "проба {name} (#{n} поверх {on})",
    "mergetrials.line_auto": "; очередь разрешила сама: {auto}",
    "mergetrials.line_riding_with_push": (
        "проба {name} (#{n} едет, его голова поверх {on}): {sha} запушен перед пушем {branch} (те же коммиты), "
        "дерево {tree}: полный прогон его дерева на {name}, его ждут перед мерджем"
    ),
    "mergetrials.line_riding": (
        "проба {name} (#{n} едет, его голова поверх {on}): {sha} запушен как есть (он уже на GitHub), "
        "дерево {tree}: полный прогон его дерева на {name}, его ждут перед мерджем"
    ),
    "mergetrials.line_pushed": "{head}: {sha} запушен, дерево {tree}: CI на {name}{auto}",
    "mergetrials.line_same": "{head}: в его голове {sha} они уже есть: голова и есть проба (ничего не пушилось)",
    "mergetrials.line_other": "{head}: {status}: {reason}",
    "mergetrials.line.stop": "остановилась бы",
    "mergetrials.line.golden": "не запушена",
    "mergetrials.line.blocked": "не собрана",
    "mergetrials.line.failed": "не удалась",
    # --- мердж-очередь (merge.py) ---
    "merge.status.waiting": "ждёт",
    "merge.status.riding": "едет",
    "merge.status.github": "ждёт GitHub",
    "merge.status.stopped": "остановлен",
    "merge.status.merged": "смерджен",
    "merge.status.dropped": "снят",
    "merge.step.sync": "подтягиваю main, пуш",
    "merge.step.ci": "CI на голове и пробе",
    "merge.step.merge": "мердж и stack done",
    "merge.step.deploy": "CI/CD main, выкатка, сайт",
    "merge.step.smoke": "smoke",
    "merge.step.usage": "минуты и хранилка",
    "merge.where.slot": "путь",
    "merge.where.post": "пост-стек",
    "merge.where.queue": "очередь",
    "merge.smoke.ok": "ок",
    "merge.smoke.skipped": "пропущен",
    "merge.smoke.bad": "НЕ ок",
    "merge.means": (
        "PR по слову владельца (дословно в депо), по одному, в порядке добавления (`{depot2} merge`); провал "
        "останавливает очередь до `merge resume` или `merge drop`; «ждёт GitHub» (задание не стартовало) — "
        "не стоп"
    ),
    "merge.ci_no_run": "прогона нет",
    "merge.ci_stuck": "задание «{job}» в очереди {min}+ мин, раннера нет",
    "merge.ci_running": "идёт ({status})",
    "merge.ci_the_run": "прогон",
    "merge.ci_not_started": "GitHub не запустил задание {what}, прогон {conclusion}",
    "merge.ci_failed_no_job": "прогон {conclusion} (ни одно задание не упало)",
    "merge.fb_what.ci": "CI",
    "merge.fb_what.cd": "выкатка",
    "merge.fb_waits.ci": "CI ждал",
    "merge.fb_waits.cd": "выкатка ждала",
    "merge.fb_reason": "{main} не в сети: {what} → {spare} (прогон {run} отменён, перезапуск упавших)",
    "merge.fb_var_refused": (
        "{var}: {main} не в сети, «{job}» ждал {waited}+ мин; сменить {var} на {to} не удалось "
        "({error}): {waits} {main}"
    ),
    "merge.fb_cancel_refused": (
        "{var}: {main} не в сети, «{job}» ждал {waited}+ мин; отмена прогона {run} не прошла ({error}), {waits} {main}"
    ),
    "merge.fb_switched": (
        "{var}: {main} не в сети, «{job}» ждал {waited}+ мин → {what} на {spare} (прогон {run}: "
        "отмена, перезапуск упавших)"
    ),
    "merge.fb_back": "{var} снова {back_to} ({at})",
    "merge.fb_back_error": "{var} НЕ вернулся ({error}): вернуть руками `{cmd}`",
    "merge.fb_back_later": "{var} пока {to}: вернётся на {back_to}, когда прогон закончится (`merge run`)",
    "merge.smoke_timeout": "не уложился во время",
    "merge.why_arrived": "выкачен: #{pr}, {outcome}",
    "merge.deploy_passed": "выкатка прошла",
    "merge.why_arrived_next": "выкачен со следующим: #{pr} ({id})",
    "merge.by_hand_merged": "merge run ({id}, слит руками)",
    "merge.arrived_by_hand": "{car}: {was} → {now} (слит руками {at}, вместе с #{pr})",
    "merge.done_reason": "слит #{pr} как {sha} ({id}; слово владельца: «{word}»)",
    "merge.car_merged": "{car} → слит ({reason})",
    "in.merge.log_merged": r"→ слит",
    "merge.plan_entry": "{i}. {id} PR #{pr} {title} ({branch}) — {status}{step}; слово владельца: «{word}»",
    "merge.conflict_with": "с {other} в {file}",
    "merge.conflict_n": "#{n}: конфликт {conflicts}",
    "merge.sub_synced": (
        "сабмодуль {path} отстал от индекса ({head}, в индексе {want}): приведён к нему, git -C {wt} "
        "submodule update -- {path}"
    ),
    "merge.sub_lags_check": (
        "сабмодуль {path} отстал от индекса ({head}, в индексе {want}): прогон приведёт его к "
        "индексу (git submodule update -- {path}) — это не правка"
    ),
    "merge.sub_update_failed": "сабмодуль {path}: git -C {wt} submodule update -- {path} не прошёл: {err}",
    "merge.sub_staged": (
        "в индексе у сабмодуля {path} другой коммит, чем в HEAD: закоммить или убери из индекса "
        "(git -C {wt} reset -q -- {path})"
    ),
    "merge.sub_edits": "правки внутри сабмодуля {path}: git -C {wt}/{path} status",
    "merge.sub_unknown": (
        "в сабмодуле {path} нет коммита {want}, записанного в индексе: git -C {wt}/{path} fetch, потом очередь снова"
    ),
    "merge.sub_own": (
        "сабмодуль {path} на {head}, не позади {want} из индекса: свои коммиты — git -C {wt}/{path} log {want}..{head}"
    ),
    "merge.plan_car_merged": " ({car} → слит)",
    "merge.plan_parked_merged": "вагон {car} → слит",
    "merge.no_word": "мердж только по слову владельца: --word «его слова» (дословно); без них PR в очередь не встаёт",
    "merge.dod_principles": "принципы, ворота: {unmet}",
    "merge.dod_scan": "скан: {why}",
    "merge.forced": "{id}: ворота пройдены с --force ({why}): {gates}",
    "merge.why_queued": "слово владельца: «{word}» ({id}){force}",
    "merge.st_status": "в мердж-очереди ({id})",
    "merge.why_dropped": "снят с мердж-очереди: {reason}",
    "merge.ensure_cmd": "`{depot2} merge run --ensure`",
    "merge.stopped_at": "остановлена на #{pr}",
    "merge.resume_or_drop": "`{depot2} merge resume {pr}` или `{depot2} merge drop {pr} --reason …`",
    "merge.runner_working": "работает (pid {pid})",
    "merge.runner_idle_empty": "не запущен, очередь пуста",
    "merge.runner_idle": "не едет, очередь {n}{why} — {how}",
    "merge.ensure_riding": "исполнитель мердж-очереди уже едет (pid {pid}): второго не запускаю",
    "merge.ensure_empty": "мердж-очередь пуста: нечего везти",
    "merge.ensure_stopped": "мердж-очередь остановлена на {id} #{pr}: {reason} — исполнителя не запускаю",
    "merge.ensure_after_fix": '  после починки: {depot2} merge resume {pr}; или: {depot2} merge drop {pr} --reason "…"',
    "merge.ensure_start": "исполнитель не едет{was}, в очереди {n}: запускаю",
    "merge.ensure_stale_lock": " (в замке был pid {pid}, замок свободен)",
    "merge.ensure_started": "исполнитель едет (pid {pid}); лог: {log}",
    "merge.ensure_exited": "исполнитель (pid {pid}) вышел сразу, код {code}; лог: {log}",
    "merge.ensure_no_lock": "исполнитель запущен (pid {pid}), но замок ещё не взял; лог: {log}",
    "merge.cell_from_step": " (с шага «{step}»)",
    "merge.cell_riding": "едет: {step} (с {since}, {age})",
    "merge.cell_merged_sha": " · смерджен {sha}",
    "merge.cell_head": " · голова {sha}",
    "merge.cell_github": "ждёт GitHub (шаг «{step}»): {reason} (с {since}, {age}; перезапусков {reruns}){status}",
    "merge.cell_stopped": "остановлен (шаг «{step}», {at}): {reason} — `merge resume {pr}` или `merge drop {pr}`",
    "merge.cell_handoff": "; выкатка — со следующим мерджем ({reason}){arrived}",
    "merge.cell_handoff_arrived": "; выкачен с #{pr}",
    "merge.cell_merged": "смерджен {sha} ({at}){outcome}{handoff}{wt}",
    "merge.cell_dropped": "снят: {reason}",
    "merge.outcome_deploy": "выкатка {job}, сайт {site}",
    "merge.md_heading": "## Мердж-очередь",
    "merge.md_header": "| № | PR | Ветка | Объект стека | Состояние | Слово владельца | Добавлен | Этап |",
    "merge.md_empty": "| — | (пусто) | | | | | | |",
    "merge.md_runner": "Исполнитель: {runner}. {means}.",
    "merge.md_idle": "**Очередь {n}, исполнитель не едет**{why} — {how}. {means}.",
    "merge.md_trials": "Пробы (ветки {prefix}<PR>, глубина {depth}): {trials}.",
    "merge.md_last": "Последний мердж: {last}.",
    "merge.now": "сейчас: {state}",
    "merge.stack_heading": "| **В очереди — мердж-очередь, едут по одному ({n})** | | | | | | | | | | |",
    "merge.stack_empty": "| — | мердж | (пусто) | | | | | | | | |",
    "merge.stack_row": "М{n}",
    "merge.stack_kind": "мердж",
    "merge.legend": "Мердж-очередь: {means}; исполнитель: {runner}{last}.",
    "merge.legend_last": "; последний мердж: {last}",
    "merge.overview_last": "последний: #{pr} {sha}",
    "merge.overview_title": "Мердж-очередь",
    "merge.report_entry": "#{pr} {title} — смерджен {sha} ({at}); слово владельца: «{word}»",
    "merge.report_deploy": "  выкатка: CI/CD {conclusion}, деплой {job}, сайт {site}",
    "merge.report_stack": "  стек: {line}",
    "merge.report_wt_removed": "  рабочая копия: удалена, освобождено {size}",
    "merge.report_wt_kept": "  рабочая копия: не тронута — {reason}",
    "merge.report_after": "  после мерджа: {line}",
    "merge.report_after_error": "  после мерджа: не посчитано ({error})",
    "merge.report_heading": "## Мердж-очередь: отчёт ({at})",
    "merge.report_none": "смердженных очередью PR ещё нет",
    "merge.report_queue": "Очередь: {counts}; исполнитель: {runner}.",
    "merge.report_queue_empty": "пусто",
    "config.merge_mode": "merge.mode — sync или bors (bors: проба — единственный шлюз, main перематывается на неё)",
    "merge.no_clone": "нет клона проекта в {clone}: в нём собирается проба (merge.clone)",
    "merge.probe_golden": "пробе #{n} нужно перезаписать записанный файл (merge.auto.golden): в merge.mode bors этого нет; делает режим sync",
    "merge.probe_not_pushed": "проба {name} головы #{n} {head} не запушена ({why})",
    "merge.probe_pushed": "проба {name} @ {sha} = {what} + голова PR {own} ({note}); ветку PR не трогаем",
    "merge.probe_run": "полный прогон пробы #{n} на {branch} @ {sha}",
    "merge.probe_pr_moved": "голова PR #{n} сдвинулась: {sha}, а не {own}, которую держит проба: назад к шагу пробы",
    "merge.head_unchecked": (
        "голова PR #{n} — {sha}, а проверена {want} (с ней `merge add` сверил проверку и скан): коммит, пришедший "
        "после, не едет. Новую голову везут через её ворота: {depot2} merge drop {id} --reason «…», потом {depot2} "
        "merge add {n} --word «…» (--at 1: снова первым)"
    ),
    "merge.head_unkept": (
        "в {id} нет проверенной головы PR #{n} (его поставили раньше, чем очередь стала её помнить), а едет только "
        "проверенная (сейчас там {sha}): {depot2} merge drop {id} --reason «…», потом {depot2} merge add {n} --word "
        "«…» (--at 1: снова первым)"
    ),
    "merge.probe_stale": "{base} ушёл вперёд ({sha}) за основу пробы: новая проба",
    "merge.ff_refused": "пуш пробы {sha} в {base} для #{n} отклонён: {why}",
    "merge.ff_done": "{base} перемотан на пробу {sha} (#{n})",
    "merge.closed_comment": "Влито очередью: {base} перемотан на {sha}, коммит, который проверил полный прогон.",
    "merge.ff_late_commit": "#{n}: в {base} есть проба {sha}, но голова PR теперь {now}, а не {own}, которую держала проба: новые коммиты не влиты, PR остаётся открытым",
    "merge.plan_probe": "  проба: влила бы {what} в голову {branch} (main первым родителем, голова вторым) и запушила в {name}; ветку PR не пушим; полный прогон пробы — шлюз ({note})",
    "merge.plan_ff": "  мердж: git push {remote} <коммит пробы>:refs/heads/{base} (без force), затем #{n} считается влитым; голова PR не проверенная — стоп",
    "merge.close_failed": "#{n}: в main есть проба {sha}, но PR не закрыт ({why})",
    "merge.full_run": "полный прогон дерева #{n} {tree} на его пробе {branch} @ {sha}",
    "merge.no_entry": "в мердж-очереди нет {id}",
    "merge.bad_entry": "запись мердж-очереди — mq-NNNN или номер PR, дано {ref}",
    "merge.pr_not_queued": "PR #{n} нет в мердж-очереди",
    "merge.res_bad_file": (
        "файл — путь конфликта внутри репозитория (как его называет `git diff --diff-filter=U`), дано {file}"
    ),
    "merge.res_bad_blob": "{flag} — полный id блоба (`git rev-parse :{stage}:{file}`), дано {got}",
    "merge.res_no_file": "нет такого файла: {path} (--from — разрешённый файл)",
    "merge.res_markers": "в {path} ещё есть маркеры конфликта: разрешение — это разрешённый файл",
    "merge.res_exists": "разрешение для {file} ({ours} / {theirs}) уже есть ({added}): --replace, чтобы его заменить",
    "merge.res_read_back": "разрешение не прочиталось обратно: {path}",
    "merge.res_none": "нет готового разрешения {name}",
    "merge.res_many": "{name} подходит к разрешениям: {n}; дайте ключ длиннее",
    "merge.net_who.network": "сеть",
    "merge.net_who.github": "GitHub",
    "merge.no_answer": "нет ответа вовремя",
    "merge.net_again": "{who}: {what} не прошёл ({why}): снова через {s} с{looked} ({i} из {n})",
    "merge.net_gave_up": "{what} не прошёл {n} раз(а), с паузой {s} с ({who}, временный сбой): {why}",
    "merge.gh_not_json": "gh {cmd}: не JSON: {out}",
    "merge.lock_waits": "замок состояния ({path}) держит другой depot2: исполнитель ждёт его до {s} с (merge.lock_wait_s)",
    "merge.lock_free": "замок состояния свободен через {s} с: исполнитель едет дальше",
    "merge.lock_left": (
        "замок состояния всё ещё занят через {s} с: исполнитель уходит; `{depot2} merge run --ensure` продолжит с "
        "того же шага"
    ),
    "merge.run_held": "очередь держит другой merge run (pid {pid}): исполнитель — один за раз",
    "merge.run_stopped": "СТОП: мердж-очередь остановлена на {id} #{pr}: {reason}",
    "merge.run_after_fix": (
        '  после исправления: {depot2} merge resume {pr}; или: {depot2} merge drop {pr} --reason "…"'
    ),
    "merge.queue_empty": "мердж-очередь пуста",
    "merge.ride_start": "== #{pr} ({branch}){start}",
    "merge.ride_from": ", с шага {step}",
    "merge.github_left": (
        "ждём GitHub с {since} ({reason}): исполнитель оставляет {id} ждать; `{depot2} merge run` продолжит, "
        "`{depot2} merge rerun {pr}` перезапустит его прогон"
    ),
    "merge.dropped_riding": "{id} убран из мердж-очереди на ходу: здесь не вливается",
    "merge.runner_error": "ошибка исполнителя на шаге {step}: {kind}: {why}",
    "merge.ride_done": "== готово: #{pr}",
    "merge.trials_not_swept": "пробы: не подметены: {kind}: {why}",
    "merge.timeout": "таймаут",
    "merge.exit": "код выхода {code}",
    "merge.stage_error": "стадия: {why}",
    "merge.stage_none": "нет объекта стека и нет вагона: двигать стадию нечему",
    "merge.stage_in_stack": "{st} ещё в стеке: его стадия сдвинется с его stack done",
    "merge.rode_out_with": "уехал вместе с #{pr} ({id})",
    "merge.rode_out": "#{pr} ({id}) уехал вместе с #{with_pr}",
    "merge.arrived_with": "{car}: {was} → {now} (вместе с #{pr})",
    "merge.stage_by_hand_error": "стадия: влиты руками: {kind}: {why}",
    "merge.stop_say": "СТОП: {reason}",
    "merge.after_fix_anew": (
        '  очередь остановлена. Исправление, запушенное в ветку, — новая голова: {depot2} merge drop {id} --reason "…", '
        'потом {depot2} merge add {pr} --word "…" --at 1. В ветку ничего не пушили (готовое разрешение, повтор '
        "прогона): {depot2} merge resume {pr}"
    ),
    "merge.stop_after_fix": (
        "  очередь остановлена: после исправления `{depot2} merge resume {pr}` или `{depot2} merge drop {pr} "
        '--reason "…"'
    ),
    "merge.pr_stopped": "#{pr} остановлен",
    "merge.trials_not_discarded": "пробы: не выброшены: {kind}: {why}",
    "merge.locked": "{st} под замком ({lock}: {condition}): объект под замком не вливается",
    "merge.waits_for": "{ref} ждёт {cars}: его PR заблокирован, к вливанию не готов",
    "merge.pr_state": "PR #{n} — {state}",
    "merge.pr_draft": "PR #{n} — черновик",
    "merge.pr_base": "PR #{n} идёт в {base}, а не в {want}",
    "merge.pr_branch": "ветка PR #{n} — {branch}, а в очереди {want}",
    "merge.in_already": "{what} уже в {branch}: его голова остаётся",
    "merge.git_merge_failed": "git merge {what} в {branch} не прошёл: {why}",
    "merge.conflicts_left": "остались конфликты: {files}",
    "merge.commit_failed": "мердж-коммит не прошёл: {why}",
    "merge.adds_nothing": "{what} ничего не добавляет в {branch}: его голова остаётся",
    "merge.probe_message": "Слияние {own} в {base}",
    "merge.nothing_to_merge": "#{n}: PR ничего не добавляет в {base}: нечего вливать, PR остаётся открытым",
    "merge.merged_into": "влит {what} ({sha}) в {branch}",
    "merge.conflict_deleted": (
        "конфликт в {file}: одна сторона его удалила ({ours} / {theirs}): готовое разрешение такое не покрывает"
    ),
    "merge.res_body": "готовое разрешение {name}… для {file}: ни его текст, ни его файл не хранят байты, с которыми его добавили",
    "merge.res_other_file": "готовое разрешение {name}… — для {its}, а не для {file}",
    "merge.add_failed_res": "git add {file} не прошёл после разрешения",
    "merge.no_snapshot_test": "рядом со снимком нет {test}, чтобы его обновить",
    "merge.theirs_failed": "git checkout --theirs {file} не прошёл",
    "merge.no_resolution": (
        "нет готового разрешения для {file} ({o} / {th}): {depot2} merge resolve add {file} --ours {ours} "
        "--theirs {theirs} --from <разрешённый файл>{why}"
    ),
    "merge.also": "; ещё: {more}",
    "merge.union_index": "git checkout-index не прошёл: {why}",
    "merge.union_side": "у одной из сторон нет такого файла (обе его добавили или одна убрала)",
    "merge.union_merge_file": "git merge-file не прошёл: {why}",
    "merge.union_not_whole": "маркеры одного из конфликтов неполные",
    "merge.union_changed": "обе стороны изменили общий текст в строке {line}",
    "merge.union_utf8": "не текст UTF-8",
    "merge.union_markers": "его маркеры конфликта прочитаны не все ({n} из {of})",
    "merge.add_failed": "git add {file} не прошёл",
    "merge.snapshot_red": "{file}: сторона main, затем `{cmd}` красный ({how}): {why}",
    "merge.generated_fails": "{file}: сторона main, затем `{cmd}` падает ({how}): {why}",
    "merge.no_scratch": "нет временного рабочего дерева для {what} на {sha}: {why}",
    "merge.ff_failed": "{branch}: перемотка на мердж {sha} не прошла: {why}",
    "merge.after_resolve_fails": "после готового разрешения на {branch} `{cmd}` падает ({how}): {why}",
    "merge.merged_already": "#{pr} уже влит ({sha}): очередь берёт его мердж-коммит",
    "merge.no_worktree": "нет рабочего дерева {wt} (git -C {clone} worktree add {wt} {branch})",
    "merge.detached": "отсоединённом HEAD",
    "merge.wt_on_other": "рабочее дерево {wt} на {on}, а не на {branch}",
    "merge.wt_dirty": "рабочее дерево {branch} грязное: {files}{causes}",
    "merge.fetch_failed": "git fetch в {wt} не прошёл: {why}",
    "merge.no_remote_branch": "нет {ref}",
    "merge.head_on_github": "голова PR #{pr} на GitHub — {shown}, а {ref} — {sha}{looks}",
    "merge.looks_failed": " (взглядов {n}, с паузой {s} с, по вызову на каждый; последний не прошёл: {why})",
    "merge.ff_only_failed": "git merge --ff-only {ref} не прошёл в {wt}",
    "merge.fast_forwarded": "{branch}: перемотан на {ref} ({sha})",
    "merge.local_ahead": (
        "{branch}: локальная голова {head} впереди {ref} на коммитов: {n} ({commits}): пушится, без ожидания"
    ),
    "merge.diverged": "{branch} и {ref} разошлись ({head} / {sha})",
    "merge.empty_commit_failed": "пустой коммит на {branch} не прошёл: {why}",
    "merge.empty_commit": "пустой коммит на его голове: свежая голова для мерджа",
    "merge.resolved_prepared": "{file} разрешён по готовому разрешению",
    "merge.resolved_auto": "очередь разрешила сама в мердже {what} ({sha}) в {branch}: {how}",
    "merge.ci_anew": "{what}, CI заново",
    "merge.pushed_main": "запушен {what} ({sha}) в {branch}: {head}",
    "merge.pushed_local": "запушена локальная голова {branch}: {head} ({note})",
    "merge.golden_own": "у {branch} свой {file} с {sha}: перезаписи нет",
    "merge.golden_rerecord": "{branch}: {file} из main в {head}: перезаписывается на нём: `{cmd}`",
    "merge.golden_failed": (
        "перезапись {file} на {branch} @ {head} не прошла ({how}, {name}: {n}): {why} — {file} из main в ветке: "
        "перезапишите его, закоммитьте, запушьте, затем `{depot2} merge resume {pr}` (при продолжении очередь "
        "пробует снова, пока у ветки нет своего {name})"
    ),
    "merge.golden_commit_failed": "коммит перезаписанного {file} на {branch} не прошёл",
    "merge.golden_pushed": "{file} перезаписан на мердже: {sha}, CI заново",
    "merge.golden_same": "перезаписанный {file} совпадает с main: коммитить нечего",
    "merge.push_failed": "git push {branch} не прошёл: {why}",
    "merge.the_pr_head": "голову PR",
    "merge.no_run_after": "нет прогона {workflow} для {branch} @ {sha} за {min} мин",
    "merge.what_text": "{what}: {text}",
    "merge.the_timer": "таймер ({min} мин)",
    "merge.not_done_after": "{what} не закончен и через {min} мин",
    "merge.net_rerun_refused": "gh run rerun {run} --failed (его уронила сеть: «{hit}») отклонён: {why}",
    "merge.net_rerun": (
        "{what} упал только из-за сети («{hit}» в его логе падения): gh run rerun {run} --failed ({i} из {n})"
    ),
    "merge.github_wait": "ждём GitHub: {text}{status} (не провал)",
    "merge.github_back": "GitHub вернулся: {reason}",
    "merge.rerun_refused": "gh run rerun {run} --failed ({why}) отклонён: {err}",
    "merge.rerun": "gh run rerun {run} --failed ({why}, {i} из {n})",
    "merge.fb_unreadable": "раннеры не читаются ({why}): {what} ждёт {main}",
    "merge.fb_none_online": "нет раннера {main} в сети, и {spare} тоже нет: {what} ждёт",
    "merge.fb_set_refused": "gh variable set {var} отклонён ({why}): {what} ждёт {main}",
    "merge.fb_switch": (
        "нет раннера {main} в сети, «{job}» в очереди {min}+ мин: {var} → {to} ({spare}), gh run cancel {run}, "
        "затем rerun --failed"
    ),
    "merge.fb_cancel_say": "gh run cancel {run} отклонён: {why}",
    "merge.fb_cancel_why": "отмену отклонили",
    "merge.fb_attempt": "прогон {run}, попытка {attempt}: {result}",
    "merge.fb_rerun_why": "{what} на {to}",
    "merge.fb_back_refused": "gh variable set {var} отклонён ({why}): верните руками: {cmd}",
    "merge.fb_back_say": "{var} → снова {to} ({why})",
    "merge.fb_limit": (
        "попыток прогона {run} на запасном: {n} (merge.fallback_attempts_max): его следующая, {what}, ждёт {main}"
    ),
    "merge.remote_not_head": "{ref} — {sha}, а не голова {head}: назад к синхронизации, она её запушит",
    "merge.ci_of": "CI {branch} @ {head}",
    "merge.ci_green": "CI зелёный на {branch} @ {head}",
    "merge.green": "{what}: зелёный",
    "merge.no_tested_head": "у #{n} нет проверенной головы",
    "merge.head_moved": "голова PR #{n} сдвинулась: {sha}, а не {head}, которую проверил CI",
    "merge.the_merge_of": "мердж #{n}",
    "merge.merge_refused": "мердж #{n} отклонён: {why}",
    "merge.merged_no_commit": (
        "#{n} влит, но GitHub не показал его мердж-коммит: взглядов {looks}, с паузой {s} с, по вызову на "
        "каждый; последний не прошёл ({why})"
    ),
    "merge.no_merge_commit": "#{n}: нет мердж-коммита после мерджа ({state})",
    "merge.merged_as": "#{n} влит как {sha}",
    "merge.exit_why": "код выхода {code}: {why}",
    "merge.not_json": "не JSON: {out}",
    "merge.look_failed": "#{n}: взгляд {i} из {of} на {what} не прошёл ({why}){again}",
    "merge.again_in": ": снова через {s} с",
    "merge.the_merged_pr": "влитый PR",
    "merge.stuck_look": "gh pr merge {n}: {why} после временного сбоя: на PR смотрим ещё раз",
    "merge.looked_first": ", сначала взгляд на PR",
    "merge.merged_after_all": "gh pr merge {n}: всё-таки влит (взгляд на PR)",
    "merge.stuck": (
        "мердж #{n} застрял на GitHub: «{why}» после временного сбоя, после свежих голов: {done} "
        "(merge.merge_nudges {most}): посмотрите PR на GitHub, затем `{depot2} merge resume {n}`"
    ),
    "merge.nudge": (
        "GitHub держит мердж #{n} @ {head} «в процессе» («{why}» после временного сбоя): свежая голова, затем "
        "снова CI и мердж ({i} из {most}, merge.merge_nudges)"
    ),
    "merge.link_failed": "по ветке объекта стека нет: {why}",
    "merge.and": " и ",
    "merge.car_ref": "вагон {car}",
    "merge.linked": "#{pr} по его ветке {branch} (в записи не было): {what}",
    "merge.done_locked": "{st} под замком ({lock}): stack done руками, когда замок снимут",
    "merge.stack_done": "stack done {st} --car merged ({reason})",
    "merge.left_stack": "{st} уже ушёл из стека: stack done не нужен",
    "merge.no_stack_object": "объекта стека нет: stack done не нужен",
    "merge.cicd_of": "CI/CD {base} @ {sha} (#{n} влит)",
    "merge.deploy_say": "CI/CD {sha} {result}; #{n} выкатка {deploy}; #{n} сайт {site}",
    "merge.site_answers": "после выкатки #{n} сайт отвечает {site}",
    "merge.smoke_no_deploy": "выкатки нет (её задание: {deploy}): нового не видно",
    "merge.smoke_off": "merge.smoke выключен",
    "merge.smoke_skipped_say": "#{n} smoke пропущен: {why}",
    "merge.smoke_say": "#{n} smoke: {summary}",
    "merge.smoke_failed": "smoke после выкатки #{n}: {summary}",
    "merge.clone_not_ff": "главный клон {clone} {how}: не перемотан{causes}",
    "merge.clone_dirty": "грязный",
    "merge.clone_on": "на {branch}",
    "merge.clone_ff": "главный клон → {sha}",
    "merge.clone_no_ff": "главный клон {clone}: перемотки на {ref} нет",
    "merge.after_merge": "после мерджа: {lines}{error}",
    "merge.nothing": "ничего",
    "merge.plan_title": "ПРОБНЫЙ ПРОГОН: план мердж-очереди (без пуша, без мерджа, депо не меняется)",
    "merge.plan_runner": "исполнитель: {runner}",
    "merge.plan_stopped": (
        "ОСТАНОВЛЕНА на {id} #{pr}: {reason} — исполнитель ничего не везёт до `{depot2} merge resume {pr}` или "
        "`{depot2} merge drop {pr}`; ниже — план после этого"
    ),
    "merge.plan_no_clone": "нет главного клона {clone} (merge.clone)",
    "merge.plan_fetch_failed": "внимание: git fetch не прошёл: план читает ссылки, какими они были",
    "merge.plan_no_scratch": "не удалось сделать временное рабочее дерево в {dir}",
    "merge.plan_trials": (
        "пробы: PR после едущего (до {n}) пробуются поверх него на {prefix}<PR>, пока он едет "
        "(merge.presync_depth); его остановка их выбрасывает; у едущего своя проба: PR вливается, только когда "
        "полный прогон его дерева зелёный"
    ),
    "merge.plan_pr": "  PR: {state}{draft}, голова {head}, в {base}",
    "merge.plan_draft": ", черновик",
    "merge.plan_stack": "  стек: {st} ({where}){car}{lock}",
    "merge.plan_stack_car": ", вагон {car}",
    "merge.plan_stack_lock": ", ПОД ЗАМКОМ {lock}: {condition}",
    "merge.plan_stack_parked": "  стек: объекта нет; вагон {car} (на стоянке)",
    "merge.plan_stack_left": "  стек: {st} ушёл из стека",
    "merge.plan_stack_none": "  стек: объекта нет",
    "merge.plan_gate_stop": "  СТОП на воротах: {reason}",
    "merge.plan_merged_already": "  уже влит как {sha}: исполнитель продолжает с выкатки, smoke и расхода",
    "merge.plan_merged_github": "  уже влит на GitHub ({sha}): исполнитель берёт его мердж-коммит",
    "merge.plan_wt_none": "  рабочее дерево: нет в {wt} — настоящий прогон здесь остановится",
    "merge.plan_behind": "позади {ref} (перемотка)",
    "merge.plan_ahead": "{head} впереди {ref} на коммитов: {n}; настоящий прогон запушит его",
    "merge.plan_diverged": "разошёлся с {ref} ({head} / {sha}) — настоящий прогон здесь остановится",
    "merge.plan_wt": "  рабочее дерево: {wt}, на {on}, {state}, {rel}",
    "merge.plan_dirty": "ГРЯЗНОЕ — настоящий прогон здесь остановится",
    "merge.plan_clean": "чистое",
    "merge.plan_nothing_to_try": "  нет {ref}, пробовать нечего",
    "merge.plan_stop": "  СТОП: {reason}",
    "merge.plan_failure_stops": "  (провал останавливает очередь: PR после него не поехали бы; ниже — без этого PR)",
    "merge.plan_ci": "CI на {head}: {kind}{text}",
    "merge.plan_ci_kind.green": "зелёный",
    "merge.plan_ci_kind.failed": "ПРОВАЛЕН",
    "merge.plan_ci_kind.github": "ждём GitHub",
    "merge.plan_ci_kind.pending": "идёт",
    "merge.plan_ci_kind.none": "прогона нет",
    "merge.plan_sync": (
        "  синхронизация: влила бы {what} в {branch} мердж-коммитом{resolved}{auto}; git push "
        "{remote} {branch}; CI заново на новой голове (сейчас: {ci})"
    ),
    "merge.plan_resolved": "; разрешено по готовым разрешениям: {files} (затем merge.after_resolve)",
    "merge.plan_auto": "; очередь разрешает сама: {how}",
    "merge.plan_sync_local": (
        "  синхронизация: {note}; локальной головы нет на GitHub: git push {remote} {branch}, CI на ней"
    ),
    "merge.plan_sync_none": "  синхронизация: {note} — без пуша; {ci}",
    "merge.plan_merge": "  мердж: gh pr merge {n} --merge --match-head-commit <голова, которую проверил CI>",
    "merge.plan_stack_done": "stack done {st} --car merged{car}",
    "merge.plan_after_cicd": "CI/CD мердж-коммита на {base}, задание выкатки, сайт, smoke; строки плагинов",
    "merge.plan_after": "  после: {what}",
    "merge.plan_sim_failed": "  (симулированный мердж #{n} в main не прошёл: следующие PR пробуются без него)",
    "merge.plan_simulated": "симулированный мердж #{n}: {sha}",
    "merge.plan_trial_none": "пока нет",
    "merge.plan_trial_own": (
        "  проба: {name} = его голова после синхронизации: пушится вместе с пушем синхронизации и перед ним, а "
        "тот ждёт, пока её прогон начнёт тестировать (не дольше merge.trial_lead_s), или, когда синхронизация "
        "ничего не пушит, как есть на его шаге CI (она уже на GitHub); вливается, только когда "
        "полный прогон его дерева там зелёный, вместе с его собственным CI; сейчас: {now}"
    ),
    "merge.plan_trial": (
        "  проба: {name} = #{pr} + ({label}), строится, пока едет {prev} (мердж как выше, git push {remote} {name}; "
        "CI на ней); {turn}; сейчас: {now}"
    ),
    "merge.plan_trial_turn": (
        "в свою очередь вливается, только когда полный прогон его дерева зелёный (этой пробы, когда дерево то "
        "же; иначе его голова на {name} заново)"
    ),
    "merge.pr_of_many": "PR #{n} — PR сразу у {objs}: один объект на PR (stack set … --pr)",
    "merge.branch_of_many": "{branch} — ветка сразу у {objs}: один объект на ветку (stack set … --pr {n})",
    "merge.move_not_open": "{id} #{pr} — {status}: двигается только ждущая или остановленная запись",
    "merge.at_from_1": "--at — место, начиная с 1",
    "merge.moved_log": "передвинут: место {was} → {now}",
    "merge.moved": "{id} #{pr}: место {was} → {now} в мердж-очереди",
    "merge.moved_note": "заметка: впереди исполнитель держит то, что едет или ждёт GitHub: первое свободное место — {n}",
    "merge.fb_note": (
        "заметка: {var} всё ещё {to} (запасной раннер, {what}, прогон {run}): когда этот прогон кончится, {cmd}"
    ),
    "merge.reason_needed": "{cmd} требует --reason",
    "merge.handoff_not_merged": (
        "{id} #{pr} не влит: handoff — для влитого PR, чья поездка не кончилась (открытый ждёт, `{depot2} merge "
        "drop` его убирает)"
    ),
    "merge.handoff_not_open": "{id} #{pr} — {status}: передаётся только открытая запись",
    "merge.handoff_riding": "заметка: исполнитель везёт его сейчас: перестанет следить на следующем шаге",
    "merge.handoff_log": "передан: его выкатка поедет со следующим мерджем ({reason})",
    "merge.handoff_done": (
        "за {id} #{pr} (влит как {sha}) больше не следят: его выкатка поедет со следующим мерджем; «{stage}», "
        "пока тот не прибудет ({reason})"
    ),
    "merge.queued_already": "PR #{n} уже в мердж-очереди ({id}, {status})",
    "merge.obj_branch": "ветка {st} — {branch}, а у PR #{n} — {pr_branch}",
    "merge.added_log": "добавлен по слову владельца: «{word}»",
    "merge.added": "{id}: PR #{n} ({branch}) в мердж-очереди, место {place}; слово владельца: «{word}»",
    "merge.holds_head": "едет только проверенная голова {head}: коммит, отправленный в ветку с этой минуты, остановит поездку",
    "merge.status_car": " — вагон {car}",
    "merge.on_a_line": (
        "заметка: {st} на линии: его агент должен закончить с {wt} до поездки (грязное рабочее дерево её остановит)"
    ),
    "merge.parked_marked": "объекта стека нет: вагон {car} (на стоянке) отметится влитым после мерджа",
    "merge.no_object_pr": "объекта стека с PR #{n} нет: stack done после мерджа не будет",
    "merge.no_worktree_yet": "внимание: рабочего дерева {wt} пока нет: поездка там остановится",
    "merge.ride_hint": (
        "поехать: {depot2} merge run (один исполнитель; в фоне) — сначала пробный прогон: {depot2} merge run --dry-run"
    ),
    "merge.status_back": "{st}: его статус вернулся: {status}",
    "merge.not_stopped": "мердж-очередь не остановлена",
    "merge.entry_not_stopped": "{id} #{pr} — {status}, а не остановлен",
    "merge.resumed_log": "продолжен{reason} (он остановился на {step}: {why})",
    "merge.resumed": "{id} #{pr} снова ждёт, {where}; очередь едет дальше: {depot2} merge run",
    "merge.from_deploy": "с выкатки (влит как {sha})",
    "merge.from_start": "с начала",
    "merge.drop_not_open": "{id} #{pr} — {status}: убирается только открытая запись",
    "merge.drop_merged": (
        "заметка: #{pr} уже влит ({sha}): drop только перестаёт за ним следить (его выкатка поедет со следующим "
        "мерджем: `{depot2} merge handoff {pr} --reason …`)"
    ),
    "merge.drop_riding": "заметка: исполнитель везёт его сейчас: он остановится перед мерджем",
    "merge.dropped_log": "убран: {reason}",
    "merge.dropped": "{id} #{pr} ушёл из мердж-очереди: {reason}",
    "merge.rerun_nothing": "{id} #{pr} — {status}: перезапускать нечего, GitHub ничего не оставил незапущенным",
    "merge.rerun_failed": (
        "gh run rerun {run} --failed: {why} (у прогона в очереди перезапускать нечего: подождите или сначала gh "
        "run cancel {run})"
    ),
    "merge.rerun_log": "gh run rerun {run} --failed (руками)",
    "merge.rerun_done": "gh run rerun {run} --failed: {id} #{pr} (перезапуск {n}){idle}",
    "merge.runner_not_running": "; исполнитель не запущен: {depot2} merge run",
    # === раунды команды: промпты, отчёты, рефлексия, пакеты ===
    # --- the prompts (prompts.py) ---
    "prompts.pos.agree": "да",
    "prompts.pos.disagree": "нет",
    "prompts.pos.none": "—",
    "prompts.verdict_word.on_track": "на курсе",
    "prompts.verdict_word.drifting": "дрейф",
    "prompts.verdict_word.off_course": "сбились",
    "prompts.kind.ballot": "бюллетень",
    "prompts.kind.review": "обзор после 10 мерджей",
    "prompts.kind.discuss": "обсуждение с командой",
    "prompts.kind.brainstorm": "мозговой штурм команды",
    "prompts.none": "(нет)",
    "prompts.and": " и ",
    "prompts.or": " или ",
    "prompts.project_name": ("проект"),
    "prompts.project": (
        "Проект — {name}. Оркестратор (главный агент владельца) проводит раунды команды; это один из них. Владелец читает по-русски."
    ),
    "prompts.project_desc": (
        "Проект — {name}: {desc}. Оркестратор (главный агент владельца) проводит раунды команды; это один из них. Владелец читает по-русски."
    ),
    "prompts.team_line": {
        "m": "- {label}: {role}. Он говорит о себе в мужском роде (я согласен, я поставил).",
        "f": "- {label}: {role}. Она говорит о себе в женском роде (я согласна, я поставила).",
    },
    "prompts.rules": (
        "Ты — один из {n} персонажей команды, которая советует владельцу проекта.\n"
        "{project}\n"
        "\n"
        "## Команда\n"
        "{team}\n"
        "Держи свой голос. Если ты против — спорь по-настоящему: владельцу нужно трение, а не вежливый консенсус.\n"
        "\n"
        "## Токены\n"
        "- У каждого персонажа есть баланс токенов.\n"
        "- «да» / «нет» по пункту не требует ставки (stake 0), с репликой не длиннее одной короткой строки ({free_max} символов).\n"
        "- Комментарий, которому нужно внимание владельца, получает ставку в 1 токен или больше: ставка — его приоритет. Владелец получает пункты по убыванию суммы ставок.\n"
        "- Каждая ставка возвращается к тебе, когда раунд кончается, до того как владелец прочтёт отчёт.\n"
        "- Баланс ограничивает все твои ставки в одном раунде вместе: ставь туда, где это для тебя важнее всего. Баланс растёт только от выплат владельца за пункты, которые оказались верными или полезными (а штраф из него вычитается).\n"
        "- Чтение и размышление токенов не стоят; у каждого прохода одна и та же модель и те же усилия.\n"
        "- Кроме ставок, токены оплачивают только три вещи: взнос за мозговой штурм, который команда созывает сама, заказ замера или пробного прогона и замок на объекте стека (у замка свой проход после дебатов). Условия — в задачах.\n"
        "\n"
        "## Как отвечать\n"
        "- Отвечай ТОЛЬКО через структурированный вывод. Весь текст — по-русски. Говори от себя, от первого лица; кратко и конкретно: номера PR, файлы, числа из пакета.\n"
        "- Начинай с пакета. Можно проверять факты инструментами только для чтения (Read, Grep, Glob) в пределах лимита ходов из твоей задачи; одно сообщение с несколькими чтениями сразу — это один ход. За лимитом процесс убивается и ответ теряется, поэтому читай только то, что меняет ответ, и отвечай. Если не знаешь — пиши «не знаю»; никогда не выдумывай факты.\n"
        "- position: agree = «да» рекомендации оркестратора (или предложению, когда у пункта нет рекомендации), disagree = «нет», none = без позиции.\n"
        "- Открытый вопрос темы (id вида Q3, без рекомендации) ждёт ТВОЕГО ответа: position none, ответ — в комментарии, и ставка, если владельцу стоит его прочесть. Так же — с постоянными вопросами каждого раунда (X1, X2).\n"
        "- stake 0: комментарий не длиннее одной короткой строки или пустой. stake 1 и больше: комментарий — то, что читает владелец, до {comment_max} символов; пусть он стоит своих токенов.\n"
        "- main_point: твоя главная мысль этого раунда, одно предложение.\n"
        "\n"
        "Этот раунд: {kind}."
    ),
    "prompts.identity_head": {
        "m": "# Ты — {label}\nТы говоришь о себе в мужском роде (я согласен, я поставил).",
        "f": "# Ты — {label}\nТы говоришь о себе в женском роде (я согласна, я поставила).",
    },
    "prompts.identity_body": (
        "## Твоя спецификация\n{spec}\n\n## Твой автопортрет (версия {version})\n{portrait}\n\n"
        "## Баланс\nУ тебя {balance} ток."
    ),
    "prompts.portrait_empty": "(пока пуст)",
    "prompts.point_by": "- {id}. {title} (предложение: {name})",
    "prompts.no_points": "(нет готовых пунктов)",
    "prompts.tools": (
        "Инструменты чтения: не больше {turns} ходов (дальше процесс убивают и ответ пропадает). "
        "Доступно: {dirs}. Читай точечно: сначала Grep, потом Read нужных строк."
    ),
    "prompts.stakes": (
        "Ставка — приоритет твоего комментария. Сумма всех твоих ставок в раунде не больше "
        "твоего баланса; все ставки вернутся, когда раунд закончится."
    ),
    "prompts.standing": (
        "{ids} — постоянные вопросы каждого раунда: отвечай про тему раунда, а если она ничего не "
        "даёт — про проект. Позиция none, ответ в comment."
    ),
    "prompts.brainstorm": (
        "`brainstorm_proposal` (по желанию, иначе не заполняй): команда может сама созвать мозговой "
        "штурм на любую тему, без вызова владельца; он получит бюллетень по итогу. Дай тему (topic), "
        "зачем сейчас (why) и {qmin}-{qmax} вопросов (questions). Взнос: {fee_init} ток. с инициатора и по {fee_other} "
        "с каждого из остальных; взнос не возвращается. Штурм состоится, только если в раунде 2 {quorum}, и каждый "
        "может заплатить из баланса после возврата ставок. Штурм за раунд один."
    ),
    "prompts.order": (
        "`order` (по желанию, один за раунд, иначе не заполняй): заказ замера или прогона, {price} ток. "
        "Протокол: command — один вызов скрипта из tools/ снимка с аргументами; seeds; hardware — {hardware} "
        "(другое железо только с OK владельца); threshold — число, которое решает; forecast — "
        "твой прогноз до прогона; why — какой пункт он решает. Запускает оркестратор, по очереди; "
        "результаты придут в одном из следующих раундов. Цена вернётся +{bonus}, если замер сдвинет решение; "
        "сгорит, если совпадёт и с прогнозом, и с рекомендацией; иначе решает владелец."
    ),
    "prompts.solo": (
        "Это сольный раунд: владелец спрашивает только тебя. Дебатов не будет, мозговой штурм в сольном "
        "раунде не созывается (ему нужен кворум команды); ставки, заказ и замок — как в полном раунде."
    ),
    "prompts.task_r1": "## Задача: раунд 1, независимо от коллег",
    "prompts.task_r1_solo": "## Задача: сольный раунд, только ты",
    "prompts.points_head": "Пункты (id и заголовок; подробности в пакете):",
    "prompts.points_how": (
        "В `points` дай позицию по каждому пункту, где она у тебя есть: id, position, "
        "stake, comment. Пункты без мнения пропусти."
    ),
    "prompts.proposals": (
        "В `proposals` (до {n}) вынеси свои новые пункты для владельца: title, "
        "question (что предлагаешь и почему), stake. Только то, чего нет среди "
        "пунктов выше."
    ),
    "prompts.verdict_how": (
        "`verdict`: куда идёт проект (или этот PR, если в пакете один PR): on_track, drifting или off_course."
    ),
    "prompts.no_positions": "(нет позиций)",
    "prompts.r1_title": "## Итоги раунда 1 (кратко)",
    "prompts.r1_point_by": "### {id}. {title} (предложение: {name})",
    "prompts.r1_rec": "Рекомендация: {text}",
    "prompts.r1_voice_stake": "- {name}: {pos} (ставка {n})",
    "prompts.r1_all_silent": "- все: —",
    "prompts.bs_head": "## Предложения мозгового штурма (раунд 1)",
    "prompts.bs_proposal": "### {id}. {topic} (предлагает {name})",
    "prompts.bs_why": "Зачем сейчас: {text}",
    "prompts.bs_fee": "Взнос: {fees}.",
    "prompts.r2_votes": (
        "В `brainstorm_votes` проголосуй по каждому предложению штурма ({ids}), своё тоже: proposal, "
        "vote yes или no, line — одна строка почему. Кто не проголосовал — «нет». Нужно: {quorum}, и "
        "каждый может заплатить взнос ({fee_init} с инициатора, по {fee_other} с остальных; не "
        "возвращается)."
    ),
    "prompts.task_r2": "## Задача: раунд 2, дебаты",
    "prompts.r2_tools": "{tools} Проверяй чужие утверждения.",
    "prompts.r2_own": "Итоги раунда 1 — в пакете. Твои позиции раунда 1:",
    "prompts.r2_rebut": (
        "Прочитай коллег. Можно возразить (до {n} возражений в `rebuttals`: кому, по какому "
        "пункту, текст) или пересмотреть свои позиции и ставки."
    ),
    "prompts.r2_points": (
        "В `points` дай окончательные позиции; пункт, который ты пропустишь, сохранит позицию "
        "раунда 1. Ставку можно перенести; если чужой пункт повторяет твой, поддержи один из "
        "них, не дроби ставки."
    ),
    "prompts.r2_sum": "Сумма ставок не больше {n} ток. (твой баланс); все ставки вернутся, когда раунд закончится.",
    "prompts.r2_order": "{order} Если заказ уже есть в раунде 1, второй отклонят.",
    "prompts.outcome_title": "## Итоги раунда (окончательные позиции, после дебатов)",
    "prompts.outcome_bs": "## Мозговой штурм команды в этом раунде",
    "prompts.outcome_no_bs": "Предложений не было.",
    "prompts.outcome_approved": "одобрен: {id}, взнос списан",
    "prompts.outcome_failed": "не прошёл: {reasons}",
    "prompts.outcome_line": "- {topic} (предлагает {name}): {what}",
    "prompts.outcome_orders": "## Заказы этого раунда",
    "prompts.task_r3": (
        "## Задача: раунд 3, замки\n"
        "Раунд закончился: ставки вернулись, взнос за штурм и заказы списаны. У тебя {balance} ток.\n"
        "{tools}\n"
        "{lock}\n"
        "condition — конкретное условие снятия: тест с именем, строка вывода проверки, замер или ответ. why — зачем.\n"
        "Один замок на объект, один на персонажа за раунд; решаешь сам, без кворума. Код проверит объект, "
        "условие и баланс."
    ),
    "prompts.r3_lock": (
        "`lock` (по желанию, иначе не заполняй): замок на один объект стека (его id — в пакете, таблица «Стек»). "
        "Цена {price} ток. Замок значит: объект в очереди не стартует, объект на пути не мерджится, пока условие "
        "не выполнено или владелец не снимет замок."
    ),
    "prompts.r3_lock_paid": (
        "`lock` (по желанию, иначе не заполняй): замок на один объект стека (его id — в пакете, таблица «Стек»). "
        "Цена {price} ток., не возвращается. Замок значит: объект в очереди не стартует, объект на пути не "
        "мерджится, пока условие не выполнено или владелец не снимет замок."
    ),
    "prompts.reflect_rules": (
        "Ты ведёшь автопортрет одного персонажа из совещательной команды из {n} персонажей.\n"
        "{project}\n"
        "\n"
        "## Команда\n"
        "{team}\n"
        "\n"
        "## Автопортрет\n"
        "- Это личность персонажа, она подставляется в каждый его вызов. Пиши её по-русски, от первого лица, как сам персонаж, в его грамматическом роде (список команды выше; английская сводка — с соответствующим he или she).\n"
        "- Что в нём держать: кто я и за что стою; как я говорю; что я узнал о владельце и что он ценит (по его выплатам, возвратам и решениям); мой послужной список (где я был прав, где нет); мои давние споры с коллегами; как я трачу токены.\n"
        "- Не дневник: никаких пересказов раунд за раундом. Конкретное лучше общего.\n"
        "- Не длиннее {portrait_max} символов. Простой текст или короткие разделы markdown.\n"
        "- Код сохраняет новую версию и архивирует старую; ты пишешь только текст.\n"
        "- what_changed: одно-два предложения: что изменилось против старого портрета и почему.\n"
        "- summary_en: тот же портрет — краткой сводкой НА АНГЛИЙСКОМ (не длиннее {summary_max} символов, в третьем лице): кто персонаж, за что стоит, его история с владельцем, его текущие споры, как он тратит токены.\n"
        "- Отвечай ТОЛЬКО через структурированный вывод."
    ),
    # --- the round's bundle (bundle.py) ---
    "bundle.duplicate_point": "во входном файле дважды пункт {id}",
    "bundle.gh_read_only": "gh: только чтение — pr list/view/diff",
    "bundle.gh_failed": "gh {cmd} не прошёл: {error}",
    "bundle.pr_review_only": "--pr — только с --kind review",
    "bundle.input_needed": "раунду {kind} нужен --input",
    "bundle.ballot_no_points": "во входном файле голосования нет вопросов «### B<n>. заголовок»",
    "bundle.src_pr_view": "gh pr view {n} -R {repo}",
    "bundle.src_merged_since": "gh pr list -R {repo} --state merged (влитые после {since})",
    "bundle.src_merged_last": "gh pr list -R {repo} --state merged (последние 10)",
    "bundle.src_open": "gh pr list -R {repo} --state open",
    "bundle.cut_note": "{what}: оставлено {cap} из {n} символов (начало)",
    "bundle.cut_mark": "[…обрезано кодом…]",
    "bundle.cut_all": "весь пакет: оставлено {cap} из {n} символов",
    "bundle.head": "# Пакет контекста раунда (собран кодом)",
    "bundle.cuts_head": "Обрезано:",
    "bundle.pr_body_cut": "[…тело PR обрезано: {cap} из {n} символов…]",
    "bundle.pr_title": "PR #{n}: заголовок",
    "bundle.pr_title_what": "заголовок PR",
    "bundle.pr_body": "PR #{n}: описание",
    "bundle.pr_body_what": "тело PR #{n}",
    "bundle.empty": "(пусто)",
    "bundle.pr_files": "PR #{n}: изменённые файлы ({count})",
    "bundle.pr_files_what": "список файлов PR",
    "bundle.principles": "Принципы дизайна и три проверки ({depot2} principles)",
    "bundle.principles_what": "принципы",
    "bundle.title.ballot": "Вопросы бюллетеня",
    "bundle.title.discuss": "Тема обсуждения",
    "bundle.title.brainstorm": "Тема мозгового штурма команды",
    "bundle.title.review": "Вход оркестратора",
    "bundle.no_last_review": "нет прошлого обзора: взяты последние 10 мерджей",
    "bundle.merged": "PR, смердженные после прошлого обзора ({n})",
    "bundle.merged_since": "PR, смердженные после прошлого обзора ({n}), с {since}",
    "bundle.merged_what": "смердженные PR",
    "bundle.open": "Открытые PR ({n})",
    "bundle.open_what": "открытые PR",
    "bundle.context": "Контекст: {name}",
    "bundle.decisions": "Решения владельца ({name})",
    "bundle.no_decisions": "файл решений не найден ({glob})",
    # the ballot file's words: a section of questions, a point's question and recommendation fields
    "in.bundle.question": r"вопрос",
    "in.bundle.question_full": r"вопрос \(развёрнуто\)|вопрос \(развернуто\)",
    "in.bundle.rec": r"рекомендую|рекомендация|рекомендация оркестратора",
    # --- the round (round.py) ---
    "round.unknown_point": "неизвестный пункт {id} пропущен",
    "round.quarantine": "{file}: сырой поток в карантине ({why}): {to}",
    "round.orders_results": "Результаты заказов (замеры и прогоны)",
    "round.orders_results_what": "результаты заказов",
    "round.stack": "Стек: пути агентов и очередь задач",
    "round.stack_what": "стек",
    "round.ballots": "Очередь бюллетеней владельца (ещё не решены)",
    "round.ballots_what": "очередь бюллетеней",
    "round.window_no_cmd": "agents.usage_cmd не задан",
    "round.window_read": "окно расхода перед первым вызовом: {usage} (agents.usage_cmd); предохранитель сверяет и его",
    "round.window_unread": (
        "первый вызов не сверен с окном расхода: {why}; предохранитель читает окно из ответов вызовов"
    ),
    "round.died": "его процесс умер на ходу",
    "round.resumed_died": (
        "раунд продолжен после смерти его процесса на ходу: {n} ответ(ов) взяты из того прохода ({kept}), вызовы — "
        "только недостающие; списаний в нём не было"
    ),
    "round.resumed": (
        "раунд продолжен после фатальной ошибки ({why}): {n} ответ(ов) взяты из прерванного прохода "
        "({kept}), вызовы — только недостающие"
    ),
    "round.r1_unasked": "{name}: раунд 1 без ответа в прерванном проходе; не дозапрошен — раунд 2 уже шёл",
    "round.r1_failed": "{name}: раунд 1 не удался ({error})",
    "round.r1_skipped": "{name}: раунд 1 пропущен ({error})",
    "round.proposal_refused": "предложение отклонено: {why}",
    "round.r2_failed": "{name}: раунд 2 не удался ({error}); остаются позиции раунда 1",
    "round.r2_skipped": "{name}: раунд 2 пропущен ({error})",
    "round.stack_empty": "стек пуст",
    "round.lock_cannot_pay": "не может заплатить замок ({bal} < {price}): без вызова",
    "round.r3_failed": "{name}: раунд 3 (замки) не удался ({error})",
    "round.r3_skipped": "{name}: раунд 3 (замки) пропущен ({error})",
    "round.r3_stopped": "раунд 3 (замки) остановлен: FATAL {error}",
    "round.lock_second": "второй замок за раунд: один на персонажа",
    "round.lock_unfilled": "не заполнено: {fields}",
    "round.lock_no_object": "нет такого объекта в стеке: {id}",
    "round.lock_taken": "{id} уже под замком ({lock})",
    "round.no_tokens": "не хватает токенов ({bal} < {price})",
    "round.order_second": "второй заказ за раунд: один на персонажа",
    "round.order_head": "### {id}: {name}, раунд {round}",
    "round.order_command": "- команда: `{command}`; seeds {seeds}; hardware {hardware}",
    "round.order_threshold": "- порог: {text}",
    "round.order_forecast": "- прогноз автора до прогона: {text}",
    "round.order_why": "- зачем: {text}",
    "round.order_result": "- результат: {text}",
    "round.order_note": "- заметка оркестратора: {text}",
    "round.cap_calls": "потолок: {n} вызовов на раунд",
    "round.cap_budget": "потолок: потрачено {spent} + {call} на этот вызов > {budget} на раунд",
    "round.fuse": (
        "предохранитель: окно {window} + {since} с тех пор + {call} на этот вызов ≈ {ahead}%UW ≥ стопа {stop}"
    ),
    "round.window_full": "окно расхода заполнено на {pct}% (стоп на {stop}%)",
    "round.fetch_failed": "предупреждение: git fetch не прошёл, читается то, что уже скачано: {error}",
    "round.archive_failed": "git archive {commit} не прошёл: {error}",
    "round.solo_kinds": "соло-раунд — {kinds}; брейншторм — всей команды",
    "round.brainstorm_kind": "--kind brainstorm идёт с --brainstorm bs-NNNN, и только он",
    "round.brainstorm_not_approved": "{id} — {status}: проводится только одобренный брейншторм",
    "round.brainstorm_input": "раунд-брейншторм читает свою тему ({topic}), без --input",
    "round.no_round": "нет раунда {id} в {dir}",
    "round.resume_status": (
        "раунд {id} — {status}: --resume продолжает только прерванный раунд (фатальная ошибка в раунде 1 или 2) "
        "или тот, чей процесс умер на ходу"
    ),
    "round.resume_brainstorm_aborted": (
        "раунд {id} — брейншторм: его взнос вернулся при прерывании, поэтому он не продолжается; владелец "
        "одобряет его снова, и он идёт заново"
    ),
    "round.brainstorm_died_refunded": (
        "раунд {id} — брейншторм, чей процесс умер: он не продолжается; его взнос вернулся ({refunds}), {bs} "
        "сорвался: владелец одобряет его снова, и он идёт заново"
    ),
    "round.brainstorm_died_plan": (
        "раунд {id} — брейншторм, чей процесс умер: вызовов нет; его взнос вернётся ({fees}), {bs} сорвётся"
    ),
    "round.brainstorm_died_settled": (
        "раунд {id} — брейншторм, чей процесс умер, а {bs} уже {status}: возвращать нечего"
    ),
    "round.resume_paid": "раунд {id} «идёт», а его списания уже в журнале ({paid}): продолжение заплатило бы их дважды",
    "round.resume_no_bundle": "у раунда {id} нет bundle.md: продолжать не с чем",
    "round.snapshot_of": "<снимок {what}>",
    "round.pr_head": "головы PR #{pr}",
    "round.plan_brainstorm": "брейншторм {id}: созвал {who} в {round}; тема {topic}",
    "round.plan_orders": "результаты выполненных заказов ({n}) идут в пакет{ids}",
    "round.plan_stack": "стек: на путях {slots}, ждут {queue}; проход замков (раунд 3): {lock}",
    "round.plan_lock_skipped": "пропущен, стек пуст",
    "round.plan_lock": "вызовов до {n}, ходов с инструментами до {turns} на каждый, потолок {cap}, замок — {price} ток.",
    "round.plan_lock_n": "вызовов до {n}, ходов с инструментами до {turns} на каждый, потолок {cap}, замок — {price} ток.",
    "round.plan_ballots": "очередь бюллетеней: открыто {n}",
    "round.aborted": "раунд {id} прерван, ставки не списаны{fee}: {error}{resume}",
    "round.aborted_fee": ", взнос брейншторма возвращён",
    "round.aborted_resume": "; сохранённые ответы остаются: {depot2} round --resume {id} вызывает только недостающие",
    "round.lock_pass_stopped": "проход замков остановлен: {error}",
    "round.done": (
        "раунд {id}: вызовов {calls}, ходов с инструментами {turns}, токенов {tokens}, {s} с, {spend}; окно "
        "{window}; отчёт {report}"
    ),
    "round.n_call": "вызовов: {n}",
    "round.n_calls": "вызовов: {n}",
    "round.window_na": "н/д",
    "round.dry_run": "ПРОБНЫЙ ПРОГОН: вызовов модели нет, ничего не записано.",
    "round.resume_died": "ПРОДОЛЖЕНИЕ раунда {id} ({kind}), его процесс умер на ходу",
    "round.resume_aborted": "ПРОДОЛЖЕНИЕ раунда {id} ({kind}), прерван {at}: {reason}",
    "round.resume_kept": "сохранено от прерванного прохода: {calls}",
    "round.nothing": "ничего",
    "round.none": "нет",
    "round.resume_r1_calls": "раунд 1: вызовы для {names}",
    "round.resume_r1_none": "раунд 1: вызовов нет",
    "round.resume_r1_closed": "раунд 1: вызовов нет (раунд 2 уже начался: раунд 1 остаётся как был)",
    "round.resume_r2_solo": "раунд 2: нет (соло-раунд: спорить не с кем)",
    "round.resume_r2_calls": "раунд 2: вызовы для {names}",
    "round.resume_r2_none": "раунд 2: вызовов нет",
    "round.resume_lock_skipped": "проход замков (раунд 3): пропущен, стек пуст",
    "round.resume_lock": "проход замков (раунд 3): как в любом раунде, потолок {cap} на вызов",
    "round.resume_spent": (
        "потрачено к этому времени: вызовов {calls}, {spend}; они идут в счёт потолков раунда: {budget}, вызовов {max}"
    ),
    "round.plan_solo": "СОЛО-раунд: отвечает только {name} (раунд 1 и проход замков; без спора и брейншторма)",
    "round.plan_kind": "вид {kind}; источники:",
    "round.plan_cut": "  обрезано: {cut}",
    "round.plan_points": "пункты: {n} ({ids})",
    "round.plan_layout": "раскладка {layout}; схема {n} симв.",
    "round.plan_prompt": (
        "  {name} баланс {balance}  system {system} симв. (~{system_tok} ток.)  user {user} симв. (~{user_tok} ток.)"
    ),
    "round.plan_cached": "  системный промпт одинаков для всех персонажей: вызовы после первого читают его из кэша",
    "round.plan_pass": (
        "каждый проход: {model}, effort {effort}, инструменты {tools} (только чтение, поверх — правила запрета)"
    ),
    "round.not_passed": "(не передаётся)",
    "round.plan_dirs": "каждый проход читает один и тот же список --add-dir (раунд 1 и раунд 2):",
    "round.plan_dir_missing": "  (read_dirs: {dir} нет, пропущен)",
    "round.plan_deny": "  правил запрета поверх: {n} (их перечисляет {depot2} config)",
    "round.plan_calls": (
        "запланированные вызовы, один за другим (потолки в %UW (MTok), 1%UW = {per_pct} MTok; --max-budget-usd "
        "CLI получает потолок x usage.usd_per_mtok {usd}):"
    ),
    "round.plan_r1": "  раунд 1: {calls}, ходов с инструментами до {turns} на каждый, потолок {cap}, {s} с",
    "round.plan_r2_solo": "  раунд 2: нет (соло-раунд: спорить не с кем)",
    "round.plan_r2": "  раунд 2: {calls}, ходов с инструментами до {turns} на каждый, потолок {cap}, {s} с",
    "round.plan_caps": "потолки раунда: {budget}, вызовов {max}{scaled}",
    "round.plan_scaled": " (в пересчёте на одного персонажа)",
    "round.plan_fuse": (
        "предохранитель: стоп на {pct}% окна расхода; вызов отклоняется, когда последнее показание окна + расход "
        "с тех пор + его потолок достигли бы {share}"
    ),
    "round.plan_stakes": "ставки: списываются в конце раунда и сразу возвращаются (auto_refund), до отчёта",
    "round.plan_standing": "постоянные вопросы: {list}",
    "round.plan_brainstorm_solo": "брейншторм команды: не в соло-раунде (нужен кворум команды)",
    "round.plan_brainstorm_team": (
        "брейншторм команды: кворум {quorum}, взнос {initiator} от зачинщика + {other} от каждого другого (не "
        "возвращается)"
    ),
    "round.plan_orders_line": (
        "заказы: по {price} ток., один на персонажа за раунд, железо {hardware}; их выполняет оркестратор"
    ),
    # --- reflection (reflect.py) ---
    "reflect.forfeit": "- {date} ставка {stake} НЕ возвращена{where}: {reason}",
    "reflect.fine": "- {date} штраф {amount}{where}: {reason}",
    "reflect.fine_part": "- {date} штраф {amount} (из {asked}: больше не было){where}: {reason}",
    "reflect.settle": "- {date} заказ {order}: {outcome}, {amount}{where}: {reason}",
    "reflect.outcome.moved": "сдвинул решение",
    "reflect.outcome.burn": "сгорел",
    "reflect.outcome.refund": "цена возвращена",
    "reflect.payout": "- {date} выплата {amount}{where}: {reason}",
    "reflect.refund": "- {date} возврат ставки {amount}{where}: {reason}",
    "reflect.decision": "- {date} решение{where}: {text}",
    "reflect.decision_all": "- {date} решение{where} (для всех): {text}",
    "reflect.facts_owner": "## Что сделал владелец с твоей прошлой рефлексии",
    "reflect.facts_rounds": "## Твои ответы в раундах с прошлой рефлексии (все твои слова целиком и возражения тебе)",
    "reflect.rounds_left_out": "(не вошли старейшие раунды: {n}; факты длиннее reflect.facts_max_chars)",
    "reflect.owner_left_out": (
        "(не вошли более старые действия владельца: {n}, с {first} по {last}; факты длиннее reflect.facts_max_chars)"
    ),
    "reflect.main_point": "- Твоя главная мысль: {text}",
    "reflect.rebuttal_from": {
        "m": "- Ты возразил {name} по {point}: {text}",
        "f": "- Ты возразила {name} по {point}: {text}",
    },
    "reflect.rebuttal_to": {
        "m": "- {name} возразил тебе по {point}: {text}",
        "f": "- {name} возразила тебе по {point}: {text}",
    },
    "reflect.rebuttal_self": {
        "m": "- Ты возразил себе по {point}: {text}",
        "f": "- Ты возразила себе по {point}: {text}",
    },
    "reflect.verdict": "- Твой вердикт: {verdict}",
    "reflect.proposal": "- Твой новый пункт {id} «{title}» (ставка {stake}): {question}",
    "reflect.bs_proposal": "- Твоё предложение брейншторма «{topic}»: {why}",
    "reflect.order": (
        "- Твой заказ (раунд {stage}): `{command}`; seeds: {seeds}; hardware: {hardware}; threshold: {threshold}; "
        "forecast: {forecast}; why: {why}"
    ),
    "reflect.r2_positions": "- Раунд 2, твои позиции:",
    "reflect.vote_line": "- Твой голос по брейншторму {proposal}: {vote}: {line}",
    "reflect.vote.yes": "за",
    "reflect.vote.no": "против",
    "reflect.lock": "- Твой замок на {object}: условие: {condition}; зачем: {why}",
    "reflect.facts_stakes": "## Твои открытые ставки",
    "reflect.task": (
        "## Задача: рефлексия\nПрочитай свой автопортрет и факты выше и напиши новый "
        "автопортрет целиком: он заменит старый (старый код сохранит в истории)."
    ),
    "reflect.plan_prompt": "  {name} system {system} симв. (~{system_tok} ток.)  user {user} симв. (~{user_tok} ток.)",
    "reflect.planned": (
        "запланировано: {n} x {model} effort {effort}, без инструментов, потолок {cap} на каждый, портрет ≤ {chars} "
        "симв."
    ),
    "reflect.skipped": "{name}: с прошлой рефлексии ничего не изменилось; пропущено",
    "reflect.portrait_line": "  {name} → портрет v{v}, {chars} симв.; {what}",
    # --- the round's report (report.py) ---
    "report.with_stake": "{text} (ставка токенов: {n})",
    "report.skipped": "пропущено",
    "report.call_failed": "{turns}, вызов упал",
    "report.no_stakes": "Ставок нет.",
    "report.stakes_all_back": (
        "Ставки: {n} ток.; все вернулись, когда раунд закончился: ставка — только приоритет пункта."
    ),
    "report.stakes_none_back": (
        "Ставки: {n} ток.; списаны до решения владельца: раунд прошёл раньше, чем ставки стали возвращаться сами."
    ),
    "report.stakes_some_back": "Ставки: {n} ток.; вернулись сами {back} ток., остальные закрыл владелец.",
    "report.title_solo": "# Команда: {kind}, сольный раунд ({name}), {rid}",
    "report.title_brainstorm": {
        "m": "# Команда: мозговой штурм команды (созвал {name}), {rid}",
        "f": "# Команда: мозговой штурм команды (созвала {name}), {rid}",
    },
    "report.title": "# Команда: {kind}, {rid}",
    "report.solo": {
        "m": (
            "Сольный раунд: отвечает только {name}; дебатов нет, мозговой штурм не созывается; ставки, журнал, "
            "выплаты, решения и рефлексия — как в полном раунде, только для него. Капы — на одного: {cap}, "
            "{calls} вызова."
        ),
        "f": (
            "Сольный раунд: отвечает только {name}; дебатов нет, мозговой штурм не созывается; ставки, журнал, "
            "выплаты, решения и рефлексия — как в полном раунде, только для неё. Капы — на одного: {cap}, "
            "{calls} вызова."
        ),
    },
    "report.src_input": "вход `{path}`",
    "report.src_brainstorm": "штурм {id}, одобрен в раунде {round}",
    "report.src_pr_in": "PR #{pr} «{title}» в {repo}",
    "report.src_pr": "PR #{pr} «{title}»",
    "report.src_since": "PR с {since}",
    "report.src_last10": "PR с последних 10",
    "report.src_decisions": "решения `{path}`",
    "report.sources": "Источники: {list}.",
    "report.cuts": "Обрезано кодом: {list}.",
    "report.calls": (
        "Вызовов {calls}, ходов {turns} (с инструментами {tool_turns}), {secs} с; токенов {total}: "
        "вход {input}, чтение кэша {cache_read}, запись кэша {cache_write}, выход {output}."
    ),
    "report.calls_approx": (
        "Вызовов {calls}, ходов {turns} (с инструментами {tool_turns}), {secs} с; токенов {total}: "
        "вход {input}, чтение кэша {cache_read}, запись кэша {cache_write}, выход {output} (≈: у "
        "убитых вызовов — по потоку)."
    ),
    "report.spend": (
        "Расход {spent}: токены вызовов по весам (вход x1, запись кэша x1.25, чтение кэша x0.1, выход x5; "
        "1%UW ≈ {per} MTok). Окно расхода: {window}. Модель {models}, усилие {effort}."
    ),
    "report.spend_by_cost": (
        "Расход {spent}: токены вызовов по весам (вход x1, запись кэша x1.25, чтение кэша x0.1, "
        "выход x5; 1%UW ≈ {per} MTok); у {by_cost} вызовов без токенов — по оценке CLI / "
        "usage.usd_per_mtok. Окно расхода: {window}. Модель {models}, усилие {effort}."
    ),
    "report.na": "н/д",
    "report.effort_default": "по умолчанию",
    "report.read_pr_head": "Проходы читали голову PR {commit}.",
    "report.read_main": "Проходы читали origin/main {commit}.",
    "report.team_head": "## Команда",
    "report.team_cols_review": "| Персонаж | Вердикт | Ходы | Главное |",
    "report.team_cols": "| Персонаж | Ходы | Главное |",
    "report.turns_legend": "«Ходы» — ходы с инструментами чтения в раунде 1: сколько использовано из разрешённых.",
    "report.points_head": "## Пункты по ставкам",
    "report.no_points": "(пунктов нет)",
    "report.point_head_stake": "**{n}. {id}. {title} (ставка токенов: {total})**",
    "report.point_head": "**{n}. {id}. {title} (без ставок)**",
    "report.question": "- Вопрос (развёрнуто): {text}",
    "report.rec": "- Рекомендую: {text}",
    "report.rec_by": "- Рекомендую: — (предложение: {name})",
    "report.rec_standing": "- Рекомендую: — (постоянный вопрос)",
    "report.rec_open": "- Рекомендую: — (открытый вопрос)",
    "report.rec_none": "- Рекомендую: — (во входе нет)",
    "report.debate": "## Дебаты",
    "report.notes": "## Заметки кода",
    "report.trimmed": "- {name}: ставки урезаны до баланса ({list}).",
    "report.stakes_head": "## Ставки",
    "report.besides": "Кроме ставок: {list}.",
    "report.besides_fee": "взнос за мозговой штурм {n} ток. (не возвращается)",
    "report.besides_orders": "заказы {n} ток. (возврат решает владелец, когда заказ выполнен)",
    "report.besides_locks": "замки {n} ток.",
    "report.besides_locks_kept": "замки {n} ток. (не возвращаются)",
    "report.stakes_cols": "| Персонаж | Было | Ставки | Поставлено | Вернулось | Штурм | Заказ | Замок | Осталось |",
    "report.legacy": "Старые платные проходы (их отменили), учтены в «Осталось»: {list}.",
    "report.total": "Всего: поставлено {staked} ток., вернулось {back} ток.; {over}; {ledger}.",
    "report.within": "все в пределах балансов",
    "report.overspent": "ПЕРЕРАСХОД: {names}",
    "report.ledger_mismatch": "НЕ СХОДИТСЯ с журналом: {names}",
    "report.ledger_ok": "сходится с журналом ({first} … {last})",
    "report.ledger_empty": "в журнале транзакций нет",
    "report.after_head": "## После раунда",
    "report.after_cols": "| Персонаж | После раунда | Возвращено | Выплачено | Штраф | Прочее | Сейчас |",
    "report.after_legend": (
        "«Выплачено» — выплаты владельца и расчёты по заказам этого раунда. «Прочее» — транзакции "
        "после раунда не про него: выплаты и штрафы других раундов или без раунда, взносы и заказы "
        "следующих раундов; их ставки возвращаются сразу и в сумме дают 0."
    ),
    "report.now_mismatch": "«Сейчас» НЕ СХОДИТСЯ с журналом: {names}.",
    "report.now_ok": "«Сейчас» сходится с журналом (баланс на {tx}).",
    "report.settle.moved": "сдвинул решение, цена назад и +1",
    "report.settle.burn": "совпал с прогнозом и рекомендацией, сгорел",
    "report.settle.refund": "цена назад",
    "report.bs_head": "## Команда созывает мозговой штурм",
    "report.quorum": "Кворум: {quorum}. Взнос не возвращается; штурм за раунд один.",
    "report.quorum_word.unanimous": "вся команда участвует в раунде 2 и все «да»",
    "report.quorum_word.majority": "больше половины «да»",
    "report.bs_proposal": "**{id}. {topic}** (предлагает {name})",
    "report.bs_proposal_noid": "**{topic}** (предлагает {name})",
    "report.no_topic": "без темы",
    "report.bs_approved": "**одобрено: {id}**",
    "report.bs_passed": "прошло, но не выбрано",
    "report.bs_failed": "не прошло",
    "report.bs_why": "- Зачем сейчас: {text}",
    "report.bs_question": "- Вопрос {n}: {text}",
    "report.vote_absent": {"m": "не участвовал в раунде 2", "f": "не участвовала в раунде 2"},
    "report.vote_none": {"m": "не голосовал", "f": "не голосовала"},
    "report.vote_yes": "да",
    "report.vote_no": "нет",
    "report.bs_fee": "- Взнос: {fees}.",
    "report.bs_fee_paid": "- Взнос: {fees} — списан ({first} … {last}).",
    "report.bs_reason": "- Почему нет: {text}",
    "report.bs_run": (
        "- Тема: {topic}. Запуск (оркестратор, сразу после этого раунда): "
        "`{depot2} round --kind brainstorm --brainstorm {id}`"
    ),
    "report.orders_head": "## Заказы",
    "report.order_placed": (
        "- {id} {name} (-{price} ток.): `{command}`; seeds {seeds}; {hardware}; порог: {threshold}; "
        "прогноз: {forecast}; зачем: {why}."
    ),
    "report.order_refused": "- отклонён, {name}: `{command}` — {reason}.",
    "report.orders_shown": "- результаты в пакете этого раунда: {ids}.",
    "report.locks_head": "## Замки",
    "report.locks_ran": "Проход замков (раунд 3) прошёл: {n} вызовов. Замок: {means}.",
    "report.locks_skipped": "Проход замков (раунд 3) пропущен: {why}.",
    "report.lock_placed": "- {id} {name} на {object} «{title}» (-{price} ток.): условие: {condition}; зачем: {why}.",
    "report.lock_refused": "- отклонён, {name} — {reason}.",
    "report.lock_refused_obj": "- отклонён, {name}: {object} — {reason}.",
    "report.lock_lifted": "- снят с прошлого раунда: {id} на {object} ({name}), {how}: {reason}.",
    "report.lift_met": "условие выполнено",
    "report.lift_owner": "снял владелец",
    "report.ow_refund": "возврат ставки +{n}",
    "report.ow_payout": "выплата +{n}",
    "report.ow_forfeit": "ставка {n} не возвращена",
    "report.ow_settle": "заказ {order}: {outcome}, {amount}",
    "report.ow_fine": "штраф -{n}",
    "report.ow_fine_part": "штраф -{n} из {asked} (больше не было)",
    "report.not_finished": "раунд {id} — {status}: отчёт есть только у законченного раунда",
    # --- проверка структурных ответов (schema.py) ---
    "schema.expected": "{path}: ожидался {types}, а дано {got}",
    "schema.not_in": "{path}: {value} нет среди {enum}",
    "schema.longer": "{path}: длиннее {n}",
    "schema.shorter": "{path}: короче {n}",
    "schema.below": "{path}: меньше {n}",
    "schema.above": "{path}: больше {n}",
    "schema.more_items": "{path}: больше {n} элементов",
    "schema.fewer_items": "{path}: меньше {n} элементов",
    "schema.missing": "{path}: нет {field}",
    "schema.unexpected": "{path}: лишнее {field}",
    # === веб-морда ===
    # --- the server (webui.py) ---
    "webui.queue.ballots": "Бюллетени",
    "webui.queue.tstack": "Стек команды",
    "webui.queue.orders": "Заказы замеров",
    "webui.queue.brainstorms": "Мозговые штурмы",
    "webui.who_all": "все",
    "webui.bad_track": "трек — это tr-NNNN, не {got}",
    "webui.bad_train": "поезд — это его имя (search-v1), не {got}",
    "webui.bad_ref": "вагон — это st-NNNN или tr-NNNN:N; не {got}",
    "webui.bad_limit": "limit — это число от 0, не {got}",
    "webui.bad_last": "last — это число от 1, не {got}",
    "webui.bad_queue": "очередь — одна из {names}, не {got}",
    "webui.only_get": "только показ: метод {method} не разрешён",
    "webui.restart": "код депо обновился: сервер перезапускается",
    "webui.no_page": "нет такой страницы: {path}",
    "webui.localhost_only": "только localhost: {host}",
    "webui.no_host": "нет Host",
    "webui.code": "код {commit} от {date}",
    "webui.code_dirty": "код {commit} от {date}, с правками",
    "webui.code_outside_git": "код вне git ({stamp})",
    "webui.no_api": "нет такого API: /api/{name}",
    "webui.migrate_pending": (
        "данные депо ждут миграции (схема {old} → {new}): её делает первая пишущая команда "
        "депо или `{depot2} migrate`; показ данных не пишет"
    ),
    "webui.read_failed": (
        "состояние депо сейчас не дочитать ({kind}: {error}); страница повторит при следующем обновлении"
    ),
    "webui.no_brief": "у {ref} нет брифа",
    "webui.no_text": "нет текста {text}",
    "webui.no_text_version": "у текста {text} нет версии {version}",
    "webui.brief_not_served": "бриф не отдаётся: {path} ({why})",
    "webui.file_not_served": "файл не отдаётся: {path} ({why})",
    "in.webui.yes": r"да",
    "webui.loopback_only": "{name} web слушает только loopback ({hosts}), а не {got}",
    # --- the page (web/index.html): T(key) there names these keys without the `web.` prefix ---
    "web.command": "{depot2}",  # how the command is typed (the config's command), filled in for the page
    "web.top.ro": "только показ · 127.0.0.1",
    "web.top.tabs": "вид",
    "web.top.all_fin": "прибывшие и списанные",
    "web.top.all_closed": "закрытые",
    "web.top.all_tracks": "прибывшие, списанные, закрытые треки",
    "web.top.refresh": "Обновить",
    "web.top.stamp": "обновлено {time} · авто раз в {s} с",
    "web.tab.tracks": "Треки",
    "web.tab.trains": "Поезда",
    "web.tab.board": "Доска",
    "web.tab.merge": "Мердж-очередь",
    "web.tab.agents": "Пути",
    "web.tab.principles": "Решения и принципы",
    "web.tab.queues": "Очереди",
    "web.tab.rules": "Правила",
    "web.aria.tracks": "треки",
    "web.aria.trains": "поезда",
    "web.aria.board": "доска",
    "web.aria.merge": "мердж-очередь",
    "web.aria.agents": "пути",
    "web.aria.principles": "решения и принципы",
    "web.aria.column": "колонка",
    "web.aria.pc": "принципы",
    "web.aria.dec": "решения",
    "web.aria.queues": "очереди",
    "web.aria.rules": "правила для сборщиков",
    "web.aria.panel": "вагон",
    "web.dp.principles": "Принципы",
    "web.dp.decisions": "Решения",
    "web.err.refresh": "Не обновилось в {time}: {error}. Показываю прежнее; повторю при следующем обновлении.",
    "web.err.decisions": "Поиск по решениям не удался: {error}",
    "web.code.title_short": "код, который отдаёт эту страницу",
    "web.code.commit": "код {commit} от {date}",
    "web.code.commit_dirty": "код {commit} от {date} +правки",
    "web.code.outside_git": "код вне git · {stamp}",
    "web.code.broken": "{code} · новый код не собрался: {error}",
    "web.code.title": "код, который отдаёт эту страницу; сервер запущен {started}",
    "web.code.title_broken": (
        "код, который отдаёт эту страницу; сервер запущен {started}; на диске новый код с ошибкой — работает прежний"
    ),
    "web.copy.name": "копировать {name}",
    "web.copy.done": "скопировано",
    "web.copy.failed": "не скопировалось: браузер не дал буфер обмена",
    "web.find.placeholder": "поиск: id, слова, трек, поезд",
    "web.find.aria": "поиск по вкладке",
    "web.find.title": "«/» — в поиск, Esc — очистить",
    "web.find.found": "по «{q}» найдено <b>{n}</b>",
    "web.find.nothing": "по «{q}» ничего не нашлось",
    "web.find.count_title": "найдено",
    "web.find.in_notes": "в заметках",
    "web.find.in_track_notes": "в заметках трека",
    "web.find.in_train_notes": "в заметках поезда",
    "web.find.in_branch": "ветка",
    "web.find.in_actions": "в действиях",
    "web.find.in_questions": "в вопросах",
    "web.find.in_text": "в тексте",
    "web.find.in_owner_words": "в словах владельца",
    "web.sort.aria": "сортировка",
    "web.sort.title": "сортировка внутри колонки или группы",
    "web.sort.own": "обычный порядок",
    "web.sort.match": "по совпадению",
    "web.sort.prio": "по приоритету",
    "web.sort.new": "сначала новые",
    "web.sort.old": "сначала старые",
    "web.sort.stage": "по этапу",
    "web.sort.group": "по треку и поезду",
    "web.where.slot": "путь",
    "web.where.post": "пост-стек",
    "web.where.queue": "очередь стека",
    "web.where.parked": "запаркован",
    "web.where.track": "на треке",
    "web.where.merge": "мердж-очередь",
    "web.kind.car": "вагон",
    "web.kind.stack": "объект стека",
    "web.kind.left": "вышел из стека",
    "web.kind.merge": "PR в мердж-очереди",
    "web.state.design": "дизайн",
    "web.state.impl": "имплементация",
    "web.state.merge": "мердж-очередь",
    "web.state.arrived": "прибыл",
    "web.state.scrapped": "списан",
    "web.common.loading": "загрузка…",
    "web.common.track": "трек",
    "web.common.train": "поезд",
    "web.common.car": "вагон",
    "web.common.who": "кто",
    "web.common.open_car": "открыть вагон",
    "web.common.quoted": "«{t}»",
    "web.common.n_of": "{n} из {total}",
    "web.common.not_found": "не найдено",
    "web.common.empty": "пусто",
    "web.common.fold": "свернуть",
    "web.common.more": "ещё {n}",
    "web.common.yes": "да",
    "web.common.no": "нет",
    "web.common.round": "раунд {round}",
    "web.common.round_point": "раунд {round} п. {point}",
    "web.time.min": "{n} мин",
    "web.time.h": "{n} ч",
    "web.time.d": "{n} дн",
    "web.time.ago": "{age} назад",
    "web.prio.title": "приоритет {p} из 10 (10 — важнее всего)",
    "web.route.or": "или",
    "web.route.aria": "маршрут: сейчас {stage}",
    "web.gate.unmet": "{gate} (вход в «{stage}»): {unmet}",
    "web.gate.passed": "{gate} пройдены",
    "web.gate.passed_notes": "{gate} пройдены ({notes})",
    "web.merge.place": "мердж-очередь: {pos}-й из {total} ({id}, {status})",
    "web.merge.idle": "очередь {n}, исполнитель не едет",
    "web.merge.idle_stopped": (
        "остановлена на #{pr} (<code>{depot2} merge resume {pr}</code> или <code>merge drop</code>)"
    ),
    "web.merge.wt_removed": "копия удалена ({mb} MB)",
    "web.merge.wt_kept": "копия не тронута",
    # вкладка мердж-очереди: открытые записи по порядку, исполнитель, последние мерджи и строки их отчёта
    "web.mq.queue_h": "Очередь",
    "web.mq.done_h": "Последние мерджи",
    "web.mq.count": "в мердж-очереди: <b>{n}</b>{states}",
    "web.mq.runner_rides": 'исполнитель: <b class="g">едет</b>',
    "web.mq.runner_idle": 'исполнитель: <b class="w">не едет</b>, в очереди {n}',
    "web.mq.runner_empty": "исполнитель: не едет, очередь пуста",
    "web.mq.last": "последний мердж: {pr} {sha} ({at})",
    "web.mq.place_title": "место в очереди",
    "web.mq.added": "добавлен {at}",
    "web.mq.branch": "ветка {branch}",
    "web.mq.object": "объект {ref}",
    "web.mq.car": "вагон {ref}",
    "web.mq.word": "слово владельца: «{word}»",
    "web.mq.waiting": "ждёт своей очереди",
    "web.mq.waiting_from": "ждёт, с шага «{step}»",
    "web.mq.trial": "проба: {status}",
    "web.mq.riding": "едет: {step} (шаг {k} из {n}; с {since}, {age})",
    "web.mq.head": "голова {sha}",
    "web.mq.merged_sha": "смерджен {sha}",
    "web.mq.github": "ждёт GitHub на шаге «{step}»: {reason} (с {since}, {age}; перезапусков {reruns})",
    "web.mq.stopped": "остановлен на шаге «{step}», {at} ({ago}): {reason}",
    "web.mq.todo": (
        "что сделать: после исправления <code>{depot2} merge resume {pr}</code>; или "
        "<code>{depot2} merge drop {pr} --reason …</code> (merge.mode bors, исправление запушено в ветку: drop, потом "
        "<code>{depot2} merge add {pr} --word … --at 1</code>)"
    ),
    "web.mq.empty": "мердж-очередь пуста",
    "web.mq.none_merged": "очередь ещё не смерджила ни одного PR",
    "web.mq.merged_at": "смерджен {sha} · {at}",
    "web.mq.now": "сейчас: {state}",
    "web.mq.deploy": "выкатка: CI/CD {conclusion}, деплой {job}, сайт {site}",
    "web.mq.smoke": "smoke: {verdict}{summary}",
    "web.mq.handoff": "выкатка — со следующим мерджем: {reason}",
    "web.mq.after_h": "после мерджа (строки проекта):",
    "web.mq.after_error": "после мерджа: не посчитано ({error})",
    "web.mq.in_log": "в его журнале",
    "web.wait.owner_word": "слово владельца: {why}",
    "web.wait.slot_takes": "свободный путь возьмёт его (trains next)",
    "web.wait.no_free_slot": "ждёт свободного пути (свободно 0 из {slots})",
    "web.wait.train_in_design": "поезд {train} в дизайне: путь его не берёт",
    "web.wait.no_train": "вне поездов: на путь — только вручную",
    "web.wait.forced": "⚑ последний переход — с --force",
    "web.wait.principles": "принципы: {cell}",
    "web.wait.scan": "скан: {cell}",
    "web.car.branch": "ветка {branch}",
    "web.car.after": "после {refs}",
    "web.car.no_train": "вне поездов",
    "web.car.aria": "вагон {ref}",
    "web.car.open": "открыть",
    "web.car.next": "дальше: {stage}",
    "web.car.none": "вагонов нет",
    "web.car.fin_hide": "свернуть прибывшие и списанные",
    "web.car.fin_show": "прибыли {arrived} · списаны {scrapped} · показать",
    "web.track.dropped": "(+{n} снят)",
    "web.track.done": "пройден",
    "web.track.open": "открыт",
    "web.track.closed": "закрыт",
    "web.track.cars_k": "Вагонов (готово / всего):",
    "web.track.effort_k": "effort (оценка / факт):",
    "web.track.moved_out": "перенесены отсюда: {list}",
    "web.tracks.summary": "<b>{open}</b> открытых треков, <b>{done}</b> пройдено",
    "web.tracks.hint": "трек — тема и её вагоны; кто за кем едет — во вкладке «Поезда»",
    "web.tracks.done_group": "Пройденные треки ({n})",
    "web.tracks.closed_group": "Закрытые треки ({n})",
    "web.tracks.closed_n": "закрытых: <b>{n}</b>",
    "web.train.slots_all": "все свободные",
    "web.train.start_k": "Старт:",
    "web.train.slots_k": "Пути:",
    "web.train.effort_k": "Effort (оценка / факт):",
    "web.train.counts": "вагоны: живых {live} · прибыли {arrived} · списаны {scrapped}",
    "web.train.counts_short": "живых {live} · прибыли {arrived}",
    "web.train.waits": "ждут:",
    "web.cost.title": "оценка / факт — {note}",
    "web.cost.total": "{what} (оценка / факт): <b>{total}</b>",
    "web.cost.live": "цена живых",
    "web.cost.done": "цена",
    "web.cost.done_all": "цена всех {n}",
    "web.trains.count": "<b>{n}</b> поездов: {states}",
    "web.trains.count_done": "прибыло и снято {n}",
    "web.trains.merge": "мердж-очередь: <b>{n}</b>",
    "web.trains.merge_running": "(едет)",
    "web.trains.ready": "в имплементацию можно: {trains}",
    "web.trains.none": "живых поездов нет: {depot2} trains add --name … --title …",
    "web.trains.done_group": "Прибывшие и снятые поезда ({n})",
    "web.trains.at_work": "Составы в работе",
    "web.trains.at_work_note": "вагоны сцеплены за своим локомотивом; цвет — этап",
    "web.trains.idle": "Без вагонов в работе",
    "web.trains.legend": (
        "Поезд в работе — состав на рельсе. Тёмная карточка — локомотив: модель и усилие, «тянет k/N», кольцо — "
        "контекст прогона от потолка (agents.ctx_max), расход, время на пути; за ним сцеплены его вагоны: ✓ сдан · "
        "▶ в руках прогона · ○ ждёт. Вагон в работе без локомотива стоит на рельсе сам. Ждущие — жетоны под "
        "рельсом, залитый — на пути. Нажатие открывает вагон или агента."
    ),
    "web.board.over_limit": "⚠ сверх лимита",
    "web.board.full": "(полно)",
    "web.board.docs_needed": "нужна документация",
    "web.board.on_stage": "на этапе {age}",
    "web.board.forced_title": "последний переход — с --force",
    "web.board.scheme": "Схема: поезда × этапы",  # noqa: RUF001
    "web.board.train_h": "поезд",
    "web.board.bogie_show": "тележки {n} свёрнуты · показать",
    "web.board.bogie_hide": "свернуть тележки",
    "web.board.legend": (
        "тёмный — локомотив, рядом его вагоны (✓ сдан · ▶ в руках прогона · ○ ждёт, пунктир — прицеплен); "
        "залитый — на пути; цвет — этап; нажатие открывает вагон"
    ),
    "web.slot.n": "путь {n}",
    "web.slot.in_slot": "на пути {age}",
    "web.slot.no_agent": "агента нет",
    "web.slot.no_agent_car": "агента нет: {depot2} agents start {ref} --role build",
    "web.slot.and_more": "и ещё {n}",
    "web.slot.over": "⚠ сверх лимита: занято {used} из {max}",
    "web.slot.all_taken": "все заняты: свободно 0 из {max}",
    "web.slot.title_h": "Пути",
    "web.slot.next_none": "дальше никого: trains next пуст",
    "web.agent.runs": "идёт {t}",
    "web.agent.ran": "шёл {t}",
    "web.agent.unsettled": "не сведён",
    "web.agent.no_actions": "действий ещё нет",
    "web.agent.last": "последнее: {action}",
    "web.agent.run_id": "id запуска",
    "web.agent.started": "начал {at}",
    "web.agent.stack": "стек {slot} {object}",
    "web.agent.forced": "⚑ ворота с --force",
    "web.agent.none": "{id}: нет такого агента ({depot2} agents --all)",
    "web.agent.h": "Агент",
    "web.agent.finished": "Закончил",
    "web.agent.stopped": "Остановлен",
    "web.agent.role": "Роль",
    "web.agent.by": "Кто",
    "web.agent.started_k": "Начал",
    "web.agent.how_long": "Сколько",
    "web.agent.week_k": "Окно лимита при старте",
    "web.agent.week": "{pct} % (стоп {stop} %)",
    "web.agent.gates_k": "Ворота",
    "web.agent.gates_forced": "пройдены с --force: {why}",
    "web.agent.stack_k": "Стек",
    "web.agent.not_attached": "не привязан",
    "web.agent.turns_k": "Ходов",
    "web.agent.actions_n": "действий {n}",
    "web.agent.spent_k": "Потрачено",
    "web.agent.actions_h": "Последние действия",
    "web.agent.actions_of": "({n} из {total})",
    "web.agent.no_transcript": "транскрипта нет: агент не привязан",
    "web.agent.cars_k": "Вагоны",
    "web.agent.queue": "вагоны (локомотив {lead}): {items}",
    "web.agent.ctx_cap": "контекст {now} (пик {max}) из {cap}",
    "web.agent.ctx": "контекст {now} (пик {max})",
    "web.agent.unbooked": "(ещё не записано {left})",
    "web.agent.none_booked": "(на вагоны ещё не записано)",
    "web.agent.spent_part": "{spent}: на вагоны записано {booked}, ещё не записано {left} (ходов: {n})",
    "web.agent.spent_booked": "{spent}, всё записано на вагоны",
    "web.agent.spent_none": "{spent}, на вагоны ещё не записано: запишется, когда сдаст",
    "web.agent.ctx_k": "Контекст",
    "web.agent.ctx_full": "сейчас {now}, пик {max}, потолок {cap} (agents.ctx_max)",
    "web.agent.ctx_full_nocap": "сейчас {now}, пик {max}",
    "web.agent.files_k": "Файлы прогона",
    "web.agent.files": "(в artifacts.dir; список — на вкладке {go})",
    "web.agent.rules_k": "Правила",
    "web.agent.rules": "(rules.files или свой список роли, rules.roles; тексты — на вкладке {go})",
    "web.agent.in_run_of": "в прогоне локомотива {lead}",
    "web.agent.paused": "пауза ({why})",
    "web.agent.paused_k": "Пауза",
    "web.agent.hand_from": "принят у {id}",
    "web.agent.hand_from_k": "Принят у",
    "web.agent.hand_to": "передан {id}",
    "web.agent.hand_to_k": "Передан",
    "web.agents.live": "живых агентов: <b>{n}</b>",
    "web.agents.live_split": "(на путях {slots}, на запасных путях {out})",
    "web.agents.ended": "закончили и остановлены: <b>{n}</b>",
    "web.agents.stop_at": "новый агент — пока окно лимита ниже {pct} % (usage.stop_at)",
    "web.agents.out": "Запасные пути — живые вне путей",
    "web.agents.recent": "Недавние",
    "web.agents.none_ended": "закончивших агентов ещё нет: {depot2} agents --all",
    "web.agents.legend": (
        "Состояние: работает — новые строки в транскрипте; молчит — ни строки дольше {silent} мин "
        "(agents.silent_min); ждёт фон — ход кончен, а своя фоновая работа ещё идёт: жив, продолжит, когда "
        "она отчитается; закончил — транскрипт закрыт, траты записаны на вагон (не сведён — "
        "ещё не записаны: {depot2} agents settle); остановлен — "
        "{depot2} agents stop; не привязан — нет {depot2} agents attach. Траты — по транскрипту, в %UW "
        "и MTok."
    ),
    "web.dec.count_found": "найдено {n} из {total}",
    "web.dec.none": "решений ещё нет",
    "web.dec.note": (
        "Новые сверху. Пишет их <code>{depot2} decide</code>; здесь только показ (<code>{depot2} decisions</code>)."
    ),
    "web.q.stopped_at": "остановились на {point}",
    "web.q.points_left": "осталось пунктов {n}: {points}",
    "web.q.no_points_left": "пунктов не осталось",
    "web.q.in_slot": "на пути",
    "web.q.waits": "ждёт",
    "web.q.who": "кто: {who}",
    "web.q.why": "зачем: {v}",
    "web.q.forecast": "прогноз: {v}",
    "web.q.threshold": "порог: {v}",
    "web.q.called_by": "созвал: {who}",
    "web.q.ran_in": "прошёл в {v}",
    "web.q.added": "добавлено {at}",
    "web.q.source": "откуда: {ref}",
    "web.q.notes_n": "заметок {n}",
    "web.q.links_n": "ссылок {n}",
    "web.q.notes_k": "заметки:",
    "web.q.links_k": "ссылки:",
    "web.q.tstack_lim": "пути {slots}/{max} · ждёт {queue}/{queue_max}",
    "web.q.closed_n": "закрытые {n}",
    "web.q.total": "· всего {n}",
    "web.q.overview_h": "Табло очередей",
    "web.q.col_queue": "Очередь",
    "web.q.col_open": "Открыто",
    "web.q.col_head": "Сверху",
    "web.art.h": "Файлы вагонов",
    "web.art.off": "выключено: в конфиге не задан artifacts.dir",
    "web.art.missing": "папки {dir} ещё нет (её создаст первый agents start)",
    "web.art.empty": "папок ещё нет",
    "web.art.no_car": "без вагона",
    "web.art.line": "папка {dir} · папок {n} · файлов {files} · {size}",
    "web.art.only_list": (
        "только список: веб-вид файлы не отдаёт; папку вагона создаёт agents start, депо там ничего не удаляет"
    ),
    "web.art.hint": "клик по строке — список её файлов",
    "web.art.cut": "≥ — не меньше (список остановлен раньше)",
    "web.art.files_more": "ещё файлов: {n}, не показаны (показаны {shown} самых новых)",
    "web.rules.line": "файлов {n} · показано {shown} · только чтение: правила — файлы проекта (rules.files)",
    "web.rules.none": "правил нет: rules.files в конфиге не называет ни одного файла",
    "web.rules.own": "свой список (rules.roles): {roles}; остальным ролям — rules.files",
    "web.rules.not_shown": "не показан: {why}",
    "web.rules.cut": "показаны только первые 2 МБ",
    "web.rules.in_text": "в тексте",
    "web.q.hint": (
        "поезда, треки, стек агентов и мердж-очередь — на своих вкладках; правят очереди команды "
        "<code>depot2</code>, здесь только показ"
    ),
    "web.q.hint_closed": (
        "поезда, треки, стек агентов и мердж-очередь — на своих вкладках; правят очереди команды "
        "<code>depot2</code>, здесь только показ (закрытые — галочкой «закрытые»)"
    ),
    "web.pc.active": "действуют <b>{n}</b>",
    "web.pc.replaced": "заменено {n}",
    "web.pc.dropped": "снято {n}",
    "web.pc.third": "третья проверка: {checks} (<code>{depot2} principles checks</code>)",
    "web.pc.none": "нет",
    "web.pc.file": "файл собран из депо: <code>{file}</code>, правка — <code>{depot2} principles</code>",
    "web.pc.no_file": "в депо ещё нет принципов: <code>{depot2} principles import FILE</code>",
    "web.pc.third_title": "третья проверка: {depot2} principles checks",
    "web.pc.gates": "ворота",
    "web.pc.score": "балл",
    "web.pc.words": "слов владельца: {n}",
    "web.qa.h": "Брак и рекламации",
    "web.qa.repair_title": "вагон-ремонт",
    "web.qa.repair": "ремонт",
    "web.qa.repair_ref": "ремонт {ref}",
    "web.qa.bug": "баг {bug}",
    "web.qa.returns_title": "возвратов в сборку после сдачи (брак)",
    "web.qa.returns": "брак {n}",
    "web.qa.claims_title": "дефектов на проде после «прибыл» (рекламации)",
    "web.qa.claims": "рекламаций {n}",
    "web.qa.claim_line": "№{n} {date}: {why}",
    "web.qa.claim_ref": "{of} №{n}: {why}",
    "web.qa.moved_to": "перенесена на {to}",
    "web.qa.repair_k": "Ремонт",
    "web.qa.fixes_ref": "чинит {ref}",
    "web.qa.culprit_none": "виновник не найден",
    "web.qa.bug_k": "Баг (BUGS.md)",
    "web.qa.returns_k": "Брак: возвратов в сборку",
    "web.qa.before_stages": "({object}, до этапов)",
    "web.qa.claims_k": "Рекламации (дефект на проде)",
    "web.qa.fixes_claims": "Чинит рекламации",
    "web.hist.none": "истории нет: этап по месту вагона",
    "web.hist.when": "когда",
    "web.hist.stage": "этап",
    "web.hist.by": "кем",
    "web.hist.why": "почему",
    "web.hist.off_route": "не по маршруту",
    "web.hist.return": "брак: возврат в сборку",
    "web.marks.legend": (
        "приоритет 1 — ворота (у каждого строка, ни один не «нарушен»); приоритет 2 — балл: ок +1, "
        "не касается 0, нарушен -1"
    ),
    "web.marks.counts": "ок {ok} · не касается {na} · нарушен {bad} · не проверен {none}",
    "web.marks.h_principle": "принцип",
    "web.marks.h_priority": "приоритет",
    "web.marks.h_mark": "отметка",
    "web.marks.h_line": "строка",
    "web.marks.h_by": "откуда",
    "web.marks.m222": "222 — противоречия и известные ошибки",
    "web.marks.m222_searched": "искал",
    "web.marks.m222_none": "находок нет",
    "web.marks.p1": "1 — ворота",
    "web.marks.p2": "2 — балл",
    "web.marks.h_author": "автор",
    "web.marks.h_checker": "проверяющий",
    "web.marks.h_counted": "засчитано",
    "web.panel.close": "закрыть",
    "web.panel.back_car": "← к вагону",
    "web.panel.back_agent": "← к агенту",
    "web.panel.old_ref": "{old} — старый номер: вагон перенесён, теперь {car}",
    "web.panel.moves": "Может поехать: {moves}",
    "web.panel.no_moves": "дальше некуда",
    "web.panel.handed": "Сдано агентом: {v}",
    "web.panel.ask_answered": "вопрос {n}: {q} — ответ: {answer}",
    "web.panel.ask_open": "вопрос {n}: {q} (открыт)",
    "web.panel.project": "проект обязателен ({why}): {state}",
    "web.panel.project_passed": "этап пройден",
    "web.panel.project_skipped": "этапа «проект» не было",
    "web.panel.docs": "документация нужна ({need}): {word}",
    "web.panel.waits_h": "Что ждёт",
    "web.panel.waits_none": "ничего не ждёт",
    "web.panel.car": "Вагон",
    "web.panel.object": "объект {ref}",
    "web.panel.track": "Трек",
    "web.panel.from": "Пришёл из",
    "web.panel.moved": "Перенесён",
    "web.panel.train": "Поезд",
    "web.panel.none": "нет",
    "web.panel.prio": "Приоритет",
    "web.panel.prio_hint": "из 10 (10 — важнее всего): <code>{depot2} priority {ref} N</code>",
    "web.panel.size": "Размер",
    "web.panel.effort": "Effort (оценка / факт)",
    "web.panel.status": "Статус",
    "web.panel.where": "Где",
    "web.panel.docs_k": "Документация",
    "web.panel.docs_off": "не нужна (флаг вагона)",
    "web.panel.branch": "Ветка",
    "web.panel.after": "После",
    "web.panel.dod": "Сдано (DoD)",
    "web.panel.agents": "Агенты",
    "web.panel.added": "Добавлен",
    "web.panel.started": "Начат",
    "web.panel.finished": "Закончен",
    "web.panel.marks_h": "Оценка по принципам",
    "web.panel.rec_object": "объект",
    "web.panel.notes_h": "Заметки",
    "web.panel.hist_h": "История этапов",
    "web.panel.obj_hist_h": "История объекта {object}",
    "web.panel.other_h": "Прочие поля",
    "web.panel.brief": "Бриф",
    "web.panel.no_brief": "брифа нет",
    "web.panel.cut": "(обрезан: больше 2 МБ)",
    "web.panel.raw": "Все данные ({cmd})",
    "web.panel.gone": "{ref}: уже не на доске.",
    "web.panel.place": "Место",
    "web.panel.merge_entry_h": "Запись мердж-очереди",
    "web.panel.ctx": "Контекст",
    "web.panel.ctx_now": "сейчас {n} ({by})",
    "web.panel.ctx_last": "последний записанный {n} ({by})",
    "web.panel.ctx_max": "пик {n} ({by})",
    "web.loco.name": "локомотив",
    "web.loco.aria": "локомотив {ref}",
    "web.loco.model_title": (
        "модель и усилие, которыми его лучше исполнять (locomotive.model, "
        "locomotive.effort; другие — tracks car set --model --effort --why)"
    ),
    "web.loco.no_model": "модель не названа",
    "web.loco.why": "причина: {why}",
    "web.loco.pulls": "тянет {k}/{n}",
    "web.loco.pulls_title": "сколько вагонов тянет из ёмкости своей модели (locomotive.capacity)",
    "web.loco.no_run": "прогона ещё нет",
    "web.loco.ctx": "контекст {now} из {cap}",
    "web.loco.ctx_nocap": "контекст {now}",
    "web.loco.spend": "расход {spent} ({id})",
    "web.loco.none": "никого не тянет",
    "web.loco.rides": "едет за {lead}",
    "web.loco.rides_run": "едет за {lead} у {id}",
    "web.loco.mark.done": "сдан",
    "web.loco.mark.hands": "в руках прогона",
    "web.loco.mark.waits": "ждёт",
    "web.loco.forced": "сцеплен мимо ворот: {why}",
    "web.loco.legend": "✓ сдан · ▶ в руках прогона · ○ ждёт; расход у вагона — записанный на него прогоном",
    "web.loco.model_k": "Модель",
    "web.ctx.title": "контекст {now} из потолка {cap} (agents.ctx_max); с 70 % полоска предупреждает, с 90 % — тревога",
    "web.ring.title": "контекст {now} из потолка {cap} (agents.ctx_max); с 70 % кольцо предупреждает, с 90 % — тревога",
    "web.engine.ctx": "<b>{now}</b> / {cap}",
    "web.engine.ctx_nocap": "<b>{now}</b>",
    # the frame: the line of stations, the alerts under it, (i), the empty line, the chips
    "web.line.aria": "маршрут этапов: вагонов на каждом",
    "web.line.title": "{stage}: {n} — на доске",
    "web.line.folded": "свёрнуто",
    "web.limit.paths": "пути",
    "web.alert.aria": "что требует внимания",
    "web.alert.ctx_over": "выше потолка контекста: {ids}",
    "web.alert.ctx_near": "у потолка контекста: {ids}",
    "web.alert.state": "{state}: {ids}",
    "web.alert.unsettled": "не сведены: {ids}",
    "web.alert.takes": "свободный путь возьмёт {refs}",
    "web.alert.no_free": "свободных путей нет: занято {used} из {max}",
    "web.alert.over": "путей занято сверх лимита: {used} из {max}",
    "web.alert.merge_last": "мердж-очередь пуста · последний {pr} в {at}",
    "web.help.aria": "что это и какие команды",
    "web.help.commands": "Команды: {cmds}",
    "web.empty.line": "Пусто: {list}",
    "web.empty.not_found": "Не найдено: {list}",
    "web.top.all_short": "все",
    "web.chip.open": "открыть {name}",
    # --- локомотив (locomotive.py): вагон, который везёт другие в одной ветке, на одном пути, в одном PR ---
    "gates.gate.fit": "совместимость",
    "gates.gate.capacity": "ёмкость",
    "loco.lead_rides": "{lead} сам едет за {other}: прицепленный вагон никого не тянет",
    "loco.lead_done": "{lead} — {status}: прибывший или списанный локомотив ничего не тянет",
    "loco.self": "{lead} — это сам локомотив",
    "loco.already": "{ref} уже едет за {lead}",
    "loco.other_lead": (
        "{ref} едет за {other}: вагон едет за одним локомотивом (сначала {depot2} tracks car uncarry "
        "{other} {ref} --why «…»)"
    ),
    "loco.is_lead": "{ref} сам локомотив (тянет {n}): локомотив не прицепляют",
    "loco.car_done": "{ref} — {status}: тянуть нечего",
    "loco.own_object": ("у {ref} свой объект стека {st}: он едет сам (сначала {depot2} stack done {st} --car back)"),
    "loco.own_run": "{ref} — {status} сам по себе: он едет сам",
    "loco.own_pr": (
        "у {ref} свой PR #{pr}: у локомотива один PR ({lead}); сцепленный, он берёт PR {lead}, а #{pr} "
        "остаётся в его истории"
    ),
    "loco.branch_taken": "{ref} едет в ветке {lead} — {branch} (его своя, {was}, осталась в его истории)",
    "loco.pr_left": "{ref}: его свой PR #{pr} остался в его истории; его PR — PR {lead}",
    "loco.branch_named": "у {lead} не было ветки: {branch}, по правилу имени — в ней едут его вагоны",
    "loco.branch_follows": (
        "{ref} едет в новой ветке {lead} — {branch} (прежняя, {was}, осталась в его сцепке и истории)"
    ),
    "loco.branch_queued": (
        "{ref} (в очереди {id}) едет в новой ветке {lead} — {branch} (прежняя, {was}, осталась в его истории)"
    ),
    "loco.branch_rides": "{ref} едет в ветке {lead} — {branch}",
    "loco.branch_own": (
        "{ref} едет с {lead}: его ветка — ветка {lead}, {lead_branch}: у локомотива и его вагонов одна ветка"
    ),
    "loco.branch_force_hint": "Другая ветка ему одному — только с причиной: {cmd} --force --why «…»",
    "loco.branch_forced": (
        "{ref}: своя ветка {branch}, не {lead} — с --force ({why}); agents next даст его прогону тоже только с --force"
    ),
    "loco.other_area": (
        "другая область: у {ref} «{area}», {lead} тянет «{lead_area}» ({depot2} tracks car set REF --area …)"
    ),
    "loco.size": "размер {size}: {ref} — локомотив тянет {sizes} (locomotive.sizes)",
    "loco.no_size": "не задан",
    "loco.solo": "{ref} едет сам ({solo}: locomotive.solo)",
    "loco.no_brief": "у {lead} нет брифа: DoR прицепленного вагона — свой раздел в нём",
    "loco.no_section": "у {ref} нет своего раздела в брифе {lead} (заголовок с {ref})",
    "loco.questions": "{ref}: открытые вопросы ({n}): {list}",
    "loco.after": "{ref} ждёт {waits}",
    "loco.capacity": "{lead} уже тянет {has} из {cap} ({model}: locomotive.capacity)",
    "loco.bad_at": "--at — место в сцепке, 1-{n}",
    "loco.twice": "{ref} назван дважды",
    "loco.wont_pull": "{lead} не потянет {ref}: {text}",
    "loco.pulls": "{lead} потянет {ref} — {n} из {cap}",
    "loco.pulls_forced": "{lead} потянет {ref} — {n} из {cap}, мимо ворот: {text}",
    "loco.force_hint": "Сцепить всё равно — только с причиной: {cmd} --force --why «…»",
    "loco.uncarry_why": "tracks car uncarry — только с причиной: --why «…»",
    "loco.not_pulled": "{ref} не едет за {lead}",
    "loco.arrived_with": "{ref} — {status} вместе с {lead}: остаётся в сцепке",
    "loco.uncarried": "{ref} отцеплен от {lead}: назад на свой трек, {status}, «{stage}»; {lead} тянет {n} из {cap}",
    "loco.left_queue": "{ref} снят и из очереди {id}",
    "loco.started_stays": (
        "{ref} был в руках {id}: его ходы остаются на нём; его коммиты в ветке запуска откатывает сам запуск"
    ),
    "loco.not_queued": "{ref} не поставлен в очередь {id}: {why}",
    "loco.queued": "{ref} поставлен и в очередь {id}, {n} из {total}",
    "loco.show_rides": "Едет за {lead} «{title}»: путь, ветка и PR — локомотива; статус и этап — за ним.",
    "loco.show_model": "Модель: {model}, усилие {effort}{why}.",
    "loco.why_part": " (причина: {why})",
    "loco.ctx_part": "; контекст {now} из {max} ({id})",
    "loco.show_head": "Локомотив {ref}: модель {model}, усилие {effort}{why}; тянет {k}/{n}{ctx}:",
    "loco.show_none": "{ref} никого не тянет",
    "loco.short": "{ref} — модель {model}, усилие {effort}, тянет {k}/{n}: {cars}",
    "tracks.follows_why": "за своим локомотивом {lead}",
    "tracks.follows_line": "{ref} за {lead}: {status}, «{stage}»",
    "tracks.lead_scrapped_why": "его локомотив {lead} списан",
    "tracks.lead_scrapped_left": "{ref} отцеплен от списанного {lead}: назад на свой трек, {status}, «{stage}»",
    "tracks.rides_status": (
        "{ref} едет за {lead}: его статус — за локомотивом (ехать самому: {depot2} tracks car "
        "uncarry {lead} {ref} --why «…»)"
    ),
    "tracks.rides_stack": (
        "{ref} едет за {lead}: в стек идёт с локомотивом ({depot2} tracks car stack {lead}); ехать "
        "самому: {depot2} tracks car uncarry {lead} {ref} --why «…»"
    ),
    "tracks.why_with_model": "--why — вместе с --model или --effort",
    "tracks.model_needs_why": "не по умолчанию — только с причиной: {what} — --why «…»",
    "tracks.default_word": "по умолчанию",
    "tracks.status_rides": "за {lead}: {status}",
    "stages.rides": (
        "{ref} едет за {lead}: его этап — за локомотивом ({depot2} car stage {lead} …); --force --why «…» "
        "двигает его отдельно"
    ),
    "trains.what_lead": "[локомотив, тянет {k}/{n}] {title}",
    "trains.what_rides": "↳ {title} (за {lead})",
    "trains.locos_head": "Локомотивы:",
    "agents.rides_build": (
        "{ref} едет за {lead}: его собирают в запуске локомотива ({depot2} agents start {lead} --role build)"
    ),
    "agents.own_branch_rides": "он едет за {lead}",
    "agents.lead_not_queued": "{ref} не поставлен в очередь: {why}",
    "agents.lead_delivered": (
        "{ref} не поставлен в очередь: сдан прогоном {by} ({at}); дать его снова — {depot2} agents carry {id} {ref}"
    ),
    "cli.agent_model": "{car}: модель {model}, усилие {effort} (чем его лучше исполнять)",
    "cli.agent_model_from": "{car}: модель {model} ({src}), усилие {effort}",
    "agents.model_from.car": "своя у вагона",
    "agents.model_from.locomotive": "локомотива, locomotive.model",
    "agents.model_from.role": "его роли, models.{role}",
    "agents.model_from.config": "общая, model",
    "cli.agent_lead_queue": "{id}: вагоны, которые тянет его локомотив, — его очередь ({n}): {cars}",
    "cli.help.car_area": "его область (локомотив тянет вагоны одной области; по умолчанию — id его трека)",
    "cli.help.car_model": "модель, с которой его лучше запускать как локомотив ('' очищает; не по умолчанию — с --why)",
    "cli.help.car_effort": (
        "усилие, с которым его лучше запускать как локомотив ('' очищает; не по умолчанию — с --why)"
    ),
    "cli.help.car_model_why": (
        "почему не модель или усилие по умолчанию (locomotive.model, locomotive.effort) или, с --force, почему ветка "
        "прицепного вагона не ветка его локомотива"
    ),
    "cli.help.car_branch_force": (
        "с --branch и --why: своя ветка прицепного вагона, не ветка его локомотива (мягкие ворота, записывается как "
        "forced)"
    ),
    "cli.help.car_pr": (
        "его PR (и его живого объекта стека): N или его URL — репо, где он открыт, хранится (pr_repo); none "
        "очищает, прежний хранится в pr_was"
    ),
    "cli.help.pr_arg": (
        "его PR: N или его URL https://github.com/OWNER/NAME/pull/N — репо, где он открыт, хранится (pr_repo); "
        "голый номер ищется, где открыт, как раньше"
    ),
    "cli.help.car_carry": (
        "прицепить вагоны к локомотиву: он тянет их в одной ветке, на одном пути и в одном PR; ответ «тянет» или «не "
        "потянет: почему» (подходит ли, DoR вагона, вместимость), мягкие ворота"
    ),
    "cli.help.car_uncarry": "вагон — с локомотива, с причиной: назад на трек, со своим статусом и этапом",
    "marks.read_carried": "{ref} (прицеплен): раздел PR — {text}",
    "marks.read_carried_own": "{ref} (прицеплен): свой раздел — {text}",
    "web.lines.k": "путь",
    "web.lines.free_k": "пути",
    "web.lines.free": "свободны",
    "web.lines.n_show": "{n} · показать",
    "web.lines.ring_note": "кольцо — контекст агента от потолка {cap}",
    "web.lines.recent_show": "недавние: {n} · последний {id} {what} · показать",
    "web.lines.recent_hide": "недавние · свернуть",
    "web.pass.name": "паспорт вагона",
    "web.pass.since": "с {at}",
    "web.pass.gate_h": "Ворота {gate} → {stage}",
    "web.pass.facts_h": "Сведения",
    "web.q.board_empty": "пусто: {list}",
    "web.art.files_size": "файлов: {n} · {size}",
    "web.art.group_n": "в работе {live} · прибыли {arrived}",
    "web.art.n_size": "папок: {n} · {size}",
    "web.art.by_train": "по поездам · прибывшие свёрнуты",
    "web.art.idle_show": "поезда и треки без работы: {n} (папок: {folders}) · показать",
    "web.art.idle_hide": "поезда и треки без работы · свернуть",
    "web.art.none_n": "папок: {n}",
    "web.top.lang": "язык веб-вида",
    "web.lang.ru": "русский",
    "web.lang.en": "английский",
    "exits.what_empty": "что ушло — пусто: назови диапазон, реф или id текста",
    "exits.what_long": "что ушло — длиннее {n} символов: одна короткая строка",
    "exits.bad_path": "путь — имя из букв, цифр, . _ - (до 64), получено {got}",
    "exits.bad_verdict": "вердикт — один из {verdicts}, получено {got}",
    "exits.bad_since": "--since: дата (2026-12-01), момент (2026-12-01T10:00:00+02:00) или дней назад (7d), получено {got}",
    "exits.heading": "## Выходы",
    "exits.empty": "Выходов не записано.",
    "exits.table": "| когда | путь | что ушло | вердикт | кто |",
    "exits.board_heading": "### Выходы",
    "exits.quiet": "- {path}: выходов нет {days} дн. (последний: {last})",
    "exits.never": "никогда",
    "exits.logged": "выход записан: {path} — {verdict}",
    "config.exits_stale_days": "exits_log.stale_days — целое число дней, не меньше 1",
    "config.exits_paths": "exits_log: paths — список, он и backup_path, head_path — имена из букв, цифр, . _ - (до 64)",
    "cli.cmd.exits": "журнал выходов наружу: записать строку, показать строки",
    "cli.cmd.exits.log": "одна строка: когда (сейчас), путь, что ушло, вердикт, кто",
    "cli.cmd.exits.show": "строки, новые сверху; --since, --path, --limit, --json",
    "exits.check_heading": "## Карта выходов",
    "exits.map_empty": "В карте нет путей наружу.",
    "exits.map_table": "| путь | вид | куда | ворота |",
    "exits.check_ok": "У всех {n} путей есть ворота и свежая запись.",
    "exits.no_gate": "- {path}: без ворот",
    "exits.unmapped": "- {path}: депо знает путь, в карте его нет",
    "exits.unlogged": "- {path}: ворота есть, записей за окно нет (последняя: {last})",
    "exits.bad_last": "{path}: последняя запись — {verdict} ({at}), нужна «чисто» · {where} · записи: {depot2} exits show --path {path}",
    "exits.silent": "{path}: записей нет больше {days} дн. (последняя: {at}, {verdict}) · {where} · записи: {depot2} exits show --path {path}",
    "exits.red": "**Красное:** {line}",
    "exits.verdict.clean": "чисто",
    "exits.verdict.dirty": "грязно",
    "exits.verdict.error": "ошибка",
    "exits.verdict.skipped": "пропущено",
    "config.exits_map": "exits — список {{name, kind, where, gate}} (и, если нужно: logged, last, stale_days)",
    "config.exits_map_name": "exits: имя уникально, из букв, цифр, . _ - (до 64), получено {got}",
    "config.exits_map_kind": "exits: {name}: kind — одно из {kinds}",
    "config.exits_map_text": "exits: {name}: {field} — короткая непустая строка (logged: true или false)",
    "config.exits_map_last": 'exits: {name}: last — "clean" или поля нет',
    "config.exits_map_days": "exits: {name}: stale_days — целое число дней, не меньше 1",
    "cli.cmd.exits.check": "карта путей наружу: код 1, если у пути нет ворот, свежей записи, места в карте или, где карта просит, последняя запись не «чисто»",
    "cli.arg.exits.path": "имя пути наружу",
    "cli.arg.exits.what": "что ушло: диапазон, реф или id текста (одна короткая строка)",
    "cli.arg.exits.verdict": "чем кончилось",
    "cli.arg.exits.by": "кто или что (по умолчанию — команда)",
    "cli.arg.exits.since": "с даты, момента или дней назад (7d)",
    "cli.arg.exits.show_path": "только строки этого пути",
    "cli.arg.exits.limit": "не больше стольких строк",
}
