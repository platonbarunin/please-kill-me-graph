"""Тонкий клиент Wikidata и Wikimedia Commons: поиск, факты, свободные фото."""
import html, json, re, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

UA = "please-kill-me-graph/0.1 (open-source hobby project)"
WD_API = "https://www.wikidata.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"


def _get(url, params=None, post=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = urllib.parse.urlencode(post).encode() if post else None
    req = urllib.request.Request(url, data=data, headers={"User-Agent": UA, "Accept": "application/sparql-results+json"})
    for attempt in range(6):
        time.sleep(1)  # вежливость к API
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or attempt == 5:  # временные сбои Wikimedia
                raise
            time.sleep(int(e.headers.get("Retry-After") or 0) or 10 * 2 ** attempt)


def search(name, lang="ru"):
    d = json.loads(_get(WD_API, {"action": "wbsearchentities", "search": name, "language": lang,
                                 "uselang": "en", "format": "json", "limit": 5}))
    return [{"qid": x["id"], "label": x.get("label", ""), "description": x.get("description", "")}
            for x in d.get("search", [])]


def sparql(query):
    """Один запрос к Wikidata Query Service вместо сотен к API (анонимов сильно ограничивают)."""
    d = json.loads(_get("https://query.wikidata.org/sparql", post={"query": query}))
    return [{k: v["value"] for k, v in row.items()} for row in d["results"]["bindings"]]


def candidates_by_label(names):
    """Точное совпадение английского label/alias → [{name, qid, description, born, died}]."""
    values = " ".join(json.dumps(n) + "@en" for n in names)
    rows = sparql(f"""SELECT ?name ?item ?desc ?born ?died WHERE {{
      VALUES ?name {{ {values} }}
      {{ ?item rdfs:label ?name }} UNION {{ ?item skos:altLabel ?name }}
      OPTIONAL {{ ?item schema:description ?desc FILTER(lang(?desc)="en") }}
      OPTIONAL {{ ?item wdt:P569 ?born }} OPTIONAL {{ ?item wdt:P570 ?died }}
    }}""")
    out = {}
    for r in rows:
        q = r["item"].rsplit("/", 1)[1]
        out.setdefault(r["name"], {})[q] = {"qid": q, "description": r.get("desc", ""),
                                             "born": r.get("born", "")[:4], "died": r.get("died", "")[:4]}
    return {n: list(v.values()) for n, v in out.items()}


def fetch_entity(qid):
    return json.loads(_get(f"https://www.wikidata.org/wiki/Special:EntityData/{qid}.json"))["entities"][qid]


def _values(claims, prop):
    out = []
    for c in claims.get(prop, []):
        v = c.get("mainsnak", {}).get("datavalue", {}).get("value")
        if v is not None:
            out.append(v)
    return out


def _date(claims, prop):
    for v in _values(claims, prop):
        t = v["time"].lstrip("+")[:10]  # "1948-07-17"; при точности до года Wikidata даёт -00-00
        return t.replace("-00-00", "").replace("-00", "")
    return None


def parse_entity(entity):
    c, labels, links = entity.get("claims", {}), entity.get("labels", {}), entity.get("sitelinks", {})
    ids = lambda p: [v["id"] for v in _values(c, p)]
    wiki = lambda k, host: f"https://{host}/wiki/" + urllib.parse.quote(links[k]["title"].replace(" ", "_")) if k in links else None
    images = _values(c, "P18")
    return {
        "qid": entity["id"],
        "original": labels.get("en", {}).get("value") or labels.get("ru", {}).get("value"),
        "born": _date(c, "P569"),
        "died": _date(c, "P570"),
        "inception": _date(c, "P571"),
        "dissolved": _date(c, "P576"),
        "image": images[0] if images else None,
        "instance_of": ids("P31"),
        "occupations": ids("P106"),
        "member_of": ids("P463"),
        "labels": ids("P264"),
        "employers": ids("P108"),
        "has_parts": ids("P527"),
        "enwiki": wiki("enwiki", "en.wikipedia.org"),
        "ruwiki": wiki("ruwiki", "ru.wikipedia.org"),
    }


def public_date(born, died):
    """Живые люди — только год рождения (меньше личных данных)."""
    if not born:
        return None
    return born if died else born[:4]


def _is_free(lic, short):
    lic, short = (lic or "").lower(), (short or "").lower()
    return (lic in ("pd", "cc0") or lic.startswith("cc-by")
            or short.startswith(("public domain", "cc0", "cc by")))


UNKNOWN = re.compile(r"unknown author|not provided|machine-readable", re.I)


def clean_author(author, license_short):
    """Убирает e-mail из подписи; «автор неизвестен» допустим только для PD/CC0 (для CC BY автор обязателен)."""
    author = re.sub(r"\s*-?\s*\S+@\S+(\s+https?://\S+)?", "", author).strip(" -,")
    if UNKNOWN.search(author):
        return "автор неизвестен" if license_short.lower().startswith(("public domain", "cc0")) else None
    return author or None


def parse_commons(api_response):
    """Ответ Commons imageinfo → {author, license, source, thumb} или None, если фото брать нельзя."""
    page = next(iter(api_response["query"]["pages"].values()))
    ii = page.get("imageinfo", [{}])[0]
    m = {k: v.get("value", "") for k, v in ii.get("extmetadata", {}).items()}
    author = html.unescape(re.sub(r"<[^>]+>", "", m.get("Artist", ""))).strip()
    short = m.get("LicenseShortName", "")
    author = clean_author(author, short)
    if not author or not _is_free(m.get("License"), short):
        return None
    return {"author": author, "license": short, "source": ii.get("descriptionurl")
            or "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_")),
            "thumb": ii.get("thumburl")}


