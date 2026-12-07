"""Книга (FB2) → люди, реплики, кандидаты в объединения, счётчики упоминаний.

  build/people.json, build/quotes.json, build/org_candidates.csv — производные с текстом книги, НЕ публикуются
  data/mentions.csv — source,target,count — только счётчики, публикуется

Запуск: .venv/bin/python -I scripts/extract.py book/<файл>.fb2 [--orgs data/orgs.yaml]
"""
import collections, csv, json, re, sys
from pathlib import Path

SKIP_SECTIONS = {"Об авторах", "Примечание авторов", "Действующие лица", "Благодарности"}
ENDINGS = r"(?:|а|я|у|ю|ом|ем|ой|ей|е|ы|и|ов|ам|ами|ах|ым)"
# Слишком частые имена: по ним одним нельзя понять, о ком речь
STOP = {"Джонни", "Джон", "Джим", "Дэвид", "Боб", "Билли", "Стив", "Ричард", "Майкл", "Питер", "Пол",
        "Том", "Ди", "Ли", "Элвис", "Энди", "Дэнни", "Рон", "Скотт", "Джоуи", "Патти", "Дэйв", "Джеймс"}
LATIN = re.compile(r"(?<![\w-])(?:The\s+)?[A-Z][A-Za-z0-9'&.]*(?:\s+(?:[A-Z0-9][A-Za-z0-9'&.]*|of|the|and|from|in|on))*(?![\w-])")
CLUB = re.compile(r"(?:клуб\w*|бар\w*|в|у|из|на)\s+«([А-ЯЁ][^»]{1,30})»")  # латиницу уже ловит LATIN


def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()


def word_re(w):
    """Русское склонение: «Эштон» ловит «Эштона», «Эштону»; короткие/несклоняемые — точно."""
    w = re.escape(w)
    if len(w) <= 2 or w[-1] in "иоуэ" or w.isascii():
        return w
    return (w[:-1] if w[-1] in "аяйь" else w) + ENDINGS


def name_re(name):
    return r"(?<!\w)" + r"\s+".join(word_re(p) for p in name.split()) + r"(?!\w)"


def load_body(fb2):
    text = Path(fb2).read_text(encoding="utf-8")
    return text[text.find("<body"):text.find("</body>")]  # первый body: без сносок и картинок


def parse_cast(body):
    i = body.find("Действующие лица</p>")
    sec = body[i:body.find("</section>", i)]
    people = []
    for p in re.findall(r"<p>(.*?)</p>", sec, flags=re.S):
        head = clean(p).split(":", 1)[0]
        m = re.match(r"(.+?)\s*\((?:он|она|они)? ?(?:же|бывший|бывшая) (.+?)\)?$", head)
        name, aliases = (m.group(1), [a.strip() for a in m.group(2).split(",")]) if m else (head.strip(), [])
        people.append({"name": name, "aliases": aliases})
    return people


def parse_quotes(body):
    quotes, chapter, speaker = [], None, None
    for sec in re.split(r"(?=<section>)", body):
        t = re.search(r"<title>(.*?)</title>", sec, flags=re.S)
        if t:
            chapter, speaker = clean(t.group(1)), None
        if chapter is None or chapter in SKIP_SECTIONS:
            continue
        for p in re.findall(r"<p>(.*?)</p>", sec[t.end() if t else 0:], flags=re.S):
            m = re.match(r"\s*(?:<emphasis>)?<strong>([^<]{2,80}?):\s*</strong>(?:</emphasis>)?(.*)", p, flags=re.S)
            if m:
                speaker, p = m.group(1).strip(), m.group(2)
            if speaker:
                quotes.append({"chapter": chapter, "speaker": speaker, "text": clean(p)})
    return quotes


def is_person(speaker):
    return not (speaker.startswith("«") or re.search(r"\b\d{4}\b", speaker))


# Говорящий подписан иначе, чем в «Действующих лицах»
SPEAKER_ALIASES = {"Боб Куин": "Роберт Куин"}


def resolve_speaker(s, people):
    s = re.sub(r"\s*\(.*", "", s)
    s = SPEAKER_ALIASES.get(s, s)
    for p in people:
        if s == p["name"] or s in p["aliases"]:
            return p["name"]
    sp = s.split()
    for p in people:  # опечатки вида «Джеф/Джефф Магнум», «Ли (Блэк) Чайлдерс»
        pp = p["name"].split()
        if (sp[-1][:5] == pp[-1][:5] and sp[0][:3] == pp[0][:3]) or (sp[0] == pp[0] and sp[-1][:3] == pp[-1][:3]):
            return p["name"]
    return s


