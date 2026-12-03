r"""Печатает выводы выполненного ноутбука: текст, таблицы и число картинок."""

import re
import sys
from pathlib import Path

import nbformat


def html_to_text(html: str) -> str:
    """Грубо превращает HTML-таблицу в читаемый текст."""
    text = html
    text = re.sub(r"</t[dh]>", " | ", text)
    text = re.sub(r"</tr>", "\n", text)
    text = re.sub(r"<img[^>]*>", "[КАРТИНКА]", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("&nbsp;", " ").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


path = Path(sys.argv[1])
nb = nbformat.read(path, as_version=4)
for index, cell in enumerate(nb.cells):
    if cell.cell_type != "code":
        continue
    chunks = []
    for out in cell.get("outputs", []):
        kind = out.get("output_type")
        if kind == "stream":
            chunks.append(out.get("text", ""))
        elif kind in {"execute_result", "display_data"}:
            data = out.get("data", {})
            if "text/plain" in data:
                chunks.append(str(data["text/plain"]))
            if "text/html" in data:
                chunks.append(html_to_text(str(data["text/html"])))
        elif kind == "error":
            chunks.append(f"[ERROR] {out.get('ename')}: {out.get('evalue')}")
    joined = "".join(chunks).strip()
    if joined:
        print(f"### cell {index}")
        print(joined[:3000])
        print()
