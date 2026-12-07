"""data/<тип>/*.yaml + data/mentions.csv → content/ (заметки Obsidian/Quartz).
Заметки целиком генерируются: правки — только в data/.
Запуск: .venv/bin/python -I scripts/build_notes.py"""
import collections
import html, csv, re, shutil, sys
from pathlib import Path
import yaml

TYPES = {"people": "Люди", "bands": "Группы", "labels": "Лейблы", "magazines": "Журналы", "clubs": "Клубы и места"}
MIN_LINK = 2  # слабее — простым текстом, чтобы граф не стал клубком


def safe_filename(name):
    return re.sub(r"\s+", " ", re.sub(r'[\\/:*?"<>|«»#^\[\]]', "", name)).strip()


def link(name):
    s = safe_filename(name)
    return f"[[{s}]]" if s == name else f"[[{s}|{name}]]"


def check_collisions(nodes):
    seen = {}
    for n in nodes:
        key = safe_filename(n["name"]).lower()
        if key in seen:
            raise ValueError(f"Одинаковое имя файла у «{n['name']}» ({n['type']}) и «{seen[key]}»")
        seen[key] = f"{n['name']} ({n['type']})"


def _years(n):
    a, b = (n.get("born"), n.get("died")) if n["type"] == "people" else (n.get("inception"), n.get("dissolved"))
    if not a and not b:
        return None
    return f"{a or '?'} — {b or ('н. в.' if n['type'] != 'people' else '')}".rstrip(" —")


def _rel(name, role, years):
    tail = ", ".join(x for x in (role, years) if x)
    return f"- {link(name)}" + (f" — {tail}" if tail else "")


def _mentions(pairs):
    return [f"- {link(n) if c >= MIN_LINK else n} — {c}" for n, c in pairs]


def _figure_for(org):
    """Снимок галереи — HTML: ссылка наружу на Commons и подпись «год — что на снимке»."""
    def fig(g):
        e = lambda v: html.escape(str(v), quote=True)
        year = str(g["year"]) if g.get("year") else "год неизвестен"
        return (f'<figure><a href="{e(g["source"])}" target="_blank" rel="noopener">'
                f'<img src="../{e(g["file"])}" alt="{e(org)}: {e(g["caption"])}, {e(year)}" loading="lazy"></a>'
                f'<figcaption>{e(year)} — {e(g["caption"])}. Фото: {e(g["author"])}, {e(g["license"])}</figcaption></figure>')
    return fig


def render_note(n, mentions_out, mentions_in, members):
    """members — для объединения: [(человек, роль, годы)]; у человека связи в n['memberships']."""
    fm = {"title": n["name"], "tags": [n["type"]]}
    aliases = [a for a in [n["name"] if safe_filename(n["name"]) != n["name"] else None, n.get("original"),
                           *n.get("aliases", [])] if a and a != safe_filename(n["name"])]
    if aliases:
        fm["aliases"] = list(dict.fromkeys(aliases))
    for k in ("original", "born", "died", "inception", "dissolved", "qid", "enwiki", "ruwiki"):
        if n.get(k):
            fm[k] = n[k]
    fm["reviewed"] = bool(n.get("reviewed"))

    out = ["---", yaml.safe_dump(fm, allow_unicode=True, sort_keys=False).strip(), "---", ""]
    if not n.get("reviewed"):
        out += ["> [!note] Карточка сгенерирована и не проверена человеком — возможны ошибки.", ""]
    p = n.get("photo")
    if p:
        out += [f"![[{p['file']}|300]]",
                f"*Фото: {p['author']}, {p['license']}, [источник]({p['source']})*", ""]
    head = " · ".join(x for x in (n.get("original") if n.get("original") != n["name"] else None, _years(n)) if x)
    if head:
        out += [f"**{head}**", ""]
    t = n.get("text") or {}
    if t.get("bio"):
        out += [t["bio"], ""]
    if t.get("dates"):
        out += ["## Ключевые даты", *[f"- {d}" for d in t["dates"]], ""]
    if t.get("career"):
        out += ["## Ключевые моменты", *[f"- {c}" for c in t["career"]], ""]
    if n.get("gallery"):
        out += ["## Галерея", "", '<div class="gallery">', *map(_figure_for(n["name"]), n["gallery"]), "</div>", ""]
    if n.get("memberships"):
        out += ["## Группы и объединения", *[_rel(m["org"], m.get("role"), m.get("years")) for m in n["memberships"]], ""]
    if members:
        out += ["## Участники и люди", *[_rel(*m) for m in members], ""]
    if mentions_out:
        out += ["## Рассказывает о", *_mentions(mentions_out), ""]
    if mentions_in:
        out += ["## Кто упоминает в книге", *_mentions(mentions_in), ""]
    src = [f"[{lbl}]({u})" for lbl, u in (("Википедия (en)", n.get("enwiki")), ("Википедия (ru)", n.get("ruwiki")),
           ("Wikidata", f"https://www.wikidata.org/wiki/{n['qid']}" if n.get("qid") else None)) if u]
    if src:
        out += ["---", "Источники: " + ", ".join(src), ""]
    return "\n".join(out)


