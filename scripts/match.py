"""Кандидаты Wikidata для каждого узла → build/match_candidates.json (на ручной/Claude-разбор).
Запуск: .venv/bin/python -I scripts/match.py"""
import json, re, sys
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).parent))
from wikidata import search

EN = Path("data/english_names.yaml")  # ru-имя → английское, для тех, кого не нашли по-русски


def main():
    people = json.loads(Path("build/people.json").read_text(encoding="utf-8"))
    orgs = yaml.safe_load(Path("data/orgs.yaml").read_text(encoding="utf-8"))
    en = yaml.safe_load(EN.read_text(encoding="utf-8")) if EN.exists() else {}
    out_path = Path("build/match_candidates.json")
    out = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {}
    for n in [{"name": p["name"], "type": "people"} for p in people] + orgs:
        name = n["name"]
        queries = [(re.sub(r"\s*\(.*\)", "", en[name]), "en")] if name in en else [(name, "en" if name.isascii() else "ru")]
        key = f"{name}|{queries[0][0]}"
        if key in out:
            continue  # уже искали — перезапуск дешёвый
        cands = []
        for q, lang in queries:
            cands += search(q, lang)[:3]
        out[key] = {"name": name, "type": n["type"], "query": queries[0][0], "candidates": cands}
        out_path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(out), "узлов;", sum(1 for v in out.values() if not v["candidates"]), "без кандидатов")


if __name__ == "__main__":
    main()
