import json, sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from wikidata import parse_entity, parse_commons, public_date

FIX = Path(__file__).parent / "fixtures"
load = lambda n: json.loads((FIX / n).read_text(encoding="utf-8"))


class TestWikidata(unittest.TestCase):
    def test_living_person_year_only(self):
        self.assertEqual(public_date("1947-04-21", None), "1947")

    def test_dead_person_full_date(self):
        self.assertEqual(public_date("1948-07-17", "2009-01-06"), "1948-07-17")

    def test_no_date(self):
        self.assertIsNone(public_date(None, None))

    def test_nonfree_photo_rejected(self):  # фикстура = реальный ответ с подменённой лицензией
        self.assertIsNone(parse_commons(load("commons_fairuse.json")))

    def test_no_author_rejected(self):
        self.assertIsNone(parse_commons(load("commons_noauthor.json")))

    def test_ccbysa_accepted(self):
        c = parse_commons(load("commons_ccbysa.json"))
        self.assertEqual(c["license"], "CC BY-SA 4.0")
        self.assertEqual(c["author"], "Derzsi Elekes Andor")
        self.assertTrue(c["source"].startswith("https://commons.wikimedia.org/wiki/File:"))
        self.assertTrue(c["thumb"].startswith("https://"))

    def test_parse_entity_ron_asheton(self):
        e = parse_entity(load("wd_ron_asheton.json"))
        self.assertEqual(e["qid"], "Q335807")
        self.assertEqual(e["original"], "Ron Asheton")
        self.assertEqual(e["born"], "1948-07-17")
        self.assertEqual(e["died"], "2009-01-06")
        self.assertTrue(e["image"].endswith(".jpg"))
        self.assertTrue(e["enwiki"].startswith("https://en.wikipedia.org/wiki/"))
        self.assertTrue(e["member_of"])


if __name__ == "__main__":
    unittest.main()


class TestBatch(unittest.TestCase):
    def test_parse_fact_rows(self):
        from wikidata import parse_fact_rows
        rows = [{"item": "http://www.wikidata.org/entity/Q1", "en": "Ron Asheton", "born": "1948-07-17T00:00:00Z",
                 "died": "2009-01-06T00:00:00Z", "image": "http://commons.wikimedia.org/wiki/Special:FilePath/A%20b.jpg",
                 "member_of": "http://www.wikidata.org/entity/Q2|http://www.wikidata.org/entity/Q3",
                 "enwiki": "https://en.wikipedia.org/wiki/Ron_Asheton"}]
        f = parse_fact_rows(rows)["Q1"]
        self.assertEqual(f["born"], "1948-07-17")
        self.assertEqual(f["image"], "A b.jpg")
        self.assertEqual(f["member_of"], ["Q2", "Q3"])
        self.assertEqual(f["labels"], [])
        self.assertIsNone(f["ruwiki"])


class TestCleanAuthor(unittest.TestCase):
    def test_email_stripped(self):
        from wikidata import clean_author
        self.assertEqual(clean_author("Michael Markos - michaelmarkos11@gmail.com", "CC BY-SA 2.0"), "Michael Markos")
        self.assertEqual(clean_author("Mark Sarfati - sarfati@osw.com https://osw.com", "CC BY 3.0"), "Mark Sarfati")

    def test_unknown_author_pd_ok_cc_rejected(self):
        from wikidata import clean_author
        self.assertEqual(clean_author("Unknown authorUnknown author", "Public domain"), "автор неизвестен")
        self.assertEqual(clean_author("No machine-readable author provided. Bot assumed.", "Public domain"), "автор неизвестен")
        self.assertIsNone(clean_author("Unknown author", "CC BY-SA 4.0"))
        self.assertEqual(clean_author("Unknown photographer; Distributed by Chrysalis Records", "Public domain"),
                         "Unknown photographer; Distributed by Chrysalis Records")
