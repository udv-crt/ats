"""Общие заготовки для сборки ноутбуков курса."""

from pathlib import Path

import nbformat as nbf

OUT = Path(r"G:\ai\dsh\edu\notebooks")


def md(text):
    return nbf.v4.new_markdown_cell(text.strip("\n"))


def code(text):
    return nbf.v4.new_code_cell(text.strip("\n"))


def write_notebook(name, cells):
    OUT.mkdir(parents=True, exist_ok=True)
    nb = nbf.v4.new_notebook()
    nb.cells = cells
    nb.metadata = {
        "kernelspec": {
            "display_name": "Python 3.14 (курс роботов)",
            "language": "python",
            "name": "python3",
        },
        "language_info": {"name": "python", "version": "3.14.10"},
    }
    path = OUT / name
    with path.open("w", encoding="utf-8") as fh:
        nbf.write(nb, fh)
    print(f"  {name}: {len(cells)} ячеек")
    return path


# ---------------------------------------------------------------------------
# Общая «шапка» каждого ноутбука: импорты, поиск корня курса, показ картинок.
# Копируется в каждый ноутбук, чтобы урок можно было читать и запускать
# отдельно от остальных.
# ---------------------------------------------------------------------------

PREAMBLE = r'''
from pathlib import Path
import os
import sys

import cv2
import numpy as np
from IPython.display import display, HTML, Image as NotebookImage


def find_course_root() -> Path:
    """Ищет папку курса — ту, где рядом лежат data и notebooks."""
    here = Path.cwd().resolve()
    for folder in [here, *here.parents]:
        if (folder / "data").is_dir() and (folder / "notebooks").is_dir():
            return folder
    return here.parent if here.name == "notebooks" else here


ROOT = find_course_root()
DATA = ROOT / "data"
DEMO = DATA / "demo"

print("Корень курса :", ROOT)
print("Python       :", sys.version.split()[0])
print("OpenCV       :", cv2.__version__)
print("NumPy        :", np.__version__)
print("Окружение    :", sys.prefix)
'''

SHOW_HELPERS = r'''
import base64


def read_image(path, flags=None):
    """Читает картинку с диска, понимая русские буквы в пути.

    Обычный cv2.imread на Windows не умеет открывать файлы, если в пути есть
    кириллица: он возвращает None, как будто файла нет. Поэтому читаем файл
    средствами Python, а разбираем — средствами OpenCV.
    """
    path = Path(path)
    if not path.exists():
        return None
    data = np.fromfile(str(path), dtype=np.uint8)
    if data.size == 0:
        return None
    image = cv2.imdecode(data, cv2.IMREAD_COLOR if flags is None else flags)
    return image


def save_image(path, image):
    """Сохраняет картинку так, чтобы работали и русские буквы в пути."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    suffix = path.suffix.lower() or ".png"
    params = []
    if suffix in {".jpg", ".jpeg"}:
        params = [cv2.IMWRITE_JPEG_QUALITY, 90]
    ok, buffer = cv2.imencode(suffix, image, params)
    if not ok:
        return False
    buffer.tofile(str(path))
    return True


def _to_base64_png(image):
    """Кодирует картинку OpenCV (BGR) в base64-PNG, чтобы показать её в ноутбуке."""
    if image.ndim == 2:
        image = cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)
    ok, buffer = cv2.imencode(".png", image)
    if not ok:
        raise RuntimeError("не удалось закодировать изображение")
    return base64.b64encode(buffer.tobytes()).decode("ascii")


def show_image(image, title="", width=640):
    """Показывает одну картинку в ноутбуке с подписью."""
    source = f"data:image/png;base64,{_to_base64_png(image)}"
    caption = f"<figcaption style='font:12px sans-serif;margin-top:4px'>{title}</figcaption>" if title else ""
    display(HTML(f"<figure style='margin:0;text-align:center'><img src='{source}' width='{width}'>{caption}</figure>"))


def show_images(images, titles=None, width=260):
    """Показывает несколько картинок в один ряд (галереей)."""
    titles = titles or [""] * len(images)
    parts = []
    for image, title in zip(images, titles):
        source = f"data:image/png;base64,{_to_base64_png(image)}"
        caption = f"<figcaption style='font:12px sans-serif;margin-top:4px'>{title}</figcaption>" if title else ""
        parts.append(f"<figure style='margin:0 12px 0 0;text-align:center'><img src='{source}' width='{width}'>{caption}</figure>")
    display(HTML("<div style='display:flex;flex-wrap:wrap;align-items:flex-start'>" + "".join(parts) + "</div>"))


def show_pair(left, right, left_title="", right_title=""):
    """Показывает две картинки рядом."""
    show_images([left, right], [left_title, right_title], width=340)
'''