def commons_meta(filename, width=500):  # стандартный размер миниатюр Wikimedia
    return json.loads(_get(COMMONS_API, {"action": "query", "titles": "File:" + filename, "prop": "imageinfo",
                                         "iiprop": "extmetadata|url", "iiurlwidth": width, "format": "json"}))


def download(url, dest):
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    Path(dest).write_bytes(_get(url))


MULTI = {"instance_of": "P31", "occupations": "P106", "member_of": "P463", "labels": "P264",
         "employers": "P108", "has_parts": "P527"}


def parse_fact_rows(rows):
    """Строки SPARQL (facts_batch) → {qid: dict как у parse_entity}."""
    out = {}
    for r in rows:
        q = r["item"].rsplit("/", 1)[1]
        day = lambda k: r[k][:10].replace("-00-00", "").replace("-00", "") if r.get(k, "")[:1].isdigit() else None
        out[q] = {"qid": q, "original": r.get("en"), "born": day("born"), "died": day("died"),
                  "inception": day("inception"), "dissolved": day("dissolved"),
                  "image": urllib.parse.unquote(r["image"].rsplit("/", 1)[1]) if r.get("image") else None,
                  "enwiki": r.get("enwiki"), "ruwiki": r.get("ruwiki")}
        out[q] |= {k: [u.rsplit("/", 1)[1] for u in r.get(k, "").split("|") if u] for k in MULTI}
    return out


def facts_batch(qids):
    """Факты для многих сущностей одним запросом к Wikidata Query Service."""
    vals = " ".join("wd:" + q for q in qids)
    multi = "\n".join(f'OPTIONAL {{ SELECT ?item (GROUP_CONCAT(DISTINCT ?{k}_; separator="|") AS ?{k}) '
                      f'WHERE {{ VALUES ?item {{ {vals} }} ?item wdt:{p} ?{k}_ }} GROUP BY ?item }}'
                      for k, p in MULTI.items())
    rows = sparql(f"""SELECT ?item ?en ?born ?died ?inception ?dissolved ?image ?enwiki ?ruwiki
      {" ".join("?" + k for k in MULTI)} WHERE {{
      VALUES ?item {{ {vals} }}
      OPTIONAL {{ ?item rdfs:label ?en FILTER(lang(?en)="en") }}
      OPTIONAL {{ ?item wdt:P569 ?born }} OPTIONAL {{ ?item wdt:P570 ?died }}
      OPTIONAL {{ ?item wdt:P571 ?inception }} OPTIONAL {{ ?item wdt:P576 ?dissolved }}
      OPTIONAL {{ ?item wdt:P18 ?image }}
      OPTIONAL {{ ?enwiki schema:about ?item; schema:isPartOf <https://en.wikipedia.org/> }}
      OPTIONAL {{ ?ruwiki schema:about ?item; schema:isPartOf <https://ru.wikipedia.org/> }}
      {multi}
    }}""")
    seen, first = set(), []
    for r in rows:  # несколько дат/фото → берём первую строку на сущность
        if r["item"] not in seen:
            seen.add(r["item"])
            first.append(r)
    return parse_fact_rows(first)


def commons_batch(filenames, width=500):  # стандартный размер миниатюр Wikimedia
    """{имя файла: ответ в формате commons_meta} — по 50 файлов за запрос."""
    out = {}
    for i in range(0, len(filenames), 50):
        chunk = filenames[i:i + 50]
        d = json.loads(_get(COMMONS_API, {"action": "query", "titles": "|".join("File:" + f for f in chunk),
                                          "prop": "imageinfo", "iiprop": "extmetadata|url",
                                          "iiurlwidth": width, "format": "json"}))
        norm = {n["to"]: n["from"] for n in d["query"].get("normalized", [])}
        for pid, page in d["query"]["pages"].items():
            title = norm.get(page["title"], page["title"])
            out[title.removeprefix("File:")] = {"query": {"pages": {pid: page}}}
    return out


def commons_extras(qids):
    """{qid: {"category": категория Commons (P373) или None, "logo": файл логотипа (P154) или None}}."""
    vals = " ".join("wd:" + q for q in qids)
    rows = sparql(f"""SELECT ?item ?cat ?logo WHERE {{
      VALUES ?item {{ {vals} }}
      OPTIONAL {{ ?item wdt:P373 ?cat }} OPTIONAL {{ ?item wdt:P154 ?logo }}
    }}""")
    out = {}
    for r in rows:
        q = r["item"].rsplit("/", 1)[-1]
        logo = r.get("logo")
        out.setdefault(q, {"category": r.get("cat"),
                           "logo": urllib.parse.unquote(logo.rsplit("/", 1)[-1]).replace("_", " ") if logo else None})
    return out
