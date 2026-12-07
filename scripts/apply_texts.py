"""Переносит пачку текстов (YAML: имя → {bio, dates, career, roles}) в data/<тип>/<Имя>.yaml.
roles: {объединение: "роль, годы"} — дополняет memberships (добавляет, если связи не было).
Запуск: .venv/bin/python -I scripts/apply_texts.py build/texts_1.yaml"""
import sys
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).parent))
from build_notes import load_nodes, safe_filename
from fetch_facts import dump


def apply(batch, nodes):
    by_name = {n["name"]: n for n in nodes}
    missing = [k for k in batch if k not in by_name]
    if missing:
        raise KeyError(f"нет таких узлов: {missing}")
    for name, t in batch.items():
        n = by_name[name]
        n["text"] = {"bio": t.get("bio", ""), "dates": t.get("dates", []), "career": t.get("career", [])}
        for org, role in (t.get("roles") or {}).items():
            if org not in by_name:
                raise KeyError(f"{name}: нет объединения {org}")
            m = next((m for m in n.setdefault("memberships", []) if m["org"] == org), None)
            if not m:
                m = {"org": org, "role": None, "years": None}
                n["memberships"].append(m)
            m["role"], _, years = role.partition(", ")
            m["years"] = years or None
    return [by_name[k] for k in batch]


if __name__ == "__main__":
    batch = yaml.safe_load(Path(sys.argv[1]).read_text(encoding="utf-8"))
    for n in apply(batch, load_nodes()):
        dump(Path("data") / n["type"] / (safe_filename(n["name"]) + ".yaml"), n)
    print("обновлено:", len(batch))