TEXT_HELPERS = r'''
from PIL import Image, ImageDraw, ImageFont

_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\arial.ttf",
    r"C:\Windows\Fonts\segoeui.ttf",
    r"C:\Windows\Fonts\DejaVuSans.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def _load_font(size):
    for path in _FONT_CANDIDATES:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                continue
    return None


def draw_text(image, text, position, color=(0, 255, 0), size=22):
    """Пишет текст на картинке, в том числе по-русски.

    cv2.putText умеет только латиницу, поэтому кириллицу рисуем через Pillow.
    Возвращает новое изображение, исходное не меняется.
    """
    font = _load_font(size)
    if font is None:
        return cv2.putText(image.copy(), text, (int(position[0]), int(position[1])),
                           cv2.FONT_HERSHEY_SIMPLEX, size / 30, color, 2, cv2.LINE_AA)

    rgb = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    pil = Image.fromarray(rgb)
    painter = ImageDraw.Draw(pil)
    painter.text(position, text, font=font, fill=(color[2], color[1], color[0]))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)


def draw_plate(image, text, top_left, bottom_right, color=(0, 200, 0), thickness=2, size=20):
    """Рамка вокруг объекта и подпись на цветной плашке — чтобы текст читался."""
    out = cv2.rectangle(image.copy(), tuple(map(int, top_left)), tuple(map(int, bottom_right)), color, thickness)
    x, y = int(top_left[0]), int(top_left[1])
    font = _load_font(size)
    if font is None:
        return cv2.putText(out, text, (x, max(14, y - 6)), cv2.FONT_HERSHEY_SIMPLEX, 0.6, color, 2, cv2.LINE_AA)

    rgb = cv2.cvtColor(out, cv2.COLOR_BGR2RGB)
    pil = Image.fromarray(rgb)
    painter = ImageDraw.Draw(pil)
    left, top, right, bottom = painter.textbbox((0, 0), text, font=font)
    w, h = right - left, bottom - top
    plate_top = max(0, y - h - 10)
    painter.rectangle([x, plate_top, x + w + 10, plate_top + h + 10], fill=(color[2], color[1], color[0]))
    painter.text((x + 5, plate_top + 3), text, font=font, fill=(255, 255, 255))
    return cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
'''

CAMERA_HELPERS = r'''
def open_camera(index=0):
    """Пробует открыть камеру. Возвращает cv2.VideoCapture или None.

    На Windows камера лучше открывается через DirectShow (CAP_DSHOW), но на
    части ноутбуков работает только Media Foundation (CAP_MSMF), поэтому
    пробуем по очереди.
    """
    backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, cv2.CAP_ANY] if os.name == "nt" else [cv2.CAP_ANY]
    for backend in backends:
        cap = cv2.VideoCapture(index, backend)
        if cap.isOpened():
            ok, _ = cap.read()
            if ok:
                return cap
        cap.release()
    return None
'''

TABLES = r'''
def show_table(rows, headers):
    """Аккуратная таблица в ноутбуке."""
    head = "".join(
        f"<th style='padding:6px 12px;border-bottom:2px solid #ccc;text-align:left'>{h}</th>" for h in headers
    )
    body = "".join(
        "<tr>" + "".join(f"<td style='padding:5px 12px;border-bottom:1px solid #eee'>{c}</td>" for c in row) + "</tr>"
        for row in rows
    )
    display(HTML(
        "<table style='border-collapse:collapse;font-family:sans-serif;font-size:13px'>"
        f"<thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
    ))
'''

# Всё, что нужно каждому ноутбуку: показ картинок, русский текст, таблицы.
# Вставляется одной ячейкой сразу после PREAMBLE, чтобы дальше в уроках
# встречался только прикладной код.
HELPERS = SHOW_HELPERS + TEXT_HELPERS + TABLES


# Работа с лицами: поиск, вырезание, приведение к одному виду.
# В уроке 5 эти функции разбираются по одной, а в остальных уроках
# подключаются готовыми — чтобы не повторять одно и то же в каждом ноутбуке.
FACE_TOOLS = r'''
FACE_SIZE = 100     # сторона квадратного снимка лица
MARGIN = 0.18       # поле вокруг лица, доля от его размера

face_cascade = cv2.CascadeClassifier(
    str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml")
)


def find_faces(image):
    """Находит лица на картинке. Возвращает список рамок (x, y, w, h)."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    gray = cv2.equalizeHist(gray)
    return face_cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))


def cut_face(image, box, margin=MARGIN):
    """Вырезает лицо с полем вокруг. Возвращает картинку или None."""
    x, y, w, h = [int(v) for v in box]
    mx, my = int(w * margin), int(h * margin)
    x0, y0 = max(0, x - mx), max(0, y - my)
    x1, y1 = min(image.shape[1], x + w + mx), min(image.shape[0], y + h + my)
    if x1 - x0 < 10 or y1 - y0 < 10:
        return None
    return image[y0:y1, x0:x1]


def prepare_face(crop, size=FACE_SIZE):
    """Приводит вырезанное лицо к одному виду: серое, нужный размер, яркость."""
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
    gray = cv2.resize(gray, (size, size), interpolation=cv2.INTER_AREA)
    return cv2.equalizeHist(gray)
'''
