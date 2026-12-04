r"""
Прогоняет все ноутбуки курса построчно, без Jupyter.

Зачем: проверить, что после правок ни один урок не «сломался», и что все
числа в курсе по-прежнему воспроизводятся. Запускать из папки курса:

    .\.venv\Scripts\python.exe tools\check_notebooks.py

Можно указать конкретные файлы:

    .\.venv\Scripts\python.exe tools\check_notebooks.py 10_el_power.ipynb

Ограничения: ячейки выполняются в одном пространстве имён и без вывода
картинок — проверяется только то, что код выполняется без ошибок.
"""

from pathlib import Path
import json
import sys
import traceback

ROOT = Path(__file__).resolve().parent.parent
NOTEBOOKS = ROOT / "notebooks"

# В ноутбуках есть стрелки и другие символы, которых нет в cp1251.
# Если вывод перенаправлен в файл, Windows подставляет кодировку консоли и
# печать падает. Поэтому принудительно переводим вывод в UTF-8.
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def run_notebook(path: Path) -> tuple:
    """Выполняет все кодовые ячейки ноутбука. Возвращает (успех, число ячеек)."""
    notebook = json.loads(path.read_text(encoding="utf-8"))
    namespace = {"__name__": "__main__"}
    count = 0

    for index, cell in enumerate(notebook["cells"]):
        if cell["cell_type"] != "code":
            continue
        count += 1
        source = "".join(cell["source"])
        try:
            exec(compile(source, f"{path.name}[{index}]", "exec"), namespace)
        except Exception:
            print(f"\n!!! {path.name}: ячейка {index} упала")
            traceback.print_exc()
            return False, count

    return True, count


def main() -> int:
    names = sys.argv[1:]
    if names:
        paths = [NOTEBOOKS / name for name in names]
    else:
        paths = sorted(NOTEBOOKS.glob("*.ipynb"))

    if not paths:
        print("в папке notebooks нет ни одного ноутбука")
        return 1

    failures = 0
    for path in paths:
        if not path.exists():
            print(f"FAIL {path.name}: файл не найден")
            failures += 1
            continue
        ok, count = run_notebook(path)
        if not ok:
            failures += 1
        print(f"{'OK  ' if ok else 'FAIL'} {path.name}: {count} кодовых ячеек")

    print()
    if failures:
        print(f"Упавших ноутбуков: {failures} из {len(paths)}")
        return 1

    print(f"Все ноутбуки выполнились без ошибок: {len(paths)} шт.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