N = 8  # столько слов подряд совпало с книгой — значит, скопировано


def ngrams(text, n=N):
    w = re.findall(r"\w+", text.lower())
    return {tuple(w[i:i + n]) for i in range(len(w) - n + 1)}


def lint_text(t, book_ngrams, has_wiki):
    errs = []
    bio = (t.get("bio") or "").strip()
    sentences = [x for x in re.split(r"(?<=[.!?…])\s+(?=[A-ZА-ЯЁ«])", bio) if x]
    if has_wiki and len(sentences) != 2:
        errs.append(f"bio: нужно 2 предложения, сейчас {len(sentences)}")
    if not has_wiki and not 1 <= len(sentences) <= 2:
        errs.append("bio: нужна 1–2 предложения о роли")
    if has_wiki and not 2 <= len(t.get("dates") or []) <= 5:
        errs.append("dates: нужно 2–5")
    if has_wiki and not 3 <= len(t.get("career") or []) <= 5:
        errs.append("career: нужно 3–5")
    if not has_wiki and (len(t.get("dates") or []) > 5 or len(t.get("career") or []) > 5):
        errs.append("dates/career: не больше 5")
    all_text = " ".join([bio, *(t.get("dates") or []), *(t.get("career") or [])])
    if ngrams(all_text) & book_ngrams:
        errs.append(f"совпадение с текстом книги ({N}+ слов подряд)")
    return errs


def lint_all(nodes):
    """Сверяет тексты со всей книгой (включая «Действующих лиц»); книга нужна только локально."""
    fb2 = next(Path("book").glob("*.fb2"))
    book_ng = ngrams(re.sub(r"<[^>]+>", " ", fb2.read_text(encoding="utf-8")))
    bad = 0
    for n in nodes:
        for e in lint_text(n.get("text") or {}, book_ng, has_wiki=bool(n.get("enwiki"))):
            print(f"{n['name']}: {e}")
            bad += 1
    return bad


SECTION_INTRO = {
    "people": "Все, кто говорит в книге или о ком в ней говорят.",
    "bands": "Группы, о которых рассказывают герои книги.",
    "labels": "Звукозаписывающие компании сцены.",
    "magazines": "Журналы и газеты, писавшие о сцене.",
    "clubs": "Клубы и места, где всё происходило.",
}


MAP_PAGE = """---
title: Карта сцены
---

Каждая точка — человек, группа, лейбл, журнал или клуб. Линия — участие (толстая) или упоминание в книге (тонкая).
Найдите имя в поиске, приближайте колесом или щипком, нажмите на точку, чтобы открыть карточку.
"""


