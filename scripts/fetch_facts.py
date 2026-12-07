"""data/wikidata.csv → data/<тип>/<Имя>.yaml (факты) + content/photos/ (только свободные фото).
Повторный запуск не трогает тексты, отметку reviewed и роли/годы в memberships.
Запуск: .venv/bin/python -I scripts/fetch_facts.py"""
import csv, json, re, sys, urllib.parse
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).parent))
from wikidata import facts_batch, commons_batch, public_date, parse_commons, download
from build_notes import safe_filename


def merge_facts(old, new):
    out = {**old, **new}
    out["text"] = old.get("text") or new.get("text")
    out["reviewed"] = old.get("reviewed", False)
    if new.get("photo") is None and old.get("photo"):  # фото, выбранное вручную (gallery.py apply), не терять
        out["photo"] = old["photo"]
    known = {m["org"]: m for m in old.get("memberships", []) if m.get("role") or m.get("years")}
    out["memberships"] = [known.get(m["org"], m) for m in new.get("memberships", [])]
    out["memberships"] += [m for m in old.get("memberships", []) if m["org"] not in {x["org"] for x in out["memberships"]}]
    out |= old.get("overrides", {})  # ручные поправки ошибок Wikidata важнее загруженного
    return out


def memberships_for(qid, facts, org_by_qid, band_parts):
    orgs = [org_by_qid[q] for q in facts["member_of"] + facts["labels"] + facts["employers"] if q in org_by_qid]
    orgs += [org_by_qid[b] for b, parts in band_parts.items() if qid in parts]
    return list(dict.fromkeys(orgs))


def photo_ext(url):
    ext = Path(urllib.parse.urlparse(url).path).suffix.lower()
    return ".jpg" if ext in ("", ".jpeg") else ext


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=1000), encoding="utf-8")


def main():
    rows = list(csv.DictReader(open("data/wikidata.csv", encoding="utf-8")))
    en = yaml.safe_load(Path("data/english_names.yaml").read_text(encoding="utf-8"))
    aliases = {p["name"]: p["aliases"] for p in json.loads(Path("build/people.json").read_text(encoding="utf-8"))}
    aliases |= {o["name"]: o["aliases"] for o in yaml.safe_load(Path("data/orgs.yaml").read_text(encoding="utf-8"))}

    entities = facts_batch([r["qid"] for r in rows if r["qid"]])
    commons = commons_batch(sorted({f["image"] for f in entities.values() if f["image"]}))
    org_by_qid = {r["qid"]: r["name"] for r in rows if r["qid"] and r["type"] != "people"}
    band_parts = {q: entities[q]["has_parts"] for q in org_by_qid}
    org_qid = {v: k for k, v in org_by_qid.items()}
    label_names = {r["name"] for r in rows if r["type"] == "labels"}

    for r in rows:
        name, typ, qid = r["name"], r["type"], r["qid"]
        f = entities.get(qid)
        node = {"name": name, "type": typ,
                "original": re.sub(r"\s*\(.*\)", "", en.get(name, "")) or (f or {}).get("original"),
                "aliases": aliases.get(name, []), "qid": qid}
        if f:
            if typ == "people":
                node |= {"born": public_date(f["born"], f["died"]), "died": f["died"]}
            else:
                node |= {"inception": (f["inception"] or "")[:4] or None, "dissolved": (f["dissolved"] or "")[:4] or None}
            node |= {"enwiki": f["enwiki"], "ruwiki": f["ruwiki"], "photo": None}
            if f["image"]:
                c = parse_commons(commons[f["image"]]) if f["image"] in commons else None
                if c and c["thumb"]:
                    file = f"photos/{safe_filename(name)}{photo_ext(c['thumb'])}"
                    if not (Path("content") / file).exists():
                        download(c["thumb"], Path("content") / file)
                    node["photo"] = {"file": file, "author": c["author"], "license": c["license"], "source": c["source"]}
        if typ == "people":
            role = lambda o: ("артист лейбла" if org_qid[o] in f["labels"] else
                              "сотрудник" if org_qid[o] in f["employers"] else None)
            node["memberships"] = [{"org": o, "role": role(o), "years": None}
                                   for o in memberships_for(qid, f, org_by_qid, band_parts)] if f else []
        elif typ == "bands" and f:  # группа → её лейблы (Ramones — Sire): на карте видно, кто где выходил
            node["memberships"] = [{"org": org_by_qid[q], "role": "лейбл", "years": None}
                                   for q in f["labels"] if q in org_by_qid and org_by_qid[q] in label_names]
        node |= {"text": {"bio": "", "dates": [], "career": []}, "reviewed": False}
        path = Path("data") / typ / (safe_filename(name) + ".yaml")
        old = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}
        dump(path, merge_facts(old, node))
    print("узлов:", len(rows), "с фото:", sum(1 for p in Path("content/photos").iterdir() if p.suffix != ".md"))


if __name__ == "__main__":
    main()
