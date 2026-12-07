"""Галереи групп и картинки лейблов, журналов, клубов — с Wikimedia Commons.

  .venv/bin/python -I scripts/gallery.py candidates  → build/gallery/candidates.json + превью в build/gallery/preview/
  .venv/bin/python -I scripts/gallery.py apply       → по build/gallery/pick.yaml пишет gallery/photo в data/ и качает фото
"""
import html
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I не добавляет папку скрипта
from wikidata import COMMONS_API, _get, _is_free, clean_author, commons_batch, commons_extras, download, parse_commons  # noqa: E402
from build_notes import load_nodes, safe_filename  # noqa: E402
from fetch_facts import dump, photo_ext  # noqa: E402

MAX_GALLERY = 6
ERA_END = 1985  # «эпоха книги»: такие снимки идут в галерее первыми
MAX_CANDIDATES = 20
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".gif", ".svg", ".tif", ".tiff", ".webp")
OUT = Path("build/gallery")


def _text(v):
    return html.unescape(re.sub(r"<[^>]+>", " ", v or "")).strip()


def parse_year(datetime_original, title):
    """Год снимка: из даты Commons, иначе из имени файла. «1970s» → 1970."""
    for s in (_text(datetime_original), title or ""):
        m = re.search(r"(?<!\d)(1[89]\d\d|20\d\d)(?!\d)", s)
        if m:
            return int(m.group(1))
    return None


def rank(cands):
    """Сначала эпоха книги по годам, потом поздние по годам, потом без года."""
    def key(c):
        y = c["year"]
        return (0, y) if y is not None and y <= ERA_END else (1, y) if y is not None else (2, 0)
    return sorted(cands, key=key)


def _candidate(page):
    """Страница Commons (imageinfo) → кандидат или None, если брать нельзя."""
    title = page["title"].removeprefix("File:")
    if not title.lower().endswith(IMAGE_EXT):
        return None
    c = parse_commons({"query": {"pages": {"0": page}}})  # тот же фильтр, что для портретов
    if not c or not c["thumb"]:
        return None
    m = {k: v.get("value", "") for k, v in page["imageinfo"][0].get("extmetadata", {}).items()}
    return c | {"file": title, "year": parse_year(m.get("DateTimeOriginal"), title),
                "description": _text(m.get("ImageDescription"))[:300]}


def parse_category(api_response):
    return [c for p in api_response["query"]["pages"].values() if (c := _candidate(p))]


def category_files(category, width=500):  # 500 — стандартный размер миниатюр Wikimedia, нестандартные режут по лимитам
    d = json.loads(_get(COMMONS_API, {"action": "query", "generator": "categorymembers", "gcmtitle": "Category:" + category,
                                      "gcmtype": "file", "gcmlimit": 100, "prop": "imageinfo",
                                      "iiprop": "extmetadata|url", "iiurlwidth": width, "format": "json"}))
    return parse_category(d) if "query" in d else []


def candidates():
    orgs = [n for n in load_nodes() if n["type"] != "people" and n.get("qid")]
    extras = commons_extras([n["qid"] for n in orgs])
    logos = commons_batch(sorted({e["logo"] for e in extras.values() if e["logo"]}))
    out = {}
    for n in orgs:
        e = extras.get(n["qid"], {})
        cands = category_files(e["category"]) if e.get("category") else []
        if e.get("logo") and e["logo"] in logos and (c := _candidate(next(iter(logos[e["logo"]]["query"]["pages"].values())))):
            cands = [c | {"logo": True}] + [x for x in cands if x["file"] != c["file"]]
        cands = ([x for x in cands if x.get("logo")] + rank([x for x in cands if not x.get("logo")]))[:MAX_CANDIDATES]
        for i, c in enumerate(cands, 1):
            c["preview"] = str(OUT / "preview" / n["name"] / f"{i:02d}{photo_ext(c['thumb'])}")
            if not Path(c["preview"]).exists():
                try:
                    download(c["thumb"], c["preview"])
                except OSError as err:  # Commons режет частые запросы — превью пропускаем, кандидат остаётся
                    print(f"  нет превью {c['file']}: {err}")
                    c["preview"] = None
        out[n["name"]] = {"type": n["type"], "category": e.get("category"), "candidates": cands}
        print(f"{n['name']}: {len(cands)}")
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "candidates.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")


def apply(pick, cands, nodes):
    """Отобранное (pick) → gallery у групп, photo у остальных. Меняет nodes; возвращает [(url, куда скачать)]."""
    downloads = []
    for org, items in pick.items():
        by_file = {c["file"]: c for c in cands[org]["candidates"]}
        node = nodes[org]
        chosen = []
        for it in items[:MAX_GALLERY if node["type"] == "bands" else 1]:
            if it["file"] not in by_file:
                raise ValueError(f"{org}: {it['file']} нет среди кандидатов")
            chosen.append((it, by_file[it["file"]]))
        if node["type"] == "bands":
            node["gallery"] = []
            for i, (it, c) in enumerate(chosen, 1):
                file = f"photos/gallery/{safe_filename(org)} {i}{photo_ext(c['thumb'])}"
                node["gallery"].append({"file": file, "year": it.get("year"), "caption": it["caption"],
                                        "author": c["author"], "license": c["license"], "source": c["source"]})
                downloads.append((c["thumb"], f"content/{file}"))
        elif chosen:
            it, c = chosen[0]
            file = f"photos/{safe_filename(org)}{photo_ext(c['thumb'])}"
            node["photo"] = {"file": file, "author": c["author"], "license": c["license"], "source": c["source"]}
            downloads.append((c["thumb"], f"content/{file}"))
    return downloads


def apply_cli():
    import yaml
    pick = yaml.safe_load((OUT / "pick.yaml").read_text(encoding="utf-8"))
    cands = json.loads((OUT / "candidates.json").read_text(encoding="utf-8"))
    paths = {n["name"]: Path("data") / n["type"] / f"{safe_filename(n['name'])}.yaml" for n in load_nodes()}
    nodes = {org: yaml.safe_load(paths[org].read_text(encoding="utf-8")) for org in pick}
    for url, dest in apply(pick, cands, nodes):
        if not Path(dest).exists():
            download(url, dest)
    for org, node in nodes.items():
        dump(paths[org], node)
    print("обновлено:", len(nodes))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "candidates":
        candidates()
    elif cmd == "apply":
        apply_cli()
    else:
        sys.exit(__doc__)