def render_index(counts):
    legend = "".join(f'<li style="--dot: var(--node-{t})">{TYPES[t]} — {counts.get(t, 0)}</li>' for t in TYPES)
    return "\n".join([
        "---", "title: \"Прошу, убей меня: кто есть кто\"", "---", "",
        "Спутник к книге Легса Макнила и Джиллиан Маккейн «Прошу, убей меня!» — устной истории американского панка. "
        "Встретили имя во время чтения — найдите его через поиск: имена записаны так, как в русском издании.",
        "",
        "## [[karta|Открыть карту сцены]]",
        "",
        '<div id="scene-map" class="scene-map scene-map-preview" data-mode="preview" data-root="." '
        'data-src="./static/scenemap.js" data-data="./static/scene-map.json">'
        '<div class="scene-map-canvas" role="img" aria-label="Карта сцены: клик по точке открывает её на большой карте"></div></div>',
        "",
        "На карте вся сцена: кто с кем играл, работал и о ком рассказывал. Карту можно двигать, "
        "клик по точке открывает её на большой карте с поиском и фильтрами.",
        "",
        f'<ul class="legend">{legend}</ul>',
        "",
        "## Откуда данные",
        "- Кто о ком рассказывает — подсчёт упоминаний по тексту книги. Сайт не содержит текста книги: только имена и числа. Книгу стоит купить и прочитать.",
        "- Даты, ссылки и фото — из Wikidata и Wikimedia Commons, только под свободными лицензиями; автор указан под каждым фото.",
        "- Биографии написаны по Википедии языковой моделью (Claude) и могут содержать ошибки. Такие карточки помечены — правки приветствуются.",
        "",
    ])


def load_nodes(data=Path("data")):
    nodes = []
    for t in TYPES:
        for f in sorted((data / t).glob("*.yaml")):
            nodes.append(yaml.safe_load(f.read_text(encoding="utf-8")))
    return nodes


def build_all(nodes, mentions, content=Path("content")):
    check_collisions(nodes)
    names = {n["name"] for n in nodes}
    out_m, in_m = collections.defaultdict(list), collections.defaultdict(list)
    for s, t, c in mentions:
        if s in names and t in names:
            out_m[s].append((t, c))
            in_m[t].append((s, c))
    members = collections.defaultdict(list)
    for n in nodes:
        for m in n.get("memberships", []):
            members[m["org"]].append((n["name"], m.get("role"), m.get("years")))

    for t in TYPES:
        shutil.rmtree(content / t, ignore_errors=True)
    for n in nodes:
        f = content / n["type"] / (safe_filename(n["name"]) + ".md")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(render_note(n, out_m[n["name"]], in_m[n["name"]], members[n["name"]]), encoding="utf-8")

    (content / "karta.md").write_text(MAP_PAGE, encoding="utf-8")
    counts = collections.Counter(n["type"] for n in nodes)
    (content / "index.md").write_text(render_index(counts), encoding="utf-8")
    for t, title in TYPES.items():
        (content / t).mkdir(parents=True, exist_ok=True)
        (content / t / "index.md").write_text(f"---\ntitle: {title}\n---\n\n{SECTION_INTRO[t]}\n", encoding="utf-8")

    credits = ["# Авторы фотографий", "", "Все фото — с Wikimedia Commons под свободными лицензиями.", ""]
    credits += [f"- {n['name']}: {n['photo']['author']}, {n['photo']['license']}, {n['photo']['source']}"
                for n in nodes if n.get("photo")]
    credits += [f"- {Path(g['file']).stem}: {g['author']}, {g['license']}, {g['source']}"
                for n in nodes for g in n.get("gallery") or []]
    (content / "photos").mkdir(parents=True, exist_ok=True)
    (content / "photos" / "CREDITS.md").write_text("\n".join(credits) + "\n", encoding="utf-8")
    return len(nodes)


def main():
    if "--lint" in sys.argv:
        sys.exit(1 if lint_all(load_nodes()) else 0)
    mentions = [(r["source"], r["target"], int(r["count"]))
                for r in csv.DictReader(open("data/mentions.csv", encoding="utf-8"))]
    print("заметок:", build_all(load_nodes(), mentions))


if __name__ == "__main__":
    main()
