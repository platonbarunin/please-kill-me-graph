import re, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from extract import (name_re, parse_cast, parse_quotes, is_person, build_nodes,
                     org_candidates, count_mentions, load_body, resolve_speaker)

BODY = load_body(Path(__file__).parent / "fixtures" / "mini.fb2")
CAST = parse_cast(BODY)
QUOTES = parse_quotes(BODY)


class TestExtract(unittest.TestCase):
    def test_declension(self):
        self.assertTrue(re.search(name_re("Рон Эштон"), "с Роном Эштоном"))
        self.assertTrue(re.search(name_re("Игги Поп"), "у Игги Попа"))
        self.assertFalse(re.search(name_re("Лу Рид"), "Лучше Ридли"))

    def test_cast_aliases(self):
        self.assertIn({"name": "Игги Поп", "aliases": ["Джеймс Остерберг"]}, CAST)

    def test_first_cast_entry_kept(self):
        self.assertEqual(CAST[0]["name"], "Рон Эштон")

    def test_speaker_typo_resolved(self):
        cast = [{"name": "Джеймс Грауэрхольц", "aliases": []}]
        self.assertEqual(resolve_speaker("Джеймс Граэурхольц", cast), "Джеймс Грауэрхольц")

    def test_newspaper_is_not_person(self):
        self.assertFalse(is_person("«Нью-Йорк пост», 13 октября 1978 года"))
        self.assertTrue(is_person("Ди Ди Рамон"))

    def test_speaker_outside_cast_is_mentionable(self):
        names = [n["name"] for n in build_nodes(CAST, QUOTES)]
        self.assertIn("Стерлинг Моррисон", names)
        self.assertNotIn("«Нью-Йорк пост», 13 октября 1978 года", names)

    def test_org_mentions_counted(self):
        m = count_mentions(QUOTES, [{"name": "Stooges", "aliases": ["The Stooges"]}])
        self.assertEqual(m[("Рон Эштон", "Stooges")], 2)

    def test_person_mentions_skip_self_and_newspapers(self):
        m = count_mentions(QUOTES, build_nodes(CAST, QUOTES))
        self.assertEqual(m[("Стерлинг Моррисон", "Рон Эштон")], 1)
        self.assertNotIn(("Рон Эштон", "Рон Эштон"), m)
        self.assertFalse(any(s.startswith("«") for s, _ in m))

    def test_org_candidates_finds_latin_and_clubs(self):
        c = org_candidates(QUOTES)
        self.assertIn("MC5", c)
        self.assertIn("CBGB", c)
        self.assertIn("Stooges", c)


if __name__ == "__main__":
    unittest.main()


class TestExtraPeople(unittest.TestCase):
    def test_extra_people_added_once(self):
        from extract import build_nodes
        cast = [{"name": "Рон Эштон", "aliases": []}]
        nodes = build_nodes(cast, [], extra=[{"name": "Джон Ландау", "aliases": []}, {"name": "Рон Эштон", "aliases": []}])
        self.assertEqual([n["name"] for n in nodes], ["Рон Эштон", "Джон Ландау"])

    def test_extra_person_does_not_take_or_block_first_name(self):
        from extract import build_matchers
        m = build_matchers([{"name": "Джерри Нолан", "aliases": []},
                            {"name": "Джерри Векслер", "aliases": [], "extra": True}])
        self.assertTrue(m["Джерри Нолан"].search("и тут Джерри сказал"))
        self.assertFalse(m["Джерри Векслер"].search("и тут Джерри сказал"))
