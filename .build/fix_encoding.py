"""Восстанавливает текст файлов, испорченный двойной перекодировкой UTF-8 -> cp1251."""

import sys
from pathlib import Path

for name in sys.argv[1:]:
    path = Path(name)
    text = path.read_text(encoding="utf-8-sig")
    try:
        fixed = text.encode("cp1251").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError) as exc:
        print(f"SKIP {path.name}: {exc}")
        continue
    path.write_text(fixed, encoding="utf-8")
    print(f"FIXED {path.name}: {len(text)} -> {len(fixed)} символов")
