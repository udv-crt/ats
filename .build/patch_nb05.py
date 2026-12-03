"""Заменяет блок «путь без камеры» и сборку базы в уроке 5."""

from pathlib import Path

PATH = Path(r"G:\ai\dsh\edu\.build\part2.py")
FRAGMENT = Path(r"G:\ai\dsh\edu\.build\fragment_nb05.txt")

lines = PATH.read_text(encoding="utf-8").splitlines(keepends=True)
new_text = FRAGMENT.read_text(encoding="utf-8")

start, end = 211, 332          # 0-based, соответствует строкам 212..332
PATH.write_text("".join(lines[:start]) + new_text + "".join(lines[end:]), encoding="utf-8")
print("patched lines", start + 1, "..", end)
