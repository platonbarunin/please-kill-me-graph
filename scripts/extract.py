"""Из FB2 книги «Прошу, убей меня» строит:
  build/people.json  — персонажи из «Действующих лиц» (имя, псевдонимы, сколько реплик)
  build/edges.csv    — кто о ком говорит: speaker, mentioned, count, chapters
  build/quotes.json  — реплики по главам (содержит текст книги, НЕ публикуется)
Запуск: python3 -I scripts/extract.py book/<файл>.fb2
"""
import collections, csv, json, re, sys
from pathlib import Path

SKIP_SECTIONS = {"Об авторах", "Примечание авторов", "Действующие лица", "Благодарности"}
ENDINGS = r"(?:|а|я|у|ю|ом|ем|ой|ей|е|ы|и|ов|ам|ах|ым)"
STOP = {"Джонни", "Джон", "Джим", "Дэвид", "Боб", "Билли", "Стив", "Ричард", "Майкл", "Питер", "Пол",
        "Том", "Ди", "Ли", "Энди", "Дэнни", "Рон", "Скотт", "Джоуи", "Патти", "Дэйв", "Джеймс"}


def clean(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s)).strip()


def word_re(w):
    """Русское склонение: «Эштон» ловит «Эштона», «Эштону»; короткие/несклоняемые — точно."""
    w = re.escape(w)
    if len(w) <= 2 or w[-1] in "иоуэ":
        return w
    return (w[:-1] if w[-1] in "аяйь" else w) + ENDINGS


def name_re(name):
    return r"(?<![а-яёА-ЯЁ])" + r"\s+".join(word_re(p) for p in name.split()) + r"(?![а-яёА-ЯЁ])"


def parse_cast(body):
    i = body.find("Действующие лица</p>")
    sec = body[i:body.find("</section>", i)]
    people = []
    for p in re.findall(r"<p>(.*?)</p>", sec, flags=re.S)[1:]:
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
        for p in re.findall(r"<p>(.*?)</p>", sec, flags=re.S):
            m = re.match(r"\s*(?:<emphasis>)?<strong>([^<]{2,80}?):\s*</strong>(?:</emphasis>)?(.*)", p, flags=re.S)
            if m:
                speaker, p = m.group(1).strip(), m.group(2)
            if speaker:
                quotes.append({"chapter": chapter, "speaker": speaker, "text": clean(p)})
    return quotes


def build_matchers(people):
    surnames = collections.Counter(p["name"].split()[-1] for p in people if len(p["name"].split()) > 1)
    firsts = collections.Counter(p["name"].split()[0] for p in people)
    out = {}
    for p in people:
        parts = p["name"].split()
        keys = [p["name"], *p["aliases"]]
        if len(parts) > 1 and surnames[parts[-1]] == 1 and len(parts[-1]) >= 4:
            keys.append(parts[-1])
        if firsts[parts[0]] == 1 and parts[0] not in STOP and len(parts[0]) >= 4:
            keys.append(parts[0])
        out[p["name"]] = re.compile("|".join(name_re(k) for k in keys))
    return out


def resolve_speaker(s, people):
    s = re.sub(r"\s*\(.*", "", s)
    for p in people:
        if s == p["name"] or s in p["aliases"]:
            return p["name"]
    sp = s.split()
    for p in people:  # опечатки вида «Джеф/Джефф Магнум», «Ли (Блэк) Чайлдерс»
        pp = p["name"].split()
        if sp[-1][:5] == pp[-1][:5] and sp[0][:3] == pp[0][:3]:
            return p["name"]
    return s


def main(fb2):
    text = Path(fb2).read_text(encoding="utf-8")
    body = text[text.find("<body"):text.find("</body>")]  # первый body: без сносок и картинок
    people = parse_cast(body)
    quotes = parse_quotes(body)
    for q in quotes:
        q["speaker"] = resolve_speaker(q["speaker"], people)
    matchers = build_matchers(people)

    edges = collections.defaultdict(lambda: [0, set()])
    for q in quotes:
        for name, rx in matchers.items():
            if name != q["speaker"] and rx.search(q["text"]):
                e = edges[(q["speaker"], name)]
                e[0] += 1
                e[1].add(q["chapter"])

    talks = collections.Counter(q["speaker"] for q in quotes)
    cast_names = {p["name"] for p in people}
    for p in people:
        p["quotes"] = talks[p["name"]]

    out = Path("build")
    out.mkdir(exist_ok=True)
    (out / "people.json").write_text(json.dumps(people, ensure_ascii=False, indent=1), encoding="utf-8")
    (out / "quotes.json").write_text(json.dumps(quotes, ensure_ascii=False, indent=1), encoding="utf-8")
    with open(out / "edges.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["speaker", "mentioned", "count", "chapters"])
        for (a, b), (n, ch) in sorted(edges.items(), key=lambda kv: -kv[1][0]):
            w.writerow([a, b, n, " | ".join(sorted(ch))])

    print(f"персонажей: {len(people)}, реплик: {len(quotes)}, связей: {len(edges)}")
    print("говорят, но нет в «Действующих лицах»:", sorted(set(talks) - cast_names))
    print("в списке, но без реплик:", [p["name"] for p in people if not p["quotes"]])


assert re.search(name_re("Рон Эштон"), "с Роном Эштоном")
assert re.search(name_re("Игги Поп"), "у Игги Попа")
assert not re.search(name_re("Лу Рид"), "Лучше Ридли")

if __name__ == "__main__":
    main(sys.argv[1])
