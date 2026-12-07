# Читаемый граф, карта сцены и галереи: план реализации

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** сделать граф читаемым (А — Quartz, Б — отдельная карта сцены с постоянной раскладкой) и добавить галереи группам и картинки лейблам, журналам и клубам.

**Architecture:**
- Python (`scripts/`) готовит данные из `data/`: граф для карты, превью карты, кандидатов в галереи.
- Node (`scripts/map/`) считает раскладку ForceAtlas2 и собирает отдельный JS-бандл карты (Sigma.js) через esbuild.
- Quartz показывает карту на странице `content/karta.md` через свой компонент, который грузит бандл и данные только там.
- Раскладка хранится в `data/map_layout.json` и коммитится.

**Tech Stack:** Python 3.12+ / PyYAML / unittest; Node 22, esbuild (уже есть), sigma, graphology, graphology-layout-forceatlas2; Quartz 4.

**Spec:** `docs/superpowers/specs/2026-12-07-ui-graph-gallery-design.md` (продолжает `docs/superpowers/specs/2026-12-07-please-kill-me-graph-design.md`).

## Global Constraints

- Всё из прошлого плана остаётся в силе: не коммитить `book/`, `build/`, цитаты; фото только свободные и с автором (`_is_free` + `clean_author`); у живых людей только год рождения; почта в коммитах только noreply; UA `please-kill-me-graph/0.1 (open-source hobby project)`.
- Сборка сайта и CI работают без сети. Сеть нужна только скриптам подготовки (`gallery.py candidates`, `gallery.py apply`).
- Карта: бандл + данные ≤ 1 МБ (без сжатия); ничего не грузится с чужого CDN.
- Подпись к снимку галереи: «год — что на снимке»; если год неизвестен, пишем «год неизвестен». «Эпоха книги» — по 1985 год включительно; такие снимки идут первыми, по годам.
- Галерея: до 6 фото на группу. Клик по фото открывает страницу файла на Commons в новой вкладке. В репозитории только превью шириной ~400px.
- Сила связи на карте: A→B + B→A из `data/mentions.csv` (включая 1). Связи участия видны всегда и рисуются иначе.
- Раскладка: при пересчёте старт с прежних координат; новая раскладка с нуля только по флагу `--fresh`. Узел без координат ставится в центр масс соседей.
- Тексты интерфейса — по-русски, обычным регистром.
- Тесты: `.venv/bin/python -I -m unittest discover tests`; JS-проверки через `node`.

## Review Focus

1. Узел есть в `data/`, но его нет в `data/map_layout.json` (добавили человека, раскладку не пересчитали): карта собирается, узел стоит у соседей. Тест в Task 2.
2. Узел без соседей и без координат: стоит у края карты, а не в NaN или (0,0) поверх всех. Тест в Task 2.
3. Commons-файл без даты, с датой «circa 1977» или «1970s»: год распознан или «год неизвестен», порядок сохраняется. Тест в Task 6.
4. Удалили узел из `data/`, а в раскладке он остался: в данные карты он не попадает. Тест в Task 2.
5. Снимок галереи без строки в `CREDITS.md`: `check_publish.py` падает. Тест в Task 8.

---

### Task 1: А — граф Quartz читаемее

**Files:**
- Modify: `quartz/components/scripts/graph.inline.ts` (создание подписей, около строки 388; масштабирование подписей, около строки 523)
- Modify: `quartz.layout.ts`

- [ ] **Step 1:** Подписи узлов-«хабов» видны всегда. Хаб — один из 25 узлов с наибольшим числом связей в текущем графе (для локального графа — 5). Остальные подписи по-прежнему появляются при наведении или приближении. При масштабировании альфа хабов не опускается ниже 1. Комментарий `// проект: ...`, как у прошлых правок.
- [ ] **Step 2:** В `quartz.layout.ts` включить `focusOnHover: true` для локального графа в карточке и для всплывающего глобального.
- [ ] **Step 3:** Проверка: `npx quartz build` выдаёт `Done processing`. Сделать скриншоты карточки «Рон Эштон» и всплывающего глобального графа (headless Chrome, `--use-angle=swiftshader`, как в прошлом плане). Ожидание: подписи хабов видны без наведения и не налезают кашей.
- [ ] **Step 4:** Commit `site: hub labels and hover focus in Quartz graph`.

