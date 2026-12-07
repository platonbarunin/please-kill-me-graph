"""Тонкий клиент Wikidata и Wikimedia Commons: поиск, факты, свободные фото."""
import html, json, re, time, urllib.error, urllib.parse, urllib.request
from pathlib import Path

UA = "please-kill-me-graph/0.1 (open-source hobby project)"
WD_API = "https://www.wikidata.org/w/api.php"
COMMONS_API = "https://commons.wikimedia.org/w/api.php"


def _get(url, params=None):
    if params:
        url += "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(6):
        time.sleep(1)  # вежливость к API
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 503) or attempt == 5:
                raise
            time.sleep(int(e.headers.get("Retry-After") or 0) or 10 * 2 ** attempt)


def search(name, lang="ru"):
    d = json.loads(_get(WD_API, {"action": "wbsearchentities", "search": name, "language": lang,
                                 "uselang": "en", "format": "json", "limit": 5}))
    return [{"qid": x["id"], "label": x.get("label", ""), "description": x.get("description", "")}
            for x in d.get("search", [])]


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


def parse_commons(api_response):
    """Ответ Commons imageinfo → {author, license, source, thumb} или None, если фото брать нельзя."""
    page = next(iter(api_response["query"]["pages"].values()))
    ii = page.get("imageinfo", [{}])[0]
    m = {k: v.get("value", "") for k, v in ii.get("extmetadata", {}).items()}
    author = html.unescape(re.sub(r"<[^>]+>", "", m.get("Artist", ""))).strip()
    short = m.get("LicenseShortName", "")
    if not author or not _is_free(m.get("License"), short):
        return None
    return {"author": author, "license": short, "source": ii.get("descriptionurl")
            or "https://commons.wikimedia.org/wiki/" + urllib.parse.quote(page["title"].replace(" ", "_")),
            "thumb": ii.get("thumburl")}


def commons_meta(filename, width=400):
    return json.loads(_get(COMMONS_API, {"action": "query", "titles": "File:" + filename, "prop": "imageinfo",
                                         "iiprop": "extmetadata|url", "iiurlwidth": width, "format": "json"}))


def download(url, dest):
    Path(dest).parent.mkdir(parents=True, exist_ok=True)
    Path(dest).write_bytes(_get(url))
