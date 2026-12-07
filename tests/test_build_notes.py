import sys, unittest
from pathlib import Path
import yaml
sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
from build_notes import safe_filename, render_note, check_collisions, link


def node(**kw):
    n = {"name": "Рон Эштон", "type": "people", "original": "Ron Asheton", "aliases": [], "qid": "Q335807",
         "born": "1948-07-17", "died": "2009-01-06", "enwiki": "https://en.wikipedia.org/wiki/Ron_Asheton",
         "ruwiki": None, "photo": {"file": "photos/Рон Эштон.jpg", "author": "A. B.", "license": "CC BY-SA 4.0",
                                   "source": "https://commons.wikimedia.org/wiki/File:X.jpg"},
         "memberships": [], "text": {"bio": "Гитарист. Основал группу.", "dates": ["1967 — основал Stooges"],
                                     "career": ["Fun House (1970)"]}, "reviewed": True}
    n.update(kw)
    return n


def frontmatter(md):
    return yaml.safe_load(md.split("---\n")[1])


class TestBuildNotes(unittest.TestCase):
    def test_full_card(self):
        md = render_note(node(), [], [], [])
        self.assertEqual(frontmatter(md)["title"], "Рон Эштон")
        self.assertIn("![[photos/Рон Эштон.jpg|300]]", md)
        self.assertIn("A. B.", md)
        self.assertIn("CC BY-SA 4.0", md)
        self.assertIn("## Ключевые даты", md)
        self.assertNotIn("сгенерирован", md)

    def test_node_without_wikidata_renders(self):
        md = render_note(node(qid="", photo=None, born=None, died=None, enwiki=None,
                              text={"bio": "Роль в сцене.", "dates": [], "career": []}), [], [], [])
        self.assertIn("Роль в сцене.", md)
        self.assertNotIn("![[", md)
        self.assertNotIn("## Ключевые даты", md)

    def test_weak_mentions_not_linked(self):
        md = render_note(node(), [("Игги Поп", 5), ("Нико", 1)], [], [])
        self.assertIn("[[Игги Поп]] — 5", md)
        self.assertIn("Нико — 1", md)
        self.assertNotIn("[[Нико]]", md)

    def test_memberships_linked(self):
        md = render_note(node(memberships=[{"org": "The Stooges", "role": "гитарист", "years": "1967–1974"}]), [], [], [])
        self.assertIn("[[The Stooges]] — гитарист, 1967–1974", md)

    def test_org_members(self):
        md = render_note(node(name="The Stooges", type="bands"), [], [], [("Рон Эштон", "гитарист", "1967–1974")])
        self.assertIn("## Участники и люди", md)
        self.assertIn("[[Рон Эштон]] — гитарист, 1967–1974", md)
        self.assertEqual(frontmatter(md)["tags"], ["bands"])

    def test_name_collision_fails(self):
        with self.assertRaises(ValueError):
            check_collisions([node(name="Suicide", type="bands"), node(name="Suicide")])

    def test_unsafe_name(self):
        self.assertEqual(safe_filename("Фред «Соник» Смит"), "Фред Соник Смит")
        self.assertEqual(safe_filename("Max's Kansas City"), "Max's Kansas City")
        self.assertEqual(link("Фред «Соник» Смит"), "[[Фред Соник Смит|Фред «Соник» Смит]]")
        md = render_note(node(name="Фред «Соник» Смит"), [], [], [])
        self.assertIn("Фред «Соник» Смит", frontmatter(md)["aliases"])

    def test_unreviewed_note_at_bottom(self):
        md = render_note(node(reviewed=False), [], [], [])
        self.assertNotIn("[!note]", md)  # без плашки сверху
        self.assertTrue(md.rstrip().endswith("*Карточка собрана автоматически — возможны ошибки.*"))


if __name__ == "__main__":
    unittest.main()