### Task 2: данные карты (Python)

**Files:**
- Create: `scripts/map_data.py`, `tests/test_map_data.py`

**Interfaces:**
- Consumes: `build_notes.load_nodes()`, `build_notes.safe_filename`, `data/mentions.csv`, `data/map_layout.json` (`{"<name>": [x, y]}`; если файла нет, все узлы без координат).
- Produces:
  - `build_graph(nodes, mentions) -> {"nodes": [...], "edges": [...]}`
    - Узел: `{"id": name, "type": "people|bands|labels|magazines|clubs", "aliases": [...], "url": "<type>/<slug>", "size": int}`. `size` — число связей.
    - Ребро: `{"s", "t", "kind": "member"|"mention", "w": int}`. Ребро `mention` ненаправленное, `w = A→B + B→A`. Ребро `member` строится из `memberships`, `w = 0`.
    - Для `url` использовать slug Quartz: пробелы → `-`.
  - `place(graph, layout) -> graph` с координатами `x`, `y` у каждого узла:
    - узел из раскладки получает свои координаты;
    - узел без координат ставится в центр масс соседей, у которых координаты есть;
    - узел без соседей с координатами ставится по кругу у внешнего края bounding box (радиус = 1.1 × max);
    - узлы, которых нет в `nodes`, отбрасываются.
  - CLI:
    - `map_data.py export` → `build/map/graph.json` (без координат, вход для раскладки);
    - `map_data.py site` → `quartz/static/scene-map.json` (с координатами) и `content/karta-preview.svg`. В превью точки цветами типов, без подписей, ширина 800, только `<circle>` и `<line>`, линии только `member`.

- [ ] **Step 1: Тесты**
  - `test_mention_edges_undirected_summed`: A→B 3 и B→A 2 дают одно ребро с `w=5`.
  - `test_member_edges_kept`: у человека в `memberships` группа → ребро `member`.
  - `test_new_node_at_neighbour_centroid`: соседи в (0,0) и (2,2) → новый узел в (1,1).
  - `test_isolated_node_outside_box`: у узла нет соседей → координаты конечные, за пределами bbox.
  - `test_removed_node_dropped`: лишнее имя в раскладке не попадает в выход.
  - `test_preview_svg_has_no_text`: в SVG нет `<text`.
- [ ] **Step 2:** Запустить тесты. Ожидание: FAIL (модуля нет).
- [ ] **Step 3:** Реализовать `scripts/map_data.py`.
- [ ] **Step 4:** Тесты зелёные. `map_data.py export` пишет `build/map/graph.json`; узлов столько же, сколько YAML в `data/`.
- [ ] **Step 5:** Добавить `quartz/static/scene-map.json` и `quartz/static/scenemap.js` в `.gitignore`. Commit `map: graph export and placement`.

### Task 3: раскладка (Node)

**Files:**
- Create: `scripts/map/layout.mjs`, `data/map_layout.json`
- Modify: `package.json` (devDependencies `graphology`, `graphology-layout-forceatlas2`, `sigma`; скрипты `map:layout`, `map:build`)

**Interfaces:**
- Consumes: `build/map/graph.json` (Task 2), старый `data/map_layout.json`, если он есть.
- Produces: `data/map_layout.json` `{"<name>": [x, y]}`, координаты округлены до 0.1. Запуск: `npm run map:layout` (`node scripts/map/layout.mjs [--fresh]`).
- Веса: ребро `member` = 5, ребро `mention` = `min(w, 10) / 2`. Старт: прежние координаты; новых ставить так же, как `place()` в Task 2, но в JS (центр масс соседей, иначе случайно); `--fresh` — всё случайно с фиксированным seed. ForceAtlas2: `settings = inferSettings(graph)` + `barnesHutOptimize: true`, 500 итераций.

