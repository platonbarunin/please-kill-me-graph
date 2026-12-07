import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from gallery import parse_year, rank, parse_category

FIX = Path(__file__).parent / "fixtures"


class TestParseYear(unittest.TestCase):
    def test_parse_year_variants(self):
        self.assertEqual(parse_year("1977", ""), 1977)
        self.assertEqual(parse_year("circa 1977", ""), 1977)
        self.assertEqual(parse_year("c. 1977", ""), 1977)
        self.assertEqual(parse_year("1970s", ""), 1970)
        self.assertEqual(parse_year("2006-08-15 18:14:34", ""), 2006)
        self.assertEqual(parse_year("10/08/2008", ""), 2008)
        self.assertEqual(parse_year("<time>1969</time>", ""), 1969)
        self.assertIsNone(parse_year("", "Stooges2.jpg"))
        self.assertEqual(parse_year("", "File:The Stooges - Cashbox ad 1969.jpg"), 1969)

    def test_date_wins_over_title(self):
        self.assertEqual(parse_year("1973", "File:Ramones 1977.jpg"), 1973)


class TestRank(unittest.TestCase):
    def test_rank_era_first(self):
        c = [{"year": 2006}, {"year": 1969}, {"year": None}, {"year": 1977}]
        self.assertEqual([x["year"] for x in rank(c)], [1969, 1977, 2006, None])

    def test_rank_boundary_1985_is_era(self):
        self.assertEqual([x["year"] for x in rank([{"year": 1986}, {"year": 1985}])], [1985, 1986])


class TestParseCategory(unittest.TestCase):
    def setUp(self):
        self.c = parse_category(json.loads((FIX / "commons_category.json").read_text(encoding="utf-8")))
        self.by = {x["file"]: x for x in self.c}

    def test_parse_category_filters_nonfree_and_unknown_cc(self):
        self.assertNotIn("Fake fair use.jpg", self.by)
        self.assertNotIn("Fake unknown cc.jpg", self.by)
        self.assertIn("The Stooges (1969 Publicity Photo).jpg", self.by)

    def test_fields(self):
        x = self.by["The Stooges (1969 Publicity Photo).jpg"]
        self.assertEqual(x["year"], 1969)
        self.assertEqual(x["license"], "Public domain")
        self.assertTrue(x["author"])
        self.assertTrue(x["thumb"].startswith("https://"))
        self.assertTrue(x["source"].startswith("https://commons.wikimedia.org/"))
        self.assertNotIn("<", x["description"])


CANDS = {
    "The Stooges": {"type": "bands", "candidates": [
        {"file": "A 1969.jpg", "year": 1969, "author": "Elektra", "license": "Public domain", "source": "https://c/A", "thumb": "https://t/a.jpg"},
        {"file": "B.jpg", "year": None, "author": "X", "license": "CC BY 2.0", "source": "https://c/B", "thumb": "https://t/b.jpg"},
    ]},
    "Elektra Records": {"type": "labels", "candidates": [
        {"file": "Logo.svg", "year": None, "author": "E", "license": "Public domain", "source": "https://c/L", "thumb": "https://t/logo.svg.png", "logo": True},
    ]},
}


class TestApply(unittest.TestCase):
    def nodes(self):
        return {"The Stooges": {"name": "The Stooges", "type": "bands"},
                "Elektra Records": {"name": "Elektra Records", "type": "labels"}}

    def test_apply_band_gallery(self):
        from gallery import apply
        nodes = self.nodes()
        files = apply({"The Stooges": [{"file": "A 1969.jpg", "year": 1969, "caption": "рекламное фото группы"},
                                       {"file": "B.jpg", "year": None, "caption": "на сцене"}]}, CANDS, nodes)
        g = nodes["The Stooges"]["gallery"]
        self.assertEqual(len(g), 2)
        self.assertEqual(g[0], {"file": "photos/gallery/The Stooges 1.jpg", "year": 1969, "caption": "рекламное фото группы",
                                "author": "Elektra", "license": "Public domain", "source": "https://c/A"})
        self.assertEqual(files[0], ("https://t/a.jpg", "content/photos/gallery/The Stooges 1.jpg"))

    def test_apply_label_sets_photo(self):
        from gallery import apply
        nodes = self.nodes()
        apply({"Elektra Records": [{"file": "Logo.svg", "year": None, "caption": "логотип"}]}, CANDS, nodes)
        self.assertEqual(nodes["Elektra Records"]["photo"]["file"], "photos/Elektra Records.png")
        self.assertNotIn("gallery", nodes["Elektra Records"])

    def test_apply_rejects_file_not_in_candidates(self):
        from gallery import apply
        with self.assertRaisesRegex(ValueError, "Чужой.jpg"):
            apply({"The Stooges": [{"file": "Чужой.jpg", "year": 1970, "caption": "x"}]}, CANDS, self.nodes())

    def test_apply_caps_at_six(self):
        from gallery import apply
        many = {"The Stooges": {"type": "bands", "candidates": [
            {"file": f"{i}.jpg", "year": 1970, "author": "a", "license": "PD", "source": "s", "thumb": f"https://t/{i}.jpg"} for i in range(8)]}}
        nodes = self.nodes()
        apply({"The Stooges": [{"file": f"{i}.jpg", "year": 1970, "caption": "c"} for i in range(8)]}, many, nodes)
        self.assertEqual(len(nodes["The Stooges"]["gallery"]), 6)
