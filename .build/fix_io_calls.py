"""Чинит вызовы read_image/save_image после автоматической замены imread/imwrite."""

import re
from pathlib import Path

BUILD = Path(r"G:\ai\dsh\edu\.build")

RULES = [
    # read_image(path), cv2.IMREAD_GRAYSCALE)  ->  read_image(path, cv2.IMREAD_GRAYSCALE)
    (re.compile(r"(read_image|save_image)\((.*)\), (cv2\.IMREAD_[A-Z_]+)\)"), r"\1(\2, \3)"),
    # save_image(target), prepare_face(crop))  ->  save_image(target, prepare_face(crop))
    (re.compile(r"(read_image|save_image)\((.*)\), (prepare_face\(crop\))\)"), r"\1(\2, \3)"),
    # read_image(path))                        ->  read_image(path)
    (re.compile(r"(read_image|save_image)\((.*)\)\)"), r"\1(\2)"),
]


for name in ("part1.py", "part1b.py", "part2.py"):
    path = BUILD / name
    text = path.read_text(encoding="utf-8")
    for pattern, replacement in RULES:
        text, count = pattern.subn(replacement, text)
        print(f"  {name}: правило {replacement} -> {count} замен")
    path.write_text(text, encoding="utf-8")