- [ ] **Step 1:** В конце скрипта самопроверка через assert: все узлы из `graph.json` есть в выходе; координаты конечные; разброс по x и y больше 10 (раскладка не схлопнулась).
- [ ] **Step 2:** `npm install -D graphology graphology-layout-forceatlas2 sigma`, затем `npm run map:layout -- --fresh`. Ожидание: файл записан, assert прошёл.
- [ ] **Step 3:** Устойчивость: запустить ещё раз без `--fresh`. Ожидание: средний сдвиг узла меньше 5% размера карты. Скрипт печатает это число.
- [ ] **Step 4:** Commit `map: ForceAtlas2 layout`. В коммит входят `data/map_layout.json`, `package.json` и lock-файл.

### Task 4: страница «Карта сцены» (Б)

**Files:**
- Create: `scripts/map/app.ts`, `scripts/map/build.mjs`, `quartz/components/SceneMap.tsx`, `quartz/components/styles/scenemap.scss`
- Modify: `quartz/components/index.ts`, `quartz.layout.ts`, `scripts/build_notes.py` (страница `content/karta.md`, превью на главной), `tests/test_build_notes.py`

**Interfaces:**
- Consumes: `quartz/static/scene-map.json` (Task 2), CSS-переменные `--node-*` и цвета темы (`custom.scss`).
- Produces:
  - Бандл `quartz/static/scenemap.js`: `npm run map:build`, esbuild, minify, формат iife.
  - Компонент `SceneMap` рендерится только при `slug === "karta"`: контейнер, поле поиска, переключатели типов, ползунок, `<script src="/static/scenemap.js" defer>`. Пути строить с учётом `baseUrl`, как делает Quartz для своих ресурсов.

- [ ] **Step 1: Тесты для генератора страниц**
  - `test_index_has_map_link_and_preview`: `render_index` содержит ссылку `[[karta|Открыть карту сцены]]` и `![[karta-preview.svg]]`.
  - `test_map_page_written`: `build_all` пишет `content/karta.md` с title «Карта сцены».

  Запустить → FAIL, реализовать в `build_notes.py`, запустить → PASS. На главной глобальный граф Quartz убрать из `quartz.layout.ts`; его место занимает превью.
- [ ] **Step 2:** `app.ts` на sigma + graphology, поведение:
  - узлы из JSON с готовыми `x`/`y`, раскладка в браузере не считается;
  - цвет узла — `--node-<type>`, читается из CSS; при смене темы (`themechange`) цвета перечитываются;
  - размер узла растёт с `size`;
  - подписи по масштабу: `labelRenderedSizeThreshold` подобрать так, чтобы при полном охвате читались около 25 крупных узлов;
  - рёбра `member` толще и темнее, рёбра `mention` тоньше; ползунок «сила связи» (1–10, старт 3) скрывает `mention` с `w` меньше значения, `member` не трогает;
  - переключатели типов скрывают узлы этого типа вместе с их рёбрами;
  - поиск с автодополнением по имени и алиасам (`<datalist>` достаточно). Выбор центрирует камеру на узле и подсвечивает его и соседей, остальные тускнеют; Esc сбрасывает;
  - наведение подсвечивает узел и соседей, клик открывает `url` узла (обычный переход, SPA Quartz не нужен);
  - управление с клавиатуры: Tab по контролам, у контролов видимые подписи.
