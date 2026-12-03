r"""Выполняет ноутбуки курса и сообщает об ошибках.

Запуск:
    python .build\execute.py --all
    python .build\execute.py 00_start.ipynb 01_image_basics.ipynb
"""

import sys
import time
import traceback
from pathlib import Path

import nbformat
from nbclient import NotebookClient

ROOT = Path(r"G:\ai\dsh\edu")
NB_DIR = ROOT / "notebooks"
EXEC_DIR = ROOT / ".build" / "executed"
LOG_DIR = ROOT / ".build" / "logs"


def execute(path: Path, timeout=900):
    nb = nbformat.read(path, as_version=4)
    client = NotebookClient(
        nb,
        timeout=timeout,
        kernel_name="python3",
        resources={"metadata": {"path": str(NB_DIR)}},
        allow_errors=False,
    )
    started = time.perf_counter()
    client.execute()
    elapsed = time.perf_counter() - started

    EXEC_DIR.mkdir(parents=True, exist_ok=True)
    nbformat.write(nb, EXEC_DIR / path.name)

    stderr_cells = []
    for index, cell in enumerate(nb.cells):
        if cell.cell_type != "code":
            continue
        for out in cell.get("outputs", []):
            if out.get("output_type") == "stream" and out.get("name") == "stderr":
                stderr_cells.append((index, out.get("text", "")[:400]))
    return elapsed, len(nb.cells), stderr_cells


def main():
    args = list(sys.argv[1:])
    if not args or args[0] == "--all":
        files = sorted(NB_DIR.glob("*.ipynb"))
    else:
        files = [NB_DIR / a for a in args]

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    failures = 0
    for path in files:
        log_path = LOG_DIR / (path.stem + ".log")
        try:
            elapsed, cells, stderr_cells = execute(path)
            print(f"OK   {path.name:36s} {elapsed:6.1f}s cells={cells:3d} stderr_cells={len(stderr_cells)}")
            if stderr_cells:
                with log_path.open("w", encoding="utf-8") as fh:
                    for index, text in stderr_cells:
                        fh.write(f"--- cell {index} ---\n{text}\n\n")
        except Exception as exc:  # noqa: BLE001
            failures += 1
            print(f"FAIL {path.name:36s} {type(exc).__name__}")
            with log_path.open("w", encoding="utf-8") as fh:
                fh.write(traceback.format_exc())
    print(f"\nfailed {failures} of {len(files)}")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
