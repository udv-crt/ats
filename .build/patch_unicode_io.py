"""Переводит чтение/запись картинок в ноутбуках на безопасные функции.

cv2.imread/cv2.imwrite на Windows не работают с русскими буквами в пути,
поэтому во всех уроках, кроме урока 1 (где cv2.imread — предмет изучения),
используются read_image / save_image из ячейки-шапки.
"""

from pathlib import Path

BUILD = Path(r"G:\ai\dsh\edu\.build")

REPLACEMENTS = [
    ("cv2.imread(str(", "read_image("),
    ("cv2.imread(f\"", "read_image(f\""),
    ("cv2.imwrite(str(", "save_image("),
]

# в уроке 1 imread/imwrite остаются как есть: это тема урока
KEEP_PREFIX_UNTIL = {
    "part1.py": "def nb02():",
}


def patch(name: str) -> None:
    path = BUILD / name
    text = path.read_text(encoding="utf-8")
    head, sep, tail = "", "", text
    if name in KEEP_PREFIX_UNTIL:
        marker = KEEP_PREFIX_UNTIL[name]
        index = text.index(marker)
        head, tail = text[:index], text[index:]

    for old, new in REPLACEMENTS:
        tail = tail.replace(old, new)

    path.write_text(head + tail, encoding="utf-8")
    print(f"{name}: готово")


for module in ("part1.py", "part1b.py", "part2.py"):
    patch(module)