- [ ] **Step 3:** Проверка размера: `node scripts/map/build.mjs` печатает размер бандла и `scene-map.json`. Ожидание: сумма ≤ 1 МБ, иначе скрипт падает.
- [ ] **Step 4:** Проверка глазами:
  1. Собрать: `map_data.py site`, `npm run map:build`, `npx quartz build --serve`.
  2. Скриншоты `/karta` в светлой и тёмной теме, ширина 1400 и 375 (для 375 через iframe, как в прошлом плане).
  3. Скриншот главной с превью.

  Ожидание: видны «районы», крупные подписи читаются, на телефоне контролы не налезают на карту.
- [ ] **Step 5:** Commit `map: scene map page`.

### Task 5: CI и README

**Files:**
- Modify: `.github/workflows/deploy.yml`, `README.md`, `package.json`

- [ ] **Step 1:** В workflow после проверки публикации добавить по порядку:
  1. `python3 scripts/map_data.py site`;
  2. после `npm ci` — `npm run map:build`;
  3. затем `npx quartz build`.

  Раскладка в CI не пересчитывается, она берётся из `data/map_layout.json`.
- [ ] **Step 2:** В README, в «Собрать локально», добавить эти шаги. Отдельно описать, как пересчитать раскладку: `map_data.py export` → `npm run map:layout`.
- [ ] **Step 3:** Прогнать локально ту же последовательность, что в CI, в чистом окружении: venv только из `requirements.txt`, затем `npm ci`. Ожидание: `Done processing`, файлы `public/karta/index.html` и `public/static/scenemap.js` существуют.
- [ ] **Step 4:** Commit `ci: build scene map`.

### Task 6: кандидаты в галереи

**Files:**
- Create: `scripts/gallery.py`, `tests/test_gallery.py`, фикстура `tests/fixtures/commons_category.json` (урезанный реальный ответ `categorymembers` + `imageinfo`)
- Modify: `scripts/wikidata.py` (запрос P373 «Commons category» и P154 «logo» для QID объединений)

**Interfaces:**
- Consumes: `wikidata.sparql`, `wikidata._get`, `wikidata._is_free`, `wikidata.clean_author`, `wikidata.download`; YAML объединений с `qid`.
- Produces:
  - `parse_year(datetime_original: str, title: str) -> int | None`. Распознаёт «1977», «1977-05-01», «circa 1977», «c. 1977», «1970s» (→ 1970) и год в имени файла. Иначе `None`.
  - `rank(cands) -> list`: сначала год ≤ 1985 по возрастанию, потом год > 1985 по возрастанию, потом без года.
  - `parse_category(api_response) -> list[{file, year, author, license, source, thumb, description}]`: только свободные и с автором после `clean_author`.
  - CLI `gallery.py candidates` → `build/gallery/candidates.json`, превью скачиваются в `build/gallery/preview/<Org>/` (до 20 на объединение, после `rank`). Логотип P154 добавляется кандидатом с пометкой `logo: true`. Запросы к Commons пачками по 50, как `commons_batch`.

- [ ] **Step 1: Тесты**
  - `test_parse_year_variants`: «1977», «circa 1977», «1970s», «2006-08-15», «» и год в title.
  - `test_rank_era_first`: годы [2006, 1969, None, 1977] → [1969, 1977, 2006, None].
  - `test_parse_category_filters_nonfree_and_unknown_cc`: на фикстуре.
- [ ] **Step 2:** FAIL → реализовать → PASS.
- [ ] **Step 3:** Запуск `gallery.py candidates` (нужна сеть). Ожидание: у Ramones, The Stooges, CBGB, Elektra Records по ≥5 кандидатов. Число кандидатов по каждому объединению напечатано.
- [ ] **Step 4:** Commit `gallery: Commons candidates`.

### Task 7: отбор и подписи (Claude)

**Files:**
- Create: `build/gallery/pick.yaml` (не коммитится)
- Modify: `scripts/gallery.py` (`apply`), `tests/test_gallery.py`, `data/<type>/*.yaml`, `content/photos/gallery/*`

