import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from check_publish import problems

CREDITS = "# Авторы\n\n- Рон Эштон: Автор, CC BY-SA 4.0, https://x\n"


class TestCheckPublish(unittest.TestCase):
    def test_clean_repo_passes(self):
        files = ["README.md", "tests/fixtures/mini.fb2", "content/photos/Рон Эштон.jpg", "content/photos/CREDITS.md"]
        self.assertEqual(problems(files, ["1+x@users.noreply.github.com", "noreply@anthropic.com"], CREDITS), [])

    def test_book_build_quotes_rejected(self):
        found = problems(["book/x.fb2", "build/quotes.json", "a.epub"], [], CREDITS)
        self.assertEqual(len(found), 3)

    def test_private_email_rejected(self):
        self.assertTrue(problems([], ["me@gmail.com"], CREDITS))

    def test_credit_name_with_guillemets_matches_safe_filename(self):
        self.assertEqual(problems(["content/photos/Фред Соник Смит.jpg"], [], "- Фред «Соник» Смит: A, PD, https://x\n"), [])

    def test_photo_without_credit_rejected(self):
        self.assertTrue(problems(["content/photos/Игги Поп.jpg"], [], CREDITS))


class TestCheckPublishStrict(unittest.TestCase):
    def test_only_mini_fixture_allowed(self):
        self.assertTrue(problems(["tests/fixtures/real.fb2"], [], CREDITS))


class TestGalleryCredits(unittest.TestCase):
    def test_gallery_photo_without_credit_rejected(self):
        self.assertTrue(problems(["content/photos/gallery/The Stooges 1.jpg"], [], CREDITS))

    def test_gallery_photo_with_credit_ok(self):
        self.assertEqual(problems(["content/photos/gallery/The Stooges 1.jpg"], [], "- The Stooges 1: A, PD, https://x\n"), [])
