import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from fetch_facts import merge_facts, memberships_for


class TestFetchFacts(unittest.TestCase):
    def test_merge_keeps_text_and_review(self):
        old = {"name": "X", "born": "1950", "text": {"bio": "Мой текст."}, "reviewed": True,
               "memberships": [{"org": "MC5", "role": "гитарист", "years": "1964–1972"}]}
        new = {"name": "X", "born": "1951", "text": {"bio": ""}, "reviewed": False,
               "memberships": [{"org": "MC5", "role": None, "years": None}, {"org": "Elektra Records", "role": None, "years": None}]}
        m = merge_facts(old, new)
        self.assertEqual(m["born"], "1951")
        self.assertEqual(m["text"]["bio"], "Мой текст.")
        self.assertTrue(m["reviewed"])
        self.assertEqual(m["memberships"][0]["role"], "гитарист")
        self.assertEqual([x["org"] for x in m["memberships"]], ["MC5", "Elektra Records"])

    def test_memberships_from_both_sides(self):
        org_by_qid = {"Q1": "The Stooges", "Q2": "Elektra Records"}
        person = {"member_of": ["Q1"], "labels": ["Q2", "Q999"], "employers": []}
        band_parts = {"Q1": ["Q50"]}  # у группы в составе Q50
        self.assertEqual(memberships_for("Q7", person, org_by_qid, band_parts), ["The Stooges", "Elektra Records"])
        self.assertEqual(memberships_for("Q50", {"member_of": [], "labels": [], "employers": []}, org_by_qid, band_parts), ["The Stooges"])


if __name__ == "__main__":
    unittest.main()


class TestKeepGalleryPicks(unittest.TestCase):
    def test_photo_from_gallery_pick_survives_refetch_without_image(self):
        old = {"photo": {"file": "photos/Elektra Records.png"}, "gallery": [{"file": "x"}]}
        m = merge_facts(old, {"photo": None})
        self.assertEqual(m["photo"], {"file": "photos/Elektra Records.png"})
        self.assertEqual(m["gallery"], [{"file": "x"}])


class TestOverrides(unittest.TestCase):
    def test_overrides_win_over_wikidata(self):
        old = {"born": "1956", "overrides": {"born": "1956", "photo": None}}
        new = {"born": "1957", "photo": {"file": "x.jpg"}}
        m = merge_facts(old, new)
        self.assertEqual(m["born"], "1956")
        self.assertIsNone(m["photo"])
        self.assertEqual(m["overrides"], {"born": "1956", "photo": None})


class TestMergeRoles(unittest.TestCase):
    def test_new_default_role_fills_empty_old(self):
        old = {"memberships": [{"org": "Sire Records", "role": None, "years": None}]}
        new = {"memberships": [{"org": "Sire Records", "role": "артист лейбла", "years": None}]}
        self.assertEqual(merge_facts(old, new)["memberships"][0]["role"], "артист лейбла")


class TestPhotoExt(unittest.TestCase):
    def test_ext_from_thumb_url(self):
        from fetch_facts import photo_ext
        self.assertEqual(photo_ext("https://u/thumb/a/ab/X.png/500px-X.png?utm=1"), ".png")
        self.assertEqual(photo_ext("https://u/thumb/a/ab/X.JPG/500px-X.JPG"), ".jpg")
        self.assertEqual(photo_ext("https://u/thumb/a/ab/X.tif/500px-X.tif.jpg"), ".jpg")
