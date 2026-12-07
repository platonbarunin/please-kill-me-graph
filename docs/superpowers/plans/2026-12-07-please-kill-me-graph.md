# Граф «Прошу, убей меня» — план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Открытый сайт (Quartz + GitHub Pages) и vault Obsidian с карточками людей, групп, лейблов, журналов и клубов из книги и графом «кто о ком рассказывает» и «кто где состоял».

**Architecture:** Python-скрипты (одна зависимость — PyYAML): книга → счётчики упоминаний; Wikidata/Commons → факты и фото; Claude в сессии пишет тексты в `data/*.yaml`; генератор собирает `content/*.md`. Quartz v4 собирает сайт из `content/`.

**Tech Stack:** Python 3.14 + PyYAML в `.venv` (тесты — `unittest`), Wikidata/Commons API, Quartz v4 (Node 26), GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-07-please-kill-me-graph-design.md`

## Global Constraints

- Никогда не коммитить `book/`, `build/`, `*.fb2`, цитаты из книги и описания из «Действующих лиц» дословно. В репозиторий из книги попадают только счётчики упоминаний (`data/mentions.csv`: `source,target,count`, без названий глав).
- Фото — только Wikimedia Commons с лицензией из списка: `Public domain`, `CC0`, `CC BY *`, `CC BY-SA *`. Нет автора или лицензии в метаданных → фото не берём.
- Живые люди: только год рождения. Полная дата — только если есть дата смерти.
- Тексты — русский, своими словами; биография ровно 2 предложения; вехи 2–5; карьера 3–5 пунктов.
- Имена — как в русском издании; оригинал в поле `original`.
- В `[[ссылки]]` и граф — связи упоминаний с count ≥ 2; одиночные — простым текстом. Объединения на сайте: ≥3 упоминаний или ≥1 участник-персонаж.
- Данные — YAML (`allow_unicode=True, sort_keys=False`), единственная зависимость PyYAML в `requirements.txt`, окружение `.venv` (в `.gitignore`); все команды `python3 -I` заменяются на `.venv/bin/python -I`. Путь: `data/<тип>/<Имя>.yaml`, тип ∈ `people, bands, labels, magazines, clubs`.
- Запросы к Wikidata/Commons — с `User-Agent: please-kill-me-graph/0.1 (open-source hobby project)`, без личных данных; пауза ≥0.5 с между запросами.
- Python-скрипты, читающие внешние данные, запускать с `python3 -I`.
- git push и создание репозитория на GitHub — только после явного «да» от пользователя.

## Review Focus

1. Человек/объединение без Wikidata → карточка всё равно собирается (только роль-строка и связи, без фото и дат) — тест в Task 5.
2. Файл Commons без автора или с несвободной лицензией → фото не скачивается и не упоминается — тест в Task 2.
3. Живой человек с полной датой рождения в Wikidata → в данных и на сайте только год — тест в Task 2.
4. Два узла с одинаковым именем (человек и группа, тёзки) → генератор падает с понятной ошибкой, а не перезаписывает файл — тест в Task 5.
5. Имена с `/`, `:`, `«»`, `?` → безопасное имя файла, а `[[ссылка]]` ведёт на него (через алиас) — тест в Task 5.

---

### Task 1: Доработка извлечения из книги

**Files:**
- Modify: `scripts/extract.py`, `.gitignore` (+`.venv/`)
- Create: `requirements.txt` (`PyYAML>=6`); первым шагом `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt`
- Create: `tests/test_extract.py`, `tests/fixtures/mini.fb2` (синтетический текст, написан с нуля — не из книги)

**Interfaces:**
- Produces:
  - `parse_cast(body: str) -> list[dict]` (`{"name", "aliases"}`)
  - `parse_quotes(body: str) -> list[dict]` (`{"chapter","speaker","text"}`)
  - `is_person(speaker: str) -> bool` — False для газетных вырезок (начинается с `«` или содержит 4-значный год)
  - `org_candidates(quotes) -> collections.Counter` — латинские названия (последовательности слов с заглавной латинской буквы, допускаются цифры: `MC5`, `New York Dolls`) и клубы в кавычках «…» после слов «клуб», «в», «у»
  - `count_mentions(quotes, nodes: list[dict]) -> dict[tuple[str,str], int]`; `nodes` — `{"name","aliases"}` людей и объединений
  - CLI: `.venv/bin/python -I scripts/extract.py BOOK.fb2 [--orgs data/orgs.yaml]` → `build/people.json`, `build/quotes.json`, `build/org_candidates.csv`, `data/mentions.csv`

- [ ] **Step 1: Перенести три существующих `assert` из `extract.py` в `tests/test_extract.py` и написать тесты**

```python
def test_newspaper_is_not_person():
    self.assertFalse(is_person("«Нью-Йорк пост», 13 октября 1978 года"))
    self.assertTrue(is_person("Ди Ди Рамон"))