class TestLint(unittest.TestCase):
    def setUp(self):
        from build_notes import lint_text, ngrams
        self.lint, self.ngrams = lint_text, ngrams

    def test_ok(self):
        t = {"bio": "Гитарист Stooges. Играл с братом Скоттом.", "dates": ["1948 — родился", "2009 — умер"],
             "career": ["a", "b", "c"]}
        self.assertEqual(self.lint(t, set(), has_wiki=True), [])

    def test_bio_must_be_two_sentences(self):
        t = {"bio": "Одно предложение.", "dates": ["1", "2"], "career": ["a", "b", "c"]}
        self.assertTrue(any("2 предложения" in e for e in self.lint(t, set(), has_wiki=True)))

    def test_list_lengths(self):
        t = {"bio": "А. Б.", "dates": ["1"], "career": ["a"] * 6}
        errs = self.lint(t, set(), has_wiki=True)
        self.assertTrue(any("dates" in e for e in errs))
        self.assertTrue(any("career" in e for e in errs))

    def test_no_wiki_role_line_only(self):
        self.assertEqual(self.lint({"bio": "Фотограф сцены.", "dates": [], "career": []}, set(), has_wiki=False), [])

    def test_copied_book_text_detected(self):
        book = self.ngrams("и вот мы сидели в подвале клуба и ждали когда начнется концерт")
        t = {"bio": "Он вспоминал: мы сидели в подвале клуба и ждали когда начнется концерт. Конец.",
             "dates": [], "career": []}
        self.assertTrue(any("книг" in e for e in self.lint(t, book, has_wiki=False)))


class TestIndex(unittest.TestCase):
    def test_index_mentions_counts_and_book(self):
        from build_notes import render_index
        md = render_index({"people": 3, "bands": 2, "labels": 0, "magazines": 1, "clubs": 1})
        self.assertIn("Люди — 3", md)
        self.assertIn("не содержит текста книги", md)
        self.assertIn('class="legend"', md)


class TestMapPages(unittest.TestCase):
    def test_index_has_map_link_and_preview(self):
        from build_notes import render_index
        md = render_index({"people": 1})
        self.assertIn("[[karta|Открыть карту сцены]]", md)
        self.assertIn('data-mode="preview"', md)  # живая карта на главной
        self.assertIn('data-data="./static/scene-map.json"', md)

    def test_map_page_written(self):
        import tempfile
        from build_notes import build_all
        with tempfile.TemporaryDirectory() as d:
            build_all([{"name": "Игги Поп", "type": "people", "text": {"bio": "", "dates": [], "career": []}}], [], content=Path(d))
            self.assertIn("title: Карта сцены", (Path(d) / "karta.md").read_text(encoding="utf-8"))


GAL = [{"file": "photos/gallery/The Stooges 1.jpg", "year": 1969, "caption": "рекламное фото", "author": "Elektra <Records>",
        "license": "Public domain", "source": "https://commons.wikimedia.org/wiki/File:A.jpg"},
       {"file": "photos/gallery/The Stooges 2.jpg", "year": None, "caption": "на сцене", "author": "X",
        "license": "CC BY 2.0", "source": "https://commons.wikimedia.org/wiki/File:B.jpg"}]


class TestGallery(unittest.TestCase):
    def note(self):
        return render_note({"name": "The Stooges", "type": "bands", "gallery": GAL, "text": {}}, [], [], [])

    def test_gallery_rendered_with_year_and_author(self):
        md = self.note()
        self.assertIn("## Галерея", md)
        self.assertIn('src="../photos/gallery/The Stooges 1.jpg"', md)
        self.assertIn('href="https://commons.wikimedia.org/wiki/File:A.jpg"', md)
        self.assertIn("1969 — рекламное фото", md)
        self.assertIn("Elektra &lt;Records&gt;", md)  # подписи из Commons экранируются
        self.assertIn('alt="The Stooges: рекламное фото, 1969"', md)

    def test_gallery_unknown_year_text(self):
        self.assertIn("год неизвестен — на сцене", self.note())

    def test_credits_include_gallery(self):
        import tempfile
        from build_notes import build_all
        with tempfile.TemporaryDirectory() as d:
            build_all([{"name": "The Stooges", "type": "bands", "gallery": GAL, "text": {}}], [], content=Path(d))
            credits = (Path(d) / "photos" / "CREDITS.md").read_text(encoding="utf-8")
            self.assertIn("- The Stooges 2: X, CC BY 2.0, https://commons.wikimedia.org/wiki/File:B.jpg", credits)