**Interfaces:**
- Формат `pick.yaml`: `{"<Org>": [{"file": "<Commons title>", "year": int|null, "caption": "что на снимке"}], ...}`. Порядок в списке и есть порядок в галерее. Для лейблов, журналов и клубов — список из одного элемента, он становится `photo`.
- `apply(pick, candidates, nodes)` пишет:
  - у групп `gallery: [{file, year, caption, author, license, source}]`;
  - у остальных объединений `photo: {file, author, license, source}`.

  Файлы скачиваются в `content/photos/gallery/<safe Org> <n><ext>`, где `n` — номер в списке, начиная с 1. Для лейблов и прочих — в `content/photos/<safe Org><ext>`, как у людей. Файлы, которые уже есть, не перекачиваются.

- [ ] **Step 1: Тесты**
  - `test_apply_band_gallery`: у группы появляется `gallery` из 2 элементов с автором и лицензией из кандидатов.
  - `test_apply_label_sets_photo`.
  - `test_apply_rejects_file_not_in_candidates`: `ValueError` с именем файла.
  - `test_apply_caps_at_six`.

  FAIL → реализовать → PASS.
- [ ] **Step 2:** Отбор глазами. Посмотреть превью из `build/gallery/preview/` (Read по картинкам) и выбрать по каждой группе до 6 снимков.
  - Выкидывать газетную рекламу, таблички, дубли и снимки, где нет группы или её участника.
  - Сохранять порядок `rank`.
  - Подпись: «что на снимке», 3–10 слов, без домыслов. Опираться на название файла и описание Commons. Год пишется отдельно, в `year`.
  - Для лейблов, журналов и клубов: логотип, если он `logo: true` и свободный, иначе фото места. Если ничего подходящего нет — пропустить.
- [ ] **Step 3:** Запустить `gallery.py apply` (сеть). Затем `scripts/check_publish.py`. Ожидание: падает только на отсутствующих строках `CREDITS.md` (Task 8 это чинит) либо проходит.
- [ ] **Step 4:** Commit `gallery: picks for bands, logos and venues`. В Ruling записать, сколько групп осталось без галереи.

### Task 8: отрисовка галерей

**Files:**
- Modify: `scripts/build_notes.py`, `tests/test_build_notes.py`, `scripts/check_publish.py`, `tests/test_check_publish.py`, `quartz/styles/custom.scss`

**Interfaces:**
- Consumes: поле `gallery` из Task 7.
- Produces:
  - В заметке группы секция `## Галерея` после основного фото. Каждый снимок — HTML-разметка, потому что нужна ссылка наружу и подпись:

    ```html
    <figure>
      <a href="{source}" target="_blank" rel="noopener">
        <img src="../photos/gallery/..." alt="{Org}: {caption}, {year}">
      </a>
      <figcaption>{year или «год неизвестен»} — {caption}. Фото: {author}, {license}</figcaption>
    </figure>
    ```

    Путь до картинки проверить на сайте. В Obsidian допустимо, что HTML-вставки показываются как есть.
  - В `CREDITS.md` строка `- {Org} {n}: {author}, {license}, {source}` на каждый снимок. `check_publish` сопоставляет её по стему, как сейчас.

- [ ] **Step 1: Тесты**
  - `test_gallery_rendered_with_year_and_author`.
  - `test_gallery_unknown_year_text`.
  - `test_credits_include_gallery`.
  - `test_gallery_photo_without_credit_rejected` (в `test_check_publish.py`).

  FAIL → реализовать → PASS.
- [ ] **Step 2:** CSS: сетка `figure` в 2–3 колонки на десктопе и 1 на телефоне, подпись мелким шрифтом, видимый фокус у ссылки. Плавающее основное фото справа не должно ломать сетку, поэтому у галереи `clear: both`.
- [ ] **Step 3:** Пересобрать заметки (`build_notes.py --lint` и `build_notes.py`), затем `npx quartz build`. Сделать скриншоты карточек Ramones и Elektra Records. Прогнать `check_publish.py`. Ожидание: OK.
- [ ] **Step 4:** Commit `site: band galleries`.