def test_speaker_outside_cast_is_mentionable():   # mini.fb2: «Стерлинг Моррисон» говорит, но не в касте
    nodes = build_nodes(parse_cast(body), quotes)
    self.assertIn("Стерлинг Моррисон", [n["name"] for n in nodes])
def test_org_mentions_counted():
    m = count_mentions(quotes, [{"name": "Stooges", "aliases": ["The Stooges"]}])
    self.assertEqual(m[("Рон Эштон", "Stooges")], 2)
def test_org_candidates_finds_latin_and_clubs():
    c = org_candidates(quotes)
    self.assertIn("MC5", c); self.assertIn("CBGB", c)
```

- [ ] **Step 2:** `.venv/bin/python -I -m unittest discover tests -v` → FAIL (нет функций)
- [ ] **Step 3: Реализовать** `is_person`, `build_nodes(cast, quotes) -> list[dict]` (каст + говорящие вне каста, без газет), `org_candidates`, `count_mentions`; убрать `assert` из модуля; `mentions.csv` без глав.
- [ ] **Step 4:** тесты → PASS; затем `.venv/bin/python -I scripts/extract.py book/*.fb2` → печатает «говорят, но нет в касте» без газет; `data/mentions.csv` существует.
- [ ] **Step 4b:** Claude сверяет топ-30 связей из `data/mentions.csv` с `build/quotes.json` (речь действительно о том человеке); ложные — исключить через список `data/mention_exclude.csv` (`source,target`), который `extract.py` учитывает.
- [ ] **Step 5: Commit** `git add scripts tests data/mentions.csv && git commit -m "extract: speakers outside cast, org candidates, publishable mentions"`

### Task 2: Клиент Wikidata/Commons

**Files:**
- Create: `scripts/wikidata.py`, `tests/test_wikidata.py`, `tests/fixtures/wd_*.json`, `tests/fixtures/commons_*.json` (реальные ответы API, сохранённые один раз)

**Interfaces:**
- Produces:
  - `search(name: str, lang: str = "ru") -> list[dict]` (`{"qid","label","description"}`) — сеть
  - `parse_entity(entity: dict) -> dict` — чистая функция: `{"qid","original","born","died","image","occupations":[qid],"member_of":[qid],"labels":[qid],"employers":[qid],"inception","dissolved","enwiki","ruwiki"}`
  - `public_date(born: str|None, died: str|None) -> str|None` — `"1948"` если `died` пуст, иначе полная дата
  - `parse_commons(meta: dict) -> dict|None` — `{"author","license","source"}` или `None`, если автора нет или лицензия не из списка Global Constraints
  - `fetch_entity(qid) -> dict`, `commons_meta(filename) -> dict`, `download_thumb(filename, dest: Path, width=400)` — сеть

- [ ] **Step 1: Тесты на чистые функции**

```python
def test_living_person_year_only():
    self.assertEqual(public_date("1947-04-21", None), "1947")
def test_dead_person_full_date():
    self.assertEqual(public_date("1948-07-17", "2009-01-06"), "1948-07-17")
def test_nonfree_photo_rejected():
    self.assertIsNone(parse_commons(load("commons_fairuse.json")))
def test_no_author_rejected():
    self.assertIsNone(parse_commons(load("commons_noauthor.json")))
def test_ccbysa_accepted():
    self.assertEqual(parse_commons(load("commons_ccbysa.json"))["license"], "CC BY-SA 3.0")
def test_parse_entity_ron_asheton():
    e = parse_entity(load("wd_ron_asheton.json"))
    self.assertEqual(e["original"], "Ron Asheton"); self.assertTrue(e["died"])
```

- [ ] **Step 2:** FAIL → **Step 3:** реализовать (urllib, `wbsearchentities`, `Special:EntityData/<qid>.json`, Commons `prop=imageinfo&iiprop=extmetadata|url&iiurlwidth=400`; HTML из `Artist` вычищать) → **Step 4:** PASS
- [ ] **Step 5: Commit** `feat: wikidata/commons client`

### Task 3: Сопоставление с Wikidata (работа Claude в сессии + скрипт-помощник)

**Files:**
- Create: `scripts/match.py`, `data/orgs.yaml`, `data/wikidata.csv`, `data/review.md`

**Interfaces:**
- Consumes: `build_nodes`, `org_candidates` (Task 1), `search`, `fetch_entity`, `parse_entity` (Task 2)
- Produces: `data/orgs.yaml` — `[{"name","type","aliases"}]`, type ∈ `bands,labels,magazines,clubs`; `data/wikidata.csv` — `name,type,qid,note` (qid пуст, если не найден/сомнителен)

- [ ] **Step 1:** Claude чистит `build/org_candidates.csv` в `data/orgs.yaml`: сливает варианты (`Dolls` → `New York Dolls` с алиасом), выкидывает не-объединения, Фабрика Уорхола → `clubs`. Перезапуск `extract.py --orgs data/orgs.yaml`; оставить объединения с ≥3 упоминаний или участником-персонажем (участие проверяется после Task 4 — пока оставить все ≥1).
- [ ] **Step 2:** `scripts/match.py` для каждого узла пишет топ-3 кандидата Wikidata в `build/match_candidates.json` (поиск по ru, затем en-транслитерации из алиасов).
- [ ] **Step 3:** Claude выбирает qid по правилам спеки: род занятий подходит (музыкант/актёр/писатель/фотограф/менеджер/…; для объединений — группа/лейбл/журнал/клуб), рождение 1920–1965 (для людей), согласуется с ролью в книге. Сомнительное → `data/review.md` (имя, кандидаты, почему сомнение), qid пуст.
- [ ] **Step 4: Проверка:** `.venv/bin/python -I -c "import csv;r=list(csv.DictReader(open('data/wikidata.csv')));print(len(r),sum(bool(x['qid']) for x in r))"` — число строк = числу узлов; выборочно 10 qid открыть и сверить вручную.
- [ ] **Step 5: Commit** `data: wikidata matches and org list`. Сообщить пользователю про `data/review.md`.

### Task 4: Факты и фото

**Files:**
- Create: `scripts/fetch_facts.py`, `data/<тип>/<Имя>.yaml`, `content/photos/*.jpg`

**Interfaces:**
- Consumes: `data/wikidata.csv`, функции Task 2
- Produces: YAML узла (структура ниже):
  `{"name","type","original","aliases","qid","born","died","enwiki","ruwiki","photo":{"file","author","license","source"}|null,"memberships":[{"org","role","years"}],"text":{"bio":"","dates":[],"career":[]},"reviewed":false}`
  `memberships` — только на объединения из `data/orgs.yaml` (по qid из P463/P264/P108 и обратному P527 «состав» у групп).

- [ ] **Step 1:** тест: `merge_facts(existing: dict, facts: dict) -> dict` не трогает `text` и `reviewed` в уже существующем файле (повторный запуск не затирает тексты).
- [ ] **Step 2–4:** FAIL → реализовать (`born` через `public_date`, фото через `parse_commons` + `download_thumb`, имя файла фото = безопасное имя узла) → PASS.
- [ ] **Step 5:** Прогнать для всех; проверка: `grep -L '"author"' ...` — у всех узлов с `photo` есть автор и лицензия. Обновить объединения в `data/orgs.yaml` по правилу «≥3 упоминаний или ≥1 участник». Commit `data: facts and free photos`.

### Task 5: Генератор заметок

**Files:**
- Create: `scripts/build_notes.py`, `tests/test_build_notes.py`

**Interfaces:**
- Consumes: `data/<тип>/*.yaml`, `data/mentions.csv`
- Produces: `content/<тип>/<безопасное имя>.md`, `content/photos/CREDITS.md`, `content/index.md`; функции `safe_filename(name) -> str`, `render_note(node, mentions_out, mentions_in, members) -> str`

- [ ] **Step 1: Тесты**

```python
def test_node_without_wikidata_renders():
    md = render_note(node(qid="", photo=None, text={"bio":"Роль в сцене.","dates":[],"career":[]}), [], [], [])
    self.assertIn("Роль в сцене.", md); self.assertNotIn("![[", md)
def test_weak_mentions_not_linked():
    md = render_note(node(), [("Игги Поп", 5), ("Нико", 1)], [], [])
    self.assertIn("[[Игги Поп]] — 5", md); self.assertIn("Нико — 1", md); self.assertNotIn("[[Нико]]", md)
def test_name_collision_fails():
    with self.assertRaises(ValueError): build_all([node(name="Suicide", type="bands"), node(name="Suicide")])
def test_unsafe_name_gets_alias():
    self.assertEqual(safe_filename("Фред «Соник» Смит"), "Фред Соник Смит")
    self.assertIn('aliases: ["Фред «Соник» Смит"]', render_note(node(name="Фред «Соник» Смит"), [], [], []))
def test_unreviewed_banner():
    self.assertIn("сгенерировано", render_note(node(reviewed=False), [], [], []))
```

- [ ] **Step 2–4:** FAIL → реализовать по формату заметки из спеки (frontmatter + фото с подписью + био + «Ключевые даты» + «Карьера» + «Группы и объединения» / «Участники» + «Рассказывает о» + «О нём рассказывают» + «Источники»; `tags: [<тип>]` для раскраски графа) → PASS
- [ ] **Step 5:** Commit `feat: note generator`

### Task 6: Тексты карточек (работа Claude в сессии)

**Files:** Modify: `data/<тип>/*.yaml` (поле `text`)

- [ ] **Step 1:** Пачками по ~20 узлов: читать en/ru Wikipedia по ссылкам из JSON, писать `bio` (ровно 2 предложения), `dates` (2–5), `career` (3–5; для музыкантов/писателей — главные альбомы/книги с годами). Без Wikipedia — одна строка роли своими словами по смыслу касты (не копируя формулировку книги), `dates`/`career` пустые.
- [ ] **Step 2: Проверка пачки:** скрипт-проверка `.venv/bin/python -I scripts/build_notes.py --lint` — bio ровно 2 предложения, длины списков в рамках, нет совпадений ≥8 слов подряд с `build/quotes.json` и описаниями касты (проверка на случайное копирование книги). Добавить `lint_text(text, book_ngrams) -> list[str]` в `build_notes.py` с тестом.
- [ ] **Step 3:** Commit после каждой пачки `content: texts batch N`.

### Task 7: Сайт на Quartz

**Files:**
- Create: Quartz v4 из `https://github.com/jackyzha0/quartz` (ветка v4) в корень репозитория, сохранив наши `scripts/ data/ docs/ tests/`; Modify: `quartz.config.ts`, `quartz.layout.ts`, `quartz/styles/custom.scss`

- [ ] **Step 1:** Развернуть Quartz по его документации (`npm i`, наш `content/` вместо демо). Проверить, что `.gitignore` Quartz не затёр наши правила (book/, build/).
- [ ] **Step 2:** `quartz.config.ts`: `pageTitle: "Прошу, убей меня — кто есть кто"`, `locale: "ru-RU"`, `baseUrl` — заглушка до создания репозитория. Граф: глобальный граф на главной, локальный на карточках; раскраска узлов по `tags`/папке, если поддерживается, иначе значок типа в заголовке.
- [ ] **Step 3:** Тема: использовать skill `frontend-design:frontend-design` — панк/зин-эстетика, контраст, читаемость (WCAG AA), светлая и тёмная схемы.
- [ ] **Step 4: Проверка:** `npx quartz build --serve` → открыть `http://localhost:8080`, поиск «Рон» находит Рона Эштона, граф отрисовывается, у карточки фото с подписью, ссылки работают. Скриншот пользователю.
- [ ] **Step 5:** Commit `site: quartz with custom theme`

### Task 8: Подготовка к публикации

**Files:**
- Create: `README.md`, `LICENSE` (MIT, код), `LICENSE-content` (CC BY-SA 4.0, `content/` и `data/`), `scripts/check_publish.sh`, `.github/workflows/deploy.yml` (из документации Quartz «Hosting → GitHub Pages»)

- [ ] **Step 1:** `check_publish.sh` падает, если: `git ls-files` содержит `book/`, `build/`, `.fb2`, `quotes.json`; в `git log --format='%ae %ce'` есть адрес не на `noreply`; в `content/` есть фото без строки в `CREDITS.md`.
- [ ] **Step 2:** Проверить скрипт: временно `git add -f` фиктивный `book/x.fb2` → скрипт падает; убрать → проходит.
- [ ] **Step 3:** README: что это; книга не включена — купите её; источники (Wikidata, Wikipedia, Commons); тексты сгенерированы Claude и могут содержать ошибки — правки через PR; лицензии.
- [ ] **Step 4:** Commit `chore: licenses, readme, publish check, deploy workflow`.
- [ ] **Step 5:** Спросить пользователя: создать публичный репозиторий на GitHub и запушить? Только после «да»: `gh repo create`, push, включить Pages, проставить `baseUrl`.
