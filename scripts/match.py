"""Кандидаты Wikidata для каждого узла → build/match_candidates.json (на разбор Claude/человеком).
Запуск: .venv/bin/python -I scripts/match.py"""
import json, re, sys
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).parent))
from wikidata import candidates_by_label


def main():
    people = json.loads(Path("build/people.json").read_text(encoding="utf-8"))
    orgs = yaml.safe_load(Path("data/orgs.yaml").read_text(encoding="utf-8"))
    en = yaml.safe_load(Path("data/english_names.yaml").read_text(encoding="utf-8"))
    nodes = [{"name": p["name"], "type": "people", "query": re.sub(r"\s*\(.*\)", "", en.get(p["name"], p["name"]))}
             for p in people]
    nodes += [{"name": o["name"], "type": o["type"], "query": o["name"]} for o in orgs]
    found = {}
    names = sorted({n["query"] for n in nodes})
    for i in range(0, len(names), 100):
        found |= candidates_by_label(names[i:i + 100])
    for n in nodes:
        n["candidates"] = found.get(n["query"], [])
    Path("build/match_candidates.json").write_text(json.dumps(nodes, ensure_ascii=False, indent=1), encoding="utf-8")
    print(len(nodes), "узлов;", sum(1 for n in nodes if not n["candidates"]), "без кандидатов")


if __name__ == "__main__":
    main()
