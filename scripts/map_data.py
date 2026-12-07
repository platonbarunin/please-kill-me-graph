"""Данные для «Карты сцены».

Запуск:
  .venv/bin/python -I scripts/map_data.py export  → build/map/graph.json (вход для npm run map:layout)
  .venv/bin/python -I scripts/map_data.py site    → quartz/static/scene-map.json + content/karta-preview.svg
"""
import collections
import csv
import json
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I не добавляет папку скрипта
from build_notes import load_nodes, safe_filename  # noqa: E402

LAYOUT = Path("data/map_layout.json")
# те же цвета, что --node-* в светлой теме (custom.scss)
COLORS = {"people": "#6b6b66", "bands": "#b0005a", "labels": "#1f5bd6", "magazines": "#b36b00", "clubs": "#1e7f46"}


def build_graph(nodes, mentions):
    names = {n["name"] for n in nodes}
    edges, weight = [], collections.Counter()
    for n in nodes:
        for m in n.get("memberships") or []:
            if m["org"] in names:
                edges.append({"s": n["name"], "t": m["org"], "kind": "member", "w": 0})
    for s, t, c in mentions:
        if s in names and t in names and s != t:
            weight[tuple(sorted((s, t)))] += c
    edges += [{"s": a, "t": b, "kind": "mention", "w": w} for (a, b), w in sorted(weight.items())]
    degree = collections.Counter()
    for e in edges:
        degree[e["s"]] += 1
        degree[e["t"]] += 1
    return {"nodes": [{"id": n["name"], "type": n["type"], "aliases": n.get("aliases") or [],
                       "url": f"{n['type']}/{safe_filename(n['name']).replace(' ', '-')}",
                       "size": degree[n["name"]]} for n in nodes],
            "edges": edges}


def place(graph, layout):
    """Координаты из раскладки; новые узлы — в центр масс соседей; одинокие — по кругу за краем карты."""
    ids = [n["id"] for n in graph["nodes"]]
    pos = {i: tuple(layout[i]) for i in ids if i in layout}
    nbrs = collections.defaultdict(set)
    for e in graph["edges"]:
        nbrs[e["s"]].add(e["t"])
        nbrs[e["t"]].add(e["s"])
    todo = [i for i in ids if i not in pos]
    while True:  # узел может стать размещаемым, когда разместили его соседа
        placed = {}
        for i in todo:
            known = [pos[j] for j in nbrs[i] if j in pos]
            if known:
                placed[i] = (sum(p[0] for p in known) / len(known), sum(p[1] for p in known) / len(known))
        if not placed:
            break
        pos |= placed
        todo = [i for i in todo if i not in placed]
    r = 1.1 * max([max(abs(x), abs(y)) for x, y in pos.values()] or [1]) or 1
    for k, i in enumerate(todo):
        a = 2 * math.pi * k / len(todo)
        pos[i] = (round(r * math.cos(a), 1), round(r * math.sin(a), 1))
    return {"nodes": [n | {"x": pos[n["id"]][0], "y": pos[n["id"]][1]} for n in graph["nodes"]],
            "edges": graph["edges"]}


def preview_svg(graph, width=800):
    xs = [n["x"] for n in graph["nodes"]]
    ys = [n["y"] for n in graph["nodes"]]
    pad = 20
    k = (width - 2 * pad) / max(max(xs) - min(xs), max(ys) - min(ys), 1e-9)
    height = round((max(ys) - min(ys)) * k + 2 * pad)
    p = {n["id"]: (round((n["x"] - min(xs)) * k + pad, 1), round((max(ys) - n["y"]) * k + pad, 1)) for n in graph["nodes"]}
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="Карта сцены: превью">']
    out += [f'<line x1="{p[e["s"]][0]}" y1="{p[e["s"]][1]}" x2="{p[e["t"]][0]}" y2="{p[e["t"]][1]}" stroke="#8a8a85" stroke-opacity="0.35"/>'
            for e in graph["edges"] if e["kind"] == "member"]
    out += [f'<circle cx="{p[n["id"]][0]}" cy="{p[n["id"]][1]}" r="{round(2 + math.sqrt(n["size"]), 1)}" fill="{COLORS[n["type"]]}"/>'
            for n in graph["nodes"]]
    return "\n".join(out + ["</svg>"]) + "\n"


def main(cmd):
    mentions = [(r["source"], r["target"], int(r["count"]))
                for r in csv.DictReader(open("data/mentions.csv", encoding="utf-8"))]
    graph = build_graph(load_nodes(), mentions)
    if cmd == "export":
        Path("build/map").mkdir(parents=True, exist_ok=True)
        Path("build/map/graph.json").write_text(json.dumps(graph, ensure_ascii=False), encoding="utf-8")
        print("узлов:", len(graph["nodes"]), "рёбер:", len(graph["edges"]))
    elif cmd == "site":
        layout = json.loads(LAYOUT.read_text(encoding="utf-8")) if LAYOUT.exists() else {}
        g = place(graph, layout)
        Path("quartz/static").mkdir(parents=True, exist_ok=True)
        Path("quartz/static/scene-map.json").write_text(json.dumps(g, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        Path("content/karta-preview.svg").write_text(preview_svg(g), encoding="utf-8")
        print("узлов:", len(g["nodes"]), "без координат в раскладке:", sum(1 for n in g["nodes"] if n["id"] not in layout))
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
