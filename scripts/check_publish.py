"""Проверка перед публикацией: книга, рабочие файлы и личная почта не должны попасть на GitHub.

Запуск: python3 scripts/check_publish.py  (код выхода 1 — публиковать нельзя)
"""
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # -I не добавляет папку скрипта
from build_notes import safe_filename  # noqa: E402

FORBIDDEN = re.compile(r"^book/|^build/|\.(fb2|epub|pdf|mobi)$|quotes\.json$")
ALLOWED = re.compile(r"^tests/fixtures/mini\.fb2$")  # синтетический fb2 для тестов


def git(*args):
    return subprocess.run(["git", "-c", "core.quotepath=off", *args], capture_output=True, text=True, check=True).stdout.splitlines()


def problems(files, emails, credits_text):
    out = [f"файл нельзя публиковать: {f}" for f in files if FORBIDDEN.search(f) and not ALLOWED.search(f)]
    out += [f"адрес в истории коммитов не noreply: {e}" for e in sorted(set(emails)) if "noreply" not in e]
    credited = {safe_filename(n) for n in re.findall(r"^- (.+?): ", credits_text, re.M)}
    for f in files:
        p = Path(f)
        if f.startswith("content/photos/") and p.name != "CREDITS.md" and p.stem not in credited:
            out.append(f"нет автора фото в CREDITS.md: {f}")
    return out


def main():
    root = git("rev-parse", "--show-toplevel")[0]
    files = git("-C", root, "ls-files")
    emails = git("-C", root, "log", "--format=%ae%n%ce")
    credits = (Path(root) / "content/photos/CREDITS.md").read_text(encoding="utf-8")
    found = problems(files, emails, credits)
    for p in found:
        print("ОШИБКА:", p)
    print("OK: можно публиковать" if not found else f"Найдено проблем: {len(found)}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
