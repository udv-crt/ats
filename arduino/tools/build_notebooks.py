r"""Собирает ноутбуки модуля из исходников ``notebooks/src/*.py``.

Почему не хранить .ipynb напрямую
---------------------------------
Ноутбук — это JSON с экранированными строками: править его руками тяжело,
а сравнивать версии почти невозможно. Поэтому текст уроков лежит в обычных
``.py``-файлах (формат «проценты», как в Jupytext), а этот скрипт собирает
из них готовые ``.ipynb``.

Разметка исходника::

    # %% [markdown]
    # ## Заголовок
    # обычный текст урока

    # %%
    print("код ячейки")

Запуск (из папки курса)::

    .\.venv\Scripts\python.exe arduino\tools\build_notebooks.py          # собрать
    .\.venv\Scripts\python.exe arduino\tools\build_notebooks.py --run    # собрать и проверить

``--run`` дополнительно выполняет каждый ноутбук целиком во временной копии
и падает, если хоть одна ячейка дала ошибку. Так проверяется, что урок
проходится с нуля на чистом окружении.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

import nbformat
from nbformat.v4 import new_code_cell, new_markdown_cell, new_notebook

ROOT = Path(__file__).resolve().parent.parent          # .../arduino
SRC = ROOT / "notebooks" / "src"
OUT = ROOT / "notebooks"

KERNEL = {
    "display_name": "Python 3.14 (курс роботов)",
    "language": "python",
    "name": "python3",
}

METADATA = {
    "kernelspec": KERNEL,
    "language_info": {"name": "python", "version": "3.14.10"},
}


def split_cells(text: str) -> list[tuple[str, str]]:
    """Делит исходник на ячейки: список ``(вид, текст)``."""
    cells: list[tuple[str, list[str]]] = []
    kind = "code"
    buf: list[str] = []

    for line in text.splitlines():
        marker = line.strip()
        if marker.startswith("# %% [markdown]") or marker == "# %% [markdown]":
            cells.append((kind, buf))
            kind, buf = "markdown", []
        elif marker == "# %%" or marker.startswith("# %% "):
            cells.append((kind, buf))
            kind, buf = "code", []
        else:
            buf.append(line)
    cells.append((kind, buf))

    result = []
    for kind, lines in cells:
        if kind == "markdown":
            cleaned = []
            for line in lines:
                if line.startswith("# "):
                    cleaned.append(line[2:])
                elif line.strip() == "#":
                    cleaned.append("")
                else:
                    cleaned.append(line)
            body = "\n".join(cleaned).strip("\n")
        else:
            body = "\n".join(lines).strip("\n")
        if body.strip():
            result.append((kind, body))
    return result


def build_one(source: Path) -> nbformat.NotebookNode:
    text = source.read_text(encoding="utf-8")
    nb = new_notebook(metadata=dict(METADATA))
    for kind, body in split_cells(text):
        if kind == "markdown":
            nb.cells.append(new_markdown_cell(body))
        else:
            nb.cells.append(new_code_cell(body))
    return nb


def build() -> list[Path]:
    OUT.mkdir(parents=True, exist_ok=True)
    built = []
    sources = sorted(SRC.glob("*.py"))
    if not sources:
        raise SystemExit(f"нет исходников в {SRC}")
    for source in sources:
        nb = build_one(source)
        target = OUT / (source.stem + ".ipynb")
        nbformat.write(nb, target)
        built.append(target)
        print(f"{source.name} -> {target.name}  ({len(nb.cells)} ячеек)")
    return built


def _patch_secure_write() -> None:
    """Обходит проверку прав на файл соединения ядра.

    Jupyter при старте ядра выставляет на файл соединения права «только
    владельцу» через WinAPI. В некоторых средах (контейнеры, песочницы,
    школьные профили) этот вызов запрещён, и ядро не стартует вовсе.
    Здесь мы просто пишем файл обычным способом — для локальной проверки
    ноутбуков этого достаточно.
    """
    import contextlib

    import jupyter_client.connect as jc_connect

    @contextlib.contextmanager
    def plain_write(filename, mode="w", **kwargs):
        with open(filename, mode, **kwargs) as handle:
            yield handle

    jc_connect.secure_write = plain_write


def run(notebooks: list[Path]) -> None:
    """Выполняет ноутбуки в копии модуля: outputs и мусор остаются в копии.

    Копия делается в ``.tools/nbrun`` — временную папку системы писать нельзя
    на школьных компьютерах, а рабочая папка курса всегда доступна.
    """
    from nbclient import NotebookClient

    _patch_secure_write()

    work = ROOT.parent / ".tools" / "nbrun"
    if work.exists():
        shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)

    # Копируем модуль целиком: в ноутбуках пути считаются от его папки.
    shutil.copytree(ROOT, work / "arduino",
                    ignore=shutil.ignore_patterns("*.ipynb_checkpoints",
                                                  "__pycache__"))

    failed = []
    for path in notebooks:
        target = work / "arduino" / "notebooks" / path.name
        print(f"выполняю {path.name} ...", flush=True)
        try:
            NotebookClient(
                nbformat.read(target, as_version=4),
                timeout=180,
                kernel_name="python3",
                resources={"metadata": {"path": str(target.parent)}},
            ).execute()
            print("  OK")
        except Exception as exc:  # noqa: BLE001
            failed.append((path.name, exc))
            print(f"  ОШИБКА: {exc}")
    if failed:
        for name, exc in failed:
            print(f"\n{name}: {exc}")
        raise SystemExit(1)


def main() -> int:
    parser = argparse.ArgumentParser(description="Сборка ноутбуков модуля Arduino")
    parser.add_argument("--run", action="store_true",
                        help="выполнить все ноутбуки и проверить, что ошибок нет")
    args = parser.parse_args()

    built = build()
    if args.run:
        run(built)
    return 0


if __name__ == "__main__":
    sys.exit(main())

