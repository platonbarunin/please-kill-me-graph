import math
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from map_data import build_graph, place, preview_svg

NODES = [
    {"name": "Игги Поп", "type": "people", "memberships": [{"org": "The Stooges"}]},
    {"name": "Рон Эштон", "type": "people", "memberships": [{"org": "The Stooges"}]},
    {"name": "The Stooges", "type": "bands"},
    {"name": "Max's Kansas City", "type": "clubs"},
]


class TestBuildGraph(unittest.TestCase):
    def test_mention_edges_undirected_summed(self):
        g = build_graph(NODES, [("Игги Поп", "Рон Эштон", 3), ("Рон Эштон", "Игги Поп", 2)])
        m = [e for e in g["edges"] if e["kind"] == "mention"]
        self.assertEqual(len(m), 1)
        self.assertEqual(m[0]["w"], 5)

    def test_member_edges_kept(self):
        g = build_graph(NODES, [])
        self.assertIn({"s": "Игги Поп", "t": "The Stooges", "kind": "member", "w": 0}, g["edges"])

    def test_unknown_names_in_mentions_ignored(self):
        g = build_graph(NODES, [("Игги Поп", "Кто-то", 4)])
        self.assertFalse([e for e in g["edges"] if e["kind"] == "mention"])

    def test_url_and_size(self):
        g = build_graph(NODES, [])
        n = {x["id"]: x for x in g["nodes"]}
        self.assertEqual(n["Max's Kansas City"]["url"], "clubs/Max's-Kansas-City")
        self.assertEqual(n["The Stooges"]["size"], 2)


class TestPlace(unittest.TestCase):
    def setUp(self):
        self.g = build_graph(NODES, [])

    def test_new_node_at_neighbour_centroid(self):
        out = {n["id"]: n for n in place(self.g, {"Игги Поп": [0, 0], "The Stooges": [2, 2], "Max's Kansas City": [9, 9]})["nodes"]}
        self.assertEqual((out["Рон Эштон"]["x"], out["Рон Эштон"]["y"]), (2, 2))  # единственный сосед — группа

    def test_centroid_of_two(self):
        g = build_graph(NODES, [("Рон Эштон", "Max's Kansas City", 1)])
        out = {n["id"]: n for n in place(g, {"Игги Поп": [0, 0], "The Stooges": [0, 0], "Max's Kansas City": [2, 2]})["nodes"]}
        self.assertEqual((out["Рон Эштон"]["x"], out["Рон Эштон"]["y"]), (1, 1))

    def test_isolated_node_outside_box(self):
        out = {n["id"]: n for n in place(self.g, {"Игги Поп": [0, 0], "Рон Эштон": [1, 1], "The Stooges": [2, 2]})["nodes"]}
        x, y = out["Max's Kansas City"]["x"], out["Max's Kansas City"]["y"]
        self.assertTrue(math.isfinite(x) and math.isfinite(y))
        self.assertGreater(max(abs(x), abs(y)), 2)

    def test_removed_node_dropped(self):
        out = place(self.g, {"Удалённый": [5, 5], "Игги Поп": [0, 0]})
        self.assertNotIn("Удалённый", [n["id"] for n in out["nodes"]])

    def test_empty_layout_all_finite(self):
        for n in place(self.g, {})["nodes"]:
            self.assertTrue(math.isfinite(n["x"]) and math.isfinite(n["y"]))


class TestPreview(unittest.TestCase):
    def test_preview_svg_has_no_text(self):
        g = place(build_graph(NODES, []), {"Игги Поп": [0, 0], "Рон Эштон": [1, 0], "The Stooges": [0, 1], "Max's Kansas City": [1, 1]})
        svg = preview_svg(g)
        self.assertTrue(svg.startswith("<svg"))
        self.assertNotIn("<text", svg)
        self.assertIn("<circle", svg)