def build_nodes(cast, quotes, extra=()):
    """Каст + говорящие, которых нет в касте (без газетных вырезок) + extra: упоминаемые, но не говорящие.
    Имена говорящих нормализуются на месте."""
    nodes = [dict(p) for p in cast]
    known = {p["name"] for p in nodes}
    for q in quotes:
        q["speaker"] = resolve_speaker(q["speaker"], cast)
        if is_person(q["speaker"]) and q["speaker"] not in known:
            known.add(q["speaker"])
            nodes.append({"name": q["speaker"], "aliases": []})
    for p in extra:
        if p["name"] not in known:
            known.add(p["name"])
            nodes.append({"name": p["name"], "aliases": p.get("aliases", []), "extra": True})
    return nodes


def org_candidates(quotes):
    c = collections.Counter()
    for q in quotes:
        c.update(m.group(0).rstrip(".") for m in LATIN.finditer(q["text"]))
        c.update(m.group(1) for m in CLUB.finditer(q["text"]))
    return c


def build_matchers(nodes):
    people = [n for n in nodes if "type" not in n]
    surnames = collections.Counter(p["name"].split()[-1] for p in people if len(p["name"].split()) > 1)
    # упоминаемые-не-говорящие (extra) не претендуют на голое имя и не делают его неоднозначным
    firsts = collections.Counter(p["name"].split()[0] for p in people if not p.get("extra"))
    out = {}
    for n in nodes:
        keys = [n["name"], *n.get("aliases", [])]
        parts = n["name"].split()
        if "type" not in n:
            if len(parts) > 1 and surnames[parts[-1]] == 1 and len(parts[-1]) >= 4:
                keys.append(parts[-1])
            if not n.get("extra") and firsts[parts[0]] == 1 and parts[0] not in STOP and len(parts[0]) >= 4:
                keys.append(parts[0])
        out[n["name"]] = re.compile("|".join(name_re(k) for k in keys))
    return out


def count_mentions(quotes, nodes):
    """(говорящий, упомянутый) → число реплик-абзацев с упоминанием."""
    matchers = build_matchers(nodes)
    m = collections.Counter()
    for q in quotes:
        if not is_person(q["speaker"]):
            continue
        for name, rx in matchers.items():
            if name != q["speaker"] and rx.search(q["text"]):
                m[(q["speaker"], name)] += 1
    return m


def main(argv):
    fb2 = argv[0]
    orgs = []
    if "--orgs" in argv:
        import yaml
        orgs = yaml.safe_load(Path(argv[argv.index("--orgs") + 1]).read_text(encoding="utf-8"))
    body = load_body(fb2)
    cast, quotes = parse_cast(body), parse_quotes(body)
    extra_path = Path("data/extra_people.yaml")
    extra = []
    if extra_path.exists():
        import yaml
        extra = yaml.safe_load(extra_path.read_text(encoding="utf-8"))
    people = build_nodes(cast, quotes, extra)
    mentions = count_mentions(quotes, people + orgs)

    excl = Path("data/mention_exclude.csv")
    if excl.exists():
        for r in csv.DictReader(excl.open(encoding="utf-8")):
            mentions.pop((r["source"], r["target"]), None)

    talks = collections.Counter(q["speaker"] for q in quotes)
    for p in people:
        p["quotes"] = talks[p["name"]]

    Path("build").mkdir(exist_ok=True)
    Path("data").mkdir(exist_ok=True)
    Path("build/people.json").write_text(json.dumps(people, ensure_ascii=False, indent=1), encoding="utf-8")
    Path("build/quotes.json").write_text(json.dumps(quotes, ensure_ascii=False, indent=1), encoding="utf-8")
    with open("build/org_candidates.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["name", "count"])
        w.writerows(org_candidates(quotes).most_common())
    with open("data/mentions.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["source", "target", "count"])
        w.writerows((s, t, n) for (s, t), n in sorted(mentions.items(), key=lambda kv: (-kv[1], kv[0])))

    print(f"людей: {len(people)}, объединений: {len(orgs)}, реплик: {len(quotes)}, связей: {len(mentions)}")
    print("говорят, но нет в касте:", sorted({p["name"] for p in people} - {c["name"] for c in cast}))


if __name__ == "__main__":
    main(sys.argv[1:])
