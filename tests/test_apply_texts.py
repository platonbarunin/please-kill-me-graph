import sys, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from apply_texts import apply


class TestApply(unittest.TestCase):
    def test_roles_split_and_added(self):
        nodes = [{"name": "Рон Эштон", "type": "people", "memberships": []}, {"name": "The Stooges", "type": "bands"}]
        n = apply({"Рон Эштон": {"bio": "А. Б.", "roles": {"The Stooges": "гитарист, 1967–1974"}}}, nodes)[0]
        self.assertEqual(n["memberships"], [{"org": "The Stooges", "role": "гитарист", "years": "1967–1974"}])
        self.assertEqual(n["text"]["bio"], "А. Б.")

    def test_unknown_name_fails(self):
        with self.assertRaises(KeyError):
            apply({"Нет Такого": {}}, [])


if __name__ == "__main__":
    unittest.main()
