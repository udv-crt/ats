r"""
Собирает раздаточные листы к курсу: A4, один лист на одно занятие.

Что получается:
    docs/handouts/handouts_A4.pdf   — 10 листов, готовы к печати
    docs/handouts/lesson_XX.pdf     — по одному листу отдельно

Запуск (из папки курса, при активированном venv):
    .\.venv\Scripts\python.exe tools\make_handouts.py

Печать: A4, книжная ориентация, поля «как есть», масштаб 100%.
Листы рассчитаны на чёрно-белую печать: цвет только акцентный.
"""

from pathlib import Path
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Flowable, Frame, KeepTogether,
                                PageBreak, PageTemplate, Paragraph, Spacer, Table,
                                TableStyle)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "handouts"

# ---------------------------------------------------------------------------
# Шрифты. Arial и Consolas есть в Windows и содержат кириллицу.
# ---------------------------------------------------------------------------

FONT_DIR = Path(r"C:\Windows\Fonts")

FONTS = {
    "Arial": "arial.ttf",
    "Arial-Bold": "arialbd.ttf",
    "Arial-Italic": "ariali.ttf",
    "Consolas": "consola.ttf",
    "Consolas-Bold": "consolab.ttf",
}


def register_fonts():
    for name, filename in FONTS.items():
        path = FONT_DIR / filename
        if not path.exists():
            raise SystemExit(f"не найден шрифт {path}")
        pdfmetrics.registerFont(TTFont(name, str(path)))

    # Без этого reportlab не понимает теги <b> и <i> в тексте абзацев.
    registerFontFamily("Arial", normal="Arial", bold="Arial-Bold",
                       italic="Arial-Italic", boldItalic="Arial-Bold")
    registerFontFamily("Consolas", normal="Consolas", bold="Consolas-Bold",
                       italic="Consolas", boldItalic="Consolas-Bold")


# ---------------------------------------------------------------------------
# Оформление
# ---------------------------------------------------------------------------

ACCENT = colors.HexColor("#1F4E79")        # основной акцент, нормально печатается в ч/б
ACCENT_LIGHT = colors.HexColor("#DCE6F1")
CODE_BG = colors.HexColor("#F4F5F7")
CODE_BAR = colors.HexColor("#9AA5B1")
NOTE_BG = colors.HexColor("#FDF6E3")
NOTE_BAR = colors.HexColor("#C9A227")
RULE = colors.HexColor("#C8CDD3")
TEXT = colors.HexColor("#1A1A1A")
MUTED = colors.HexColor("#5A6470")

PAGE_W, PAGE_H = A4
MARGIN_X = 14 * mm
MARGIN_TOP = 12 * mm
MARGIN_BOTTOM = 11 * mm


def styles():
    base = dict(fontName="Arial", textColor=TEXT, alignment=TA_LEFT)
    return {
        "title": ParagraphStyle("title", fontName="Arial-Bold", fontSize=16.5, leading=19,
                                textColor=colors.white),
        "kicker": ParagraphStyle("kicker", fontName="Arial-Bold", fontSize=8, leading=10,
                                 textColor=colors.white),
        "lead": ParagraphStyle("lead", fontSize=9.4, leading=12.6, spaceAfter=4, **base),
        "h2": ParagraphStyle("h2", fontName="Arial-Bold", fontSize=9.8, leading=12,
                             textColor=ACCENT, spaceBefore=5, spaceAfter=2.5),
        "body": ParagraphStyle("body", fontSize=8.9, leading=11.8, spaceAfter=2.5, **base),
        "bullet": ParagraphStyle("bullet", fontSize=8.9, leading=11.8, leftIndent=9,
                                 bulletIndent=1.5, spaceAfter=1.8, **base),
        "num": ParagraphStyle("num", fontSize=8.9, leading=11.8, leftIndent=12,
                              bulletIndent=1, spaceAfter=2.4, **base),
        "code": ParagraphStyle("code", fontName="Consolas", fontSize=7.6, leading=9.6,
                               textColor=colors.HexColor("#101418")),
        "note": ParagraphStyle("note", fontSize=8.7, leading=11.4, **base),
        "note_head": ParagraphStyle("note_head", fontName="Arial-Bold", fontSize=8.7,
                                    leading=11.4, textColor=colors.HexColor("#7A5E00")),
        "small": ParagraphStyle("small", fontName="Arial", fontSize=7.6, leading=9.8,
                                textColor=MUTED, alignment=TA_LEFT),
    }


ST = styles()


# ---------------------------------------------------------------------------
# Свои блоки: код и рамки
# ---------------------------------------------------------------------------

def esc(text: str) -> str:
    """Экранирует символы, которые reportlab считает разметкой."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class CodeBlock(Flowable):
    """Кусок кода на светлой подложке с полосой слева."""

    def __init__(self, code, width):
        super().__init__()
        self.lines = code.strip("\n").split("\n")
        self.width = width
        self.font_size = 7.6
        self.leading = 9.6
        self.padding = 5
        self.height = len(self.lines) * self.leading + 2 * self.padding

    def wrap(self, available_width, available_height):
        self.width = available_width
        return available_width, self.height

    def draw(self):
        canvas = self.canv
        canvas.saveState()

        canvas.setFillColor(CODE_BG)
        canvas.rect(0, 0, self.width, self.height, stroke=0, fill=1)
        canvas.setFillColor(CODE_BAR)
        canvas.rect(0, 0, 2.2, self.height, stroke=0, fill=1)

        canvas.setFillColor(colors.HexColor("#101418"))
        canvas.setFont("Consolas", self.font_size)
        text = canvas.beginText(self.padding + 3, self.height - self.padding - self.leading + 2)
        text.setLeading(self.leading)
        for line in self.lines:
            text.textLine(line.replace("\t", "    "))
        canvas.drawText(text)

        canvas.restoreState()


class NoteBox(Flowable):
    """Рамка «Запомните»: рисует фон, содержимое кладём таблицей внутрь."""

    def __init__(self, paragraphs, width):
        super().__init__()
        self.paragraphs = paragraphs
        self.width = width

    def wrap(self, available_width, available_height):
        self.width = available_width
        inner = available_width - 14
        height = 0
        for paragraph in self.paragraphs:
            _, h = paragraph.wrap(inner, available_height)
            height += h + 1.5
        self.height = height + 12
        return available_width, self.height

    def draw(self):
        canvas = self.canv
        canvas.saveState()
        canvas.setFillColor(NOTE_BG)
        canvas.rect(0, 0, self.width, self.height, stroke=0, fill=1)
        canvas.setFillColor(NOTE_BAR)
        canvas.rect(0, 0, 2.6, self.height, stroke=0, fill=1)
        canvas.restoreState()

        y = self.height - 6
        for paragraph in self.paragraphs:
            _, h = paragraph.wrap(self.width - 14, self.height)
            y -= h
            paragraph.drawOn(canvas, 9, y)
            y -= 1.5


class Header(Flowable):
    """Шапка листа: номер занятия, название, справа — курс и номер листа."""

    def __init__(self, kicker, title, right_top, right_bottom, width):
        super().__init__()
        self.kicker = kicker
        self.title = title
        self.right_top = right_top
        self.right_bottom = right_bottom
        self.width = width
        self.height = 46

    def wrap(self, available_width, available_height):
        self.width = available_width
        return available_width, self.height

    def draw(self):
        canvas = self.canv
        canvas.saveState()
        canvas.setFillColor(ACCENT)
        canvas.rect(0, 0, self.width, self.height, stroke=0, fill=1)

        canvas.setFillColor(colors.white)
        canvas.setFont("Arial-Bold", 7.6)
        canvas.drawString(11, self.height - 14, self.kicker)
        canvas.setFont("Arial-Bold", 16.5)
        canvas.drawString(11, 11, self.title)

        canvas.setFont("Arial", 7.2)
        canvas.setFillColor(colors.HexColor("#D6E2F0"))
        canvas.drawRightString(self.width - 11, self.height - 14, self.right_top)
        canvas.drawRightString(self.width - 11, self.height - 25, self.right_bottom)
        canvas.restoreState()


def footer(canvas, doc):
    """Нижний колонтитул на каждой странице."""
    canvas.saveState()
    canvas.setStrokeColor(RULE)
    canvas.setLineWidth(0.5)
    canvas.line(MARGIN_X, MARGIN_BOTTOM - 3 * mm,
                PAGE_W - MARGIN_X, MARGIN_BOTTOM - 3 * mm)
    canvas.setFont("Arial", 7)
    canvas.setFillColor(MUTED)
    canvas.drawString(MARGIN_X, MARGIN_BOTTOM - 7.5 * mm, DOC_SUBTITLE)
    canvas.drawRightString(PAGE_W - MARGIN_X, MARGIN_BOTTOM - 7.5 * mm,
                           f"лист {canvas.getPageNumber()} из {TOTAL_PAGES}")
    canvas.restoreState()


# ---------------------------------------------------------------------------
# Сборка содержания
# ---------------------------------------------------------------------------

def bullets(items):
    return [Paragraph(f"•&nbsp;&nbsp;{item}", ST["bullet"]) for item in items]


def numbered(items):
    out = []
    for number, item in enumerate(items, start=1):
        out.append(Paragraph(f"<font name='Arial-Bold' color='#1F4E79'>{number}.</font>&nbsp;{item}", ST["num"]))
    return out


def h2(text):
    return Paragraph(text, ST["h2"])


def note(paragraphs):
    """Возвращает функцию-обёртку, потому что нужна ширина колонки."""
    return ("note", paragraphs)


def build_lesson(lesson, width):
    """Собирает поток объектов для одного листа."""
    flow = [Header(lesson["kicker"], lesson["title"], lesson["right_top"],
                   lesson["right_bottom"], width),
            Spacer(1, 5)]

    flow.append(Paragraph(lesson["lead"], ST["lead"]))

    for block in lesson["blocks"]:
        kind = block[0]

        if kind == "h2":
            flow.append(h2(block[1]))

        elif kind == "p":
            flow.append(Paragraph(block[1], ST["body"]))

        elif kind == "bullets":
            flow.extend(bullets(block[1]))

        elif kind == "numbers":
            flow.extend(numbered(block[1]))

        elif kind == "code":
            flow.append(Spacer(1, 1.5))
            flow.append(CodeBlock(block[1], width))
            flow.append(Spacer(1, 3))

        elif kind == "note":
            flow.append(Spacer(1, 1.5))
            flow.append(NoteBox(block[1], width))
            flow.append(Spacer(1, 3))

        elif kind == "table":
            rows, col_widths = block[1], block[2]
            table = Table(rows, colWidths=col_widths)
            table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (-1, -1), "Arial"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.2),
                ("LEADING", (0, 0), (-1, -1), 10.4),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT),
                ("BACKGROUND", (0, 0), (-1, 0), ACCENT_LIGHT),
                ("FONTNAME", (0, 0), (-1, 0), "Arial-Bold"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.6),
                ("LEFTPADDING", (0, 0), (-1, -1), 4),
                ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
                ("LINEBELOW", (0, 0), (-1, 0), 0.8, ACCENT),
            ]))
            flow.append(Spacer(1, 1.5))
            flow.append(table)
            flow.append(Spacer(1, 3))

    return flow


# ---------------------------------------------------------------------------
# Содержание листов
# ---------------------------------------------------------------------------

def lesson_00():
    return {
        "kicker": "ЗАНЯТИЕ 0 · ПОДГОТОВКА",
        "title": "Старт: готовим окружение",
        "right_top": "Блок 1. Как робот видит людей",
        "right_bottom": "≈ 30 минут",
        "lead": "Сегодня мы ничего не распознаём — готовим инструменты. Как перед поездкой "
                "проверяют, что в машине есть бензин, колёса и тормоза.",
        "blocks": [
            ("h2", "Что должно быть на компьютере"),
            ("bullets", [
                "Windows 10 или 11",
                "<b>Python 3.14</b> — на нём написан весь код курса",
                "<b>VS Code 1.60 или новее</b> (меню Help → About)",
                "Расширения VS Code: <b>Python</b> и <b>Jupyter</b>",
            ]),

            ("h2", "Зачем виртуальное окружение"),
            ("p", "Если ставить библиотеки «в систему», один проект рано или поздно сломает другой: "
                  "одному нужен OpenCV 4, другому 5. Поэтому у каждого проекта — своя папка <b>.venv</b> "
                  "с собственным набором библиотек."),
            ("code", """
папка курса
├── notebooks/        уроки
├── requirements.txt  список библиотек и версий
└── .venv/            окружение курса (создаётся один раз)
"""),

            ("h2", "Создание окружения и установка"),
            ("p", "Выберите ядро <b>Python 3.14</b> (системный) и выполните ячейку из шага 2 урока. "
                  "Она делает всё сама: создаёт <b>.venv</b> и ставит библиотеки из requirements.txt."),
            ("code", """
# то же самое вручную, если нужно
py -3.14 -m venv .venv
.\\.venv\\Scripts\\python.exe -m pip install -r requirements.txt
"""),
            ("p", "Первая установка — 2–5 минут, нужен интернет (OpenCV весит около 60 МБ). "
                  "При повторном запуске всё пропускается за пару секунд."),

            ("h2", "Переключаем ядро на .venv"),
            ("numbers", [
                "Нажмите на надпись с версией Python в <b>правом верхнем углу</b> ноутбука.",
                "Выберите <b>Python Environments → .venv</b> (путь кончается на <b>.venv\\Scripts\\python.exe</b>).",
                "Нажмите <b>Restart</b>, затем <b>Run All</b>.",
            ]),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Ячейки выполняются <b>только сверху вниз</b>. Если запустить код из середины, "
                          "программа не будет знать переменных из начала — это ошибка №1 у новичков.", ST["note"]),
                Paragraph("Признак правильного ядра: в шаге 4 урока строка «Виртуальное окружение» "
                          "показывает <b>да</b>, а путь содержит <b>.venv</b>.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Откройте в VS Code всю папку курса (File → Open Folder), а не отдельный файл.",
                "Выполните шаги 1–2 и дождитесь сообщения «ОКРУЖЕНИЕ ГОТОВО».",
                "Переключите ядро на .venv и нажмите Run All — все ячейки должны пройти без ошибок.",
            ]),

            ("h2", "Если что-то пошло не так"),
            ("table", [
                ["Симптом", "Что делать"],
                ["No module named 'cv2'", "выбрано не то ядро — переключите на .venv"],
                ["В списке ядер нет .venv", "Ctrl+Shift+P → Developer: Reload Window"],
                ["Нет кнопки запуска ячейки", "не стоит расширение Jupyter (Ctrl+Shift+X)"],
                ["pip не скачивает", "нет интернета или его блокирует сеть школы"],
            ], [150, 275]),

            ("h2", "Проверьте себя"),
            ("p", "Почему нельзя поставить библиотеки «просто в Python»? · "
                  "Что означает надпись «Виртуальное окружение: нет»? · "
                  "Что делать, если в списке ядер нет .venv?"),
        ],
    }


def lesson_01():
    return {
        "kicker": "ЗАНЯТИЕ 1 · ОСНОВЫ",
        "title": "Как компьютер видит картинку",
        "right_top": "Блок 1. Как робот видит людей",
        "right_bottom": "≈ 45 минут",
        "lead": "Для человека фотография — это изображение. Для программы — таблица чисел. "
                "Всё компьютерное зрение — математика над такими таблицами.",
        "blocks": [
            ("h2", "Пиксель — три числа"),
            ("p", "Каждый пиксель хранит три значения от 0 до 255: сколько в нём синего, зелёного и красного. "
                  "Картинка 800×600 — это 1 440 000 чисел."),
            ("code", """
image.shape          # (высота, ширина, каналы) — именно в таком порядке!
image[y, x]          # пиксель: СНАЧАЛА строка, потом столбец
image[50, 100]       # яркость/цвет в точке x=100, y=50
"""),

            ("h2", "Ловушка с цветом: BGR, а не RGB"),
            ("p", "OpenCV хранит каналы в порядке <b>BGR</b> (синий, зелёный, красный), почти все остальные "
                  "программы — в <b>RGB</b>. Перепутаете порядок — синее станет красным. "
                  "<b>cv2.cvtColor</b> — переводчик между цветовыми пространствами."),

            ("h2", "Основные операции"),
            ("table", [
                ["Что нужно", "Код"],
                ["Оттенки серого", "cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)"],
                ["Выровнять яркость", "cv2.equalizeHist(gray)"],
                ["Изменить размер", "cv2.resize(image, (100, 100))"],
                ["Вырезать фрагмент", "image[y1:y2, x1:x2]"],
                ["Рамка", "cv2.rectangle(img, (x, y), (x+w, y+h), (0,255,0), 2)"],
                ["Текст (латиница)", "cv2.putText(img, \"OK\", (20, 40), font, 0.9, color, 2)"],
            ], [100, 320]),

            ("h2", "Почему серое изображение"),
            ("p", "Для поиска лиц и людей цвет почти не нужен: важны <b>перепады яркости</b>. "
                  "Серое изображение — в три раза меньше данных и заметно быстрее. Форма становится "
                  "двумерной: <b>(высота, ширина)</b> без третьего числа."),

            ("h2", "Чтение и запись файлов"),
            ("code", """
image = cv2.imread(str(DEMO / "people_two.jpg"))   # читаем
cv2.imwrite(str(WORK / "result.png"), image)       # записываем

print(cv2.imread("нет_такого.jpg"))   # None — ошибки не будет!
"""),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Координаты пишутся <b>image[y, x]</b>: сначала строка, потом столбец. "
                          "Путаница x и y — самая частая ошибка в компьютерном зрении.", ST["note"]),
                Paragraph("<b>cv2.imread</b> при отсутствии файла возвращает <b>None</b>, а не падает. "
                          "Проверять результат обязательно.", ST["note"]),
                Paragraph("<b>cv2.putText</b> умеет только латиницу: русские буквы превратятся в «????». "
                          "В курсе для подписей есть функция <b>draw_plate</b>.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Загрузите people_two.jpg (Королёв и Гагарин) и выведите, сколько в ней пикселей.",
                "Вырежьте лицо человека справа и покажите фрагмент.",
                "Нарисуйте рамку вокруг лица и подпишите по-русски «Человек».",
                "Сохраните результат в work/output/urok01_practice.png.",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Почему image[y, x], а не image[x, y]? · Почему синее стало красным, когда каналы перепутали? · "
                  "Почему для поиска лиц цвет не нужен?"),
        ],
    }


def lesson_02():
    return {
        "kicker": "ЗАНЯТИЕ 2 · ДЕТЕКЦИЯ",
        "title": "Ищем людей на фотографии",
        "right_top": "Блок 1. Как робот видит людей",
        "right_bottom": "≈ 45 минут",
        "lead": "Первый шаг робота — не понять, кто перед ним, а просто <b>обнаружить</b> человека: "
                "найти прямоугольник, внутри которого он стоит. Это называется детекцией.",
        "blocks": [
            ("h2", "Детекция и распознавание — разные задачи"),
            ("table", [
                ["Задача", "Вопрос", "Когда решаем"],
                ["Детекция", "ГДЕ человек?", "занятие 2–4"],
                ["Распознавание", "КТО это?", "занятие 6"],
            ], [90, 130, 120]),

            ("h2", "Идея метода HOG"),
            ("p", "Человека нельзя описать формулой, но можно описать <b>признаки</b>. HOG "
                  "(Histogram of Oriented Gradients) делит картинку на маленькие квадратики и для каждого "
                  "считает: сколько здесь линий направлено вверх, вправо, по диагонали. Получается «портрет» "
                  "из направлений линий. Классификатор SVM отвечает: похоже это на человека или нет."),
            ("p", "Метод ищет <b>вертикальную вытянутую фигуру</b>, поэтому находит людей, даже если лица не видно."),

            ("h2", "Готовый детектор в OpenCV"),
            ("code", """
hog = cv2.HOGDescriptor()
hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

rects, weights = hog.detectMultiScale(
    frame,
    winStride=(8, 8),   # шаг окна поиска
    padding=(8, 8),     # запас вокруг окна
    scale=1.05,         # во сколько раз растёт окно на каждом шаге
)
# rects   — рамки (x, y, ширина, высота)
# weights — уверенность в каждой рамке
"""),

            ("h2", "Три настройки, которые всё решают"),
            ("table", [
                ["Параметр", "Слишком мало", "Слишком много"],
                ["scale", "долго работает", "пропускает людей"],
                ["winStride", "долго, много находок", "быстро, но грубо"],
                ["padding", "обрезает фигуру", "ложные срабатывания"],
            ], [90, 165, 165]),

            ("h2", "Ложные срабатывания — это нормально"),
            ("p", "Иногда детектор «видит человека» в столбе или тени. Это <b>false positive</b>, "
                  "и с этим живут все реальные системы. На портретах и фото предметов HOG людей не найдёт: "
                  "он ищет силуэт в полный рост."),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("HOG ищет <b>силуэт человека целиком</b>, а не лицо. Поэтому на портрете он "
                          "бесполезен, а на улице — работает.", ST["note"]),
                Paragraph("Детектор — не волшебство, а набор настроек. Меняя scale и winStride, вы меняете "
                          "и результат, и скорость.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Выведите только тех людей, у которых weight > 1.0. Сколько осталось?",
                "Прогоните детектор по каждому кадру видео и постройте список «кадр — сколько людей».",
                "Сфотографируйте одноклассника в полный рост: найдёт ли его HOG?",
                "Найдите минимальное расстояние до камеры, на котором детектор ещё работает.",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Чем детекция отличается от распознавания? · Почему HOG не находит человека, сидящего "
                  "за партой? · Что произойдёт, если поставить scale = 1.5?"),
        ],
    }


def lesson_03():
    return {
        "kicker": "ЗАНЯТИЕ 3 · ДЕТЕКЦИЯ",
        "title": "Ищем лица: каскады Хаара",
        "right_top": "Блок 1. Как робот видит людей",
        "right_bottom": "≈ 45 минут",
        "lead": "Часто роботу нужно именно лицо: понять, смотрит ли на него человек, и потом узнать, кто это. "
                "Каскад Хаара находит лица очень быстро — на обычном процессоре, в реальном времени.",
        "blocks": [
            ("h2", "Идея: каскад простых вопросов"),
            ("p", "Представьте игру «угадай, что на картинке», где разрешены только простые вопросы: "
                  "«левая половина темнее правой?». Один вопрос ничего не решает, но тысяча вопросов "
                  "подряд с отбрасыванием неподходящих вариантов даёт ответ очень быстро. Так и работает каскад."),
            ("numbers", [
                "Картинка разбивается на крошечные окошки.",
                "В каждом считается разница яркости соседних прямоугольников (<b>признак Хаара</b>).",
                "Не похоже на лицо — окошко отбрасывается сразу (это быстро).",
                "«Подозрительные» окошки проверяются более строгими признаками.",
            ]),

            ("h2", "Порядок работы всегда один"),
            ("code", """
cascades = Path(cv2.data.haarcascades)
cascade = cv2.CascadeClassifier(
    str(cascades / "haarcascade_frontalface_default.xml"))

gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
gray = cv2.equalizeHist(gray)          # выровнять яркость — обязательно!

faces = cascade.detectMultiScale(
    gray,
    scaleFactor=1.1,     # во сколько раз растёт окно поиска
    minNeighbors=5,      # сколько «соседей» подтверждают находку
    minSize=(30, 30),    # меньше этого лица не ищем
)
"""),

            ("h2", "Зачем выравнивать яркость"),
            ("p", "При плохом свете каскад может не найти ни одного лица. <b>equalizeHist</b> растягивает "
                  "гистограмму яркости — и лица «возвращаются». Это самый дешёвый способ повысить надёжность."),

            ("h2", "Две главные настройки"),
            ("table", [
                ["Параметр", "Мало", "Много"],
                ["scaleFactor", "точнее, но медленнее", "быстрее, но пропускает"],
                ["minNeighbors", "ложные срабатывания", "пропустит настоящие лица"],
            ], [95, 165, 165]),
            ("p", "Рабочая середина — <b>1.1</b> и <b>5</b>. Робот едет быстро — берите 1.2; робот охраняет "
                  "стоя — 1.05."),

            ("h2", "Глаза и улыбка — внутри лица"),
            ("p", "Хитрость: искать глаза и рот не на всей картинке, а только внутри уже найденного лица. "
                  "Так быстрее и почти нет ложных срабатываний. Для лица в профиль нужен отдельный каскад "
                  "<b>haarcascade_profileface.xml</b>."),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Хаар ищет <b>лицо анфас</b>, HOG — <b>силуэт в полный рост</b>. Это разные задачи, "
                          "а не «лучше / хуже».", ST["note"]),
                Paragraph("Улыбка находится не всегда: каскад обучен на очень явных улыбках. "
                          "Нейтральное лицо он улыбкой не считает — и это правильно.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Загрузите любую фотографию с человеком и найдите лицо.",
                "Затемните картинку в 3 раза: помогает ли выравнивание яркости?",
                "Подберите minNeighbors, при котором появляются ложные срабатывания.",
                "Напишите функцию find_faces(image), возвращающую список рамок.",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Почему каскад быстрее нейросети? · Что будет при minNeighbors = 1? · "
                  "Почему для профиля нужен другой каскад?"),
        ],
    }


def lesson_04():
    return {
        "kicker": "ЗАНЯТИЕ 4 · ВИДЕО",
        "title": "Видео и камера",
        "right_top": "Блок 1. Как робот видит людей",
        "right_bottom": "≈ 45 минут",
        "lead": "Робот видит не фотографии, а поток кадров — 20–30 картинок в секунду. "
                "Хорошая новость: видео — это просто много картинок подряд, и всё из занятия 1 работает.",
        "blocks": [
            ("h2", "Читаем видеофайл"),
            ("code", """
cap = cv2.VideoCapture(str(DEMO / "vtest.avi"))
print(cap.isOpened())                                  # открылось ли
print(cap.get(cv2.CAP_PROP_FPS))                       # кадров в секунду
print(int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))          # всего кадров

ok, frame = cap.read()      # (получилось_ли, кадр)
cap.release()               # ОБЯЗАТЕЛЬНО отпустить!
"""),

            ("h2", "Обрабатываем каждый кадр"),
            ("code", """
while True:
    ok, frame = cap.read()
    if not ok:              # кадры кончились
        break
    result = обработать(frame)
    показать(result)
cap.release()
"""),
            ("p", "Перемотка на нужный кадр — <b>cap.set(cv2.CAP_PROP_POS_FRAMES, номер)</b>. "
                  "Нумерация начинается с <b>нуля</b>."),

            ("h2", "Сохраняем размеченное видео"),
            ("code", """
writer = cv2.VideoWriter(
    str(WORK / "output" / "result.avi"),
    cv2.VideoWriter_fourcc(*"MJPG"),   # надёжный кодек
    fps,
    (width, height),                   # ТОЧНО как у кадров!
)
writer.write(frame)
writer.release()
"""),

            ("h2", "Успеваем ли мы в реальном времени"),
            ("p", "Если камера даёт 30 кадров в секунду, а программа обрабатывает 5 — робот «думает» "
                  "с задержкой в 6 раз. Скорость измеряют в миллисекундах на кадр:"),
            ("code", """
started = time.perf_counter()
for _ in range(20):
    cascade.detectMultiScale(gray, 1.1, 5)
per_frame = (time.perf_counter() - started) / 20
print(f"{per_frame * 1000:.1f} мс  ->  {1 / per_frame:.0f} кадров в секунду")
"""),

            ("h2", "Камера"),
            ("p", "Камера в OpenCV — тот же VideoCapture, только с номером: <b>cv2.VideoCapture(0)</b>. "
                  "На Windows она открывается разными способами (DirectShow, Media Foundation), и на разных "
                  "компьютерах работают разные — в курсе есть функция <b>open_camera()</b>, которая пробует по очереди."),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("<b>release()</b> обязателен: иначе файл останется занятым, а камера — недоступной "
                          "для других программ.", ST["note"]),
                Paragraph("В ноутбуке <b>нельзя</b> показывать камеру бесконечным циклом — ноутбук зависнет. "
                          "В учёбе достаточно серии снимков или короткой записи.", ST["note"]),
                Paragraph("Камера <b>не обязательна</b>: все уроки проходятся на видеофайле.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Выведите длительность vtest.avi в секундах и минутах.",
                "Найдите кадр с наибольшим числом людей, проверяя каждый 30-й кадр.",
                "Сравните время обработки при scaleFactor 1.05 и 1.3. Во сколько раз отличаются?",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Что вернёт cap.read(), когда кадры кончились? · Почему размер кадра в VideoWriter должен "
                  "совпадать с кадрами? · Сколько мс на кадр допустимо для 30 кадров/с?"),
        ],
    }


def lesson_05():
    return {
        "kicker": "ЗАНЯТИЕ 5 · СВОЯ БАЗА",
        "title": "Собираем свою базу лиц",
        "right_top": "Блок 2. Своя база и распознавание",
        "right_bottom": "≈ 45 минут",
        "lead": "Чтобы робот узнал <b>вас</b>, ему нужно сначала вас запомнить. Запоминание для робота — "
                "это база снимков, разложенных по папкам. Качество распознавания на 80% определяется "
                "качеством базы, а не хитростью алгоритма.",
        "blocks": [
            ("h2", "Как устроена база"),
            ("p", "Одна папка — один человек. Имя папки становится именем человека в программе. "
                  "Добавили папку — появился новый человек, ничего переписывать не нужно."),
            ("code", """
work/my_faces/
    анна/    анна_00.png  анна_01.png  ...
    максим/  максим_00.png  ...
"""),

            ("h2", "Какие снимки годятся"),
            ("table", [
                ["Требование", "Почему"],
                ["Лицо больше половины кадра", "мелкое лицо сжимается в кашу"],
                ["Свет спереди, не сзади", "иначе лицо — тёмное пятно"],
                ["Без резких теней", "тень делит лицо на светлое и тёмное"],
                ["Повороты головы ±15°", "чтобы узнавать не только «по паспорту»"],
                ["Разные выражения лица", "улыбка и серьёзное лицо — это тоже вы"],
                ["10–20 снимков", "меньше 5 — плохо, больше 40 — почти без пользы"],
            ], [150, 275]),
            ("p", "<b>Избегать:</b> тёмные очки и маски, съёмка снизу или сверху, взгляд в сторону "
                  "(детектор лица его не найдёт)."),

            ("h2", "Конвейер подготовки снимка"),
            ("p", "Два правила, без которых база не работает: все снимки <b>одного размера</b> (100×100) "
                  "и все <b>в оттенках серого</b>. Плюс поле 18% вокруг лица — без него теряются углы "
                  "подбородка и лба, а они помогают узнавать."),
            ("code", """
def find_faces(image):
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    return cascade.detectMultiScale(gray, 1.1, 5, minSize=(40, 40))

def prepare_face(crop, size=100):
    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    gray = cv2.resize(gray, (size, size), interpolation=cv2.INTER_AREA)
    return cv2.equalizeHist(gray)
"""),

            ("h2", "Проверка качества базы"),
            ("bullets", [
                "<b>Яркость</b> — среднее значение пикселей. Норма примерно 60–200.",
                "<b>Резкость</b> — дисперсия лапласиана. У чёткого снимка много резких перепадов.",
                "<b>Количество</b> — 8–12 снимков на человека.",
            ]),
            ("code", """
sharpness = cv2.Laplacian(image, cv2.CV_64F).var()   # < 25 — смазано
"""),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Одна фотография даёт <b>один</b> снимок лица. Чтобы получить двенадцать, камера "
                          "должна снять человека двенадцать раз — поэтому робот делает серию кадров.", ST["note"]),
                Paragraph("Проверять базу нужно <b>до</b> обучения, а не после. Если на снимке лицо не узнаёт "
                          "человек — программа тоже не узнает.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Снимите себя 12 раз с камеры или возьмите 12 своих фотографий.",
                "Добавьте в базу один тёмный снимок: как изменилась средняя яркость?",
                "Добавьте одноклассника отдельной папкой.",
                "Сфотографируйте себя в профиль: найдёт ли детектор лицо?",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Почему все снимки приводят к одному размеру? · Почему нельзя обрезать лицо вплотную? · "
                  "Что означает резкость ниже 25?"),
        ],
    }


def lesson_06():
    return {
        "kicker": "ЗАНЯТИЕ 6 · РАСПОЗНАВАНИЕ",
        "title": "Учим робота узнавать людей",
        "right_top": "Блок 2. Своя база и распознавание",
        "right_bottom": "≈ 60 минут",
        "lead": "База есть. Теперь научим программу отвечать на вопрос «кто это?». Метод LBPH встроен в "
                "OpenCV, работает на обычном процессоре, обучается за секунды.",
        "blocks": [
            ("h2", "Идея LBPH на пальцах"),
            ("p", "Возьмите лупу и посмотрите на уголок глаза. Сравните яркость центрального пикселя с "
                  "восемью соседями: сосед ярче — пишем 1, темнее — 0. Получилось 8 чисел: "
                  "<b>локальный бинарный шаблон</b>, «рельеф» кожи."),
            ("numbers", [
                "Лицо делится на сетку 8×8 клеток.",
                "В каждой клетке считается, как часто встречается каждый шаблон (гистограмма).",
                "64 гистограммы склеиваются в один вектор — «отпечаток» лица.",
                "Отпечаток нового лица сравнивается с базой, выбирается самый похожий.",
            ]),

            ("h2", "Обучение"),
            ("code", """
recognizer = cv2.face.LBPHFaceRecognizer_create(
    radius=1, neighbors=8, grid_x=8, grid_y=8)

recognizer.train(images, np.array(labels))   # обучение — доли секунды

label, distance = recognizer.predict(face)   # (номер человека, расстояние)
"""),

            ("h2", "Главное правило: делим базу"),
            ("p", "Нельзя проверять программу на тех снимках, на которых она училась: она их просто "
                  "<b>помнит</b>. Это называется переобучением. Поэтому 8 снимков каждого человека — "
                  "в обучение, 4 — в проверку."),
            ("p", "Точность = доля правильных ответов на тех снимках, которых программа <b>не видела</b>."),

            ("h2", "Расстояние — это не проценты"),
            ("p", "<b>confidence</b> в OpenCV — это расстояние: 0 означает точное совпадение, "
                  "чем больше число, тем меньше похоже. «80» — это не «80%»."),

            ("h2", "Порог: «я его не знаю»"),
            ("p", "predict всегда вернёт «самого похожего», даже если похожего нет. Лечится порогом: "
                  "если расстояние больше порога — человек незнакомый."),
            ("code", """
MAX_DISTANCE = 105

def recognize(face, max_distance=MAX_DISTANCE):
    label, distance = recognizer.predict(face)
    if distance > max_distance:
        return "незнакомый", distance
    return names.get(label, "неизвестный"), distance
"""),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Точность 100% на базе из 4 человек — <b>не показатель</b>: снимки сделаны на одной "
                          "съёмке. На большой базе из 40 человек настоящая точность около 94%.", ST["note"]),
                Paragraph("Порог подбирают <b>под свою базу</b>, а не берут из учебника: он зависит от камеры, "
                          "освещения и количества снимков.", ST["note"]),
                Paragraph("Модель можно сохранить: <b>recognizer.write(path)</b> и <b>recognizer.read(path)</b>.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Обучите распознаватель на своей базе из занятия 5. Какая точность?",
                "Оставьте по 4 снимка на человека. Как изменилась точность?",
                "Подберите свой MAX_DISTANCE: чужие не проходят, свои проходят.",
                "Добавьте третьего человека и переобучите модель.",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Что означает расстояние 85? · Почему нельзя проверять модель на обучающих снимках? · "
                  "Что вернёт predict для человека, которого нет в базе?"),
        ],
    }


def lesson_07():
    return {
        "kicker": "ЗАНЯТИЕ 7 · ЭКСПЕРИМЕНТ",
        "title": "Что портит распознавание",
        "right_top": "Блок 2. Своя база и распознавание",
        "right_bottom": "≈ 60 минут",
        "lead": "Точность получена. Хорошо это или плохо? Ответ дают эксперименты: меняем <b>одно</b> условие "
                "и смотрим, что стало с числом. Так работают инженеры — не «на глаз».",
        "blocks": [
            ("h2", "Правило честного опыта"),
            ("p", "Меняем <b>только одно</b> условие, тестовая часть остаётся одинаковой. Иначе сравнивать "
                  "бессмысленно. Опыты идут на базе ORL: 40 человек по 10 разных фотографий, "
                  "обучение на 6 из 10."),

            ("h2", "Сколько фотографий нужно"),
            ("table", [
                ["Фото на человека", "2", "4", "6", "8"],
                ["Точность", "82%", "92%", "94%", "96%"],
            ], [110, 75, 75, 75, 75]),
            ("p", "Первые фотографии дают самый большой прирост, дальше отдача падает. Если точность низкая — "
                  "сначала добавляйте снимки, а не меняйте алгоритм."),

            ("h2", "Чего LBPH не боится"),
            ("p", "Затемнение, жёсткая тень, сжатие JPEG — точность почти не меняется. Причина в устройстве "
                  "метода: он сравнивает <b>относительную</b> яркость соседей. Если всё лицо стало в два раза "
                  "темнее, и центр, и соседи уменьшились одинаково — сравнение не изменилось."),

            ("h2", "А вот что действительно мешает"),
            ("table", [
                ["Искажение", "Точность", "Вывод"],
                ["Без искажений", "94%", "исходный уровень"],
                ["Шум σ=10", "77%", "тёмная съёмка шумит"],
                ["Шум σ=20", "40%", "почти не работает"],
                ["Поворот 20°", "58%", "нужны ракурсы в базе"],
                ["Размытие 9×9", "73%", "человек в движении"],
                ["Лицо 40×40 px", "42%", "слишком далеко"],
            ], [130, 80, 215]),

            ("h2", "Почему шум так вредит"),
            ("p", "LBPH сравнивает пиксель с соседями. Если разница между ними маленькая (гладкая кожа), "
                  "случайный шум легко «переворачивает» сравнение: было 1, стало 0. Десятки таких переворотов — "
                  "и отпечаток лица совсем другой. Это и есть настоящая проблема ночной съёмки, а не сама темнота."),

            ("h2", "Лекарство: усреднить кадры"),
            ("code", """
def average_frames(images):
    total = np.zeros(images[0].shape, np.float32)
    for image in images:
        total += image.astype(np.float32)
    return np.clip(total / len(images), 0, 255).astype(np.uint8)
"""),
            ("p", "Шум в разных кадрах разный, а лицо одинаковое. Десять усреднённых кадров при шуме σ=20 "
                  "поднимают точность с 36% до 86%. В роботах это называют накоплением кадров."),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Эксперимент — это когда меняют <b>одно</b> условие и смотрят на числа.", ST["note"]),
                Paragraph("Правило для робота: проверь, что лицо найдено и крупное → выровняй яркость → "
                          "узнай → если расстояние больше порога, честно скажи «не знаю».", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Повторите опыты на своей базе. Совпадают ли выводы?",
                "При шуме σ=35 сколько кадров надо усреднить, чтобы вернуть точность?",
                "Почему общая темнота не вредит, а шум вредит сильно?",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Почему нельзя менять два условия сразу? · Что произойдёт с точностью при повороте на 30°? · "
                  "Как победить шум, не меняя камеру?"),
        ],
    }


def lesson_08():
    return {
        "kicker": "ЗАНЯТИЕ 8 · ПРЕДМЕТЫ",
        "title": "Своя база предметов: ключевые точки",
        "right_top": "Блок 2. Своя база и распознавание",
        "right_bottom": "≈ 60 минут",
        "lead": "Людей мы узнаём по «отпечатку» лица. С предметами так нельзя: знак «Стоп» снят сбоку, "
                "наклеен криво, виден наполовину. Зато у него есть углы и грани — и на них можно опереться.",
        "blocks": [
            ("h2", "Ключевая точка и дескриптор"),
            ("p", "Посмотрите на угол знака. Сдвиньте окно чуть в любую сторону — картинка внутри сильно "
                  "изменится. Такое место называется <b>углом</b>, или ключевой точкой. А гладкая середина "
                  "белого круга — плохая точка: за неё нельзя зацепиться."),
            ("code", """
ключевая точка = место с резким перепадом во все стороны
дескриптор     = «отпечаток» окрестности точки (256 нулей и единиц)
"""),
            ("p", "ORB находит такие места и для каждого записывает дескриптор. Сравнивать картинки — значит "
                  "сравнивать дескрипторы, а не миллионы пикселей."),

            ("h2", "Сравнение: тест Лоу"),
            ("p", "Для каждой точки эталона ищем две самые похожие на кадре. Хорошая пара — та, что заметно "
                  "ближе второй. Без этого фильтра программа найдёт «пару» для любой точки, даже если на кадре "
                  "совсем другой предмет."),
            ("code", """
matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
good = [m for m, n in matcher.knnMatch(des_ref, des_scene, k=2)
        if m.distance < 0.75 * n.distance]      # тест Лоу
"""),

            ("h2", "Гомография: проверка согласованности"),
            ("p", "Если объект действительно на кадре, совпавшие точки <b>согласованы</b>: существует "
                  "преобразование, переводящее эталон в кадр. findHomography находит его и возвращает маску "
                  "<b>инлайеров</b> — точек, которые в него уложились. Случайные пары в неё не попадают."),
            ("code", """
matrix, mask = cv2.findHomography(src, dst, cv2.RANSAC, 5.0)
inliers = int(mask.sum())        # сколько точек «согласны»

if inliers < 8:                  # объекта из базы на кадре нет
    return None, inliers, None
"""),
            ("p", "На настоящих знаках инлайеров от 7 до 151, на посторонних фотографиях — не больше 6. "
                  "Порог 8 отделяет «свой» объект от «чужого» с запасом."),

            ("h2", "Параметры подбирают под задачу"),
            ("table", [
                ["edgeThreshold", "31 (по умолчанию)", "10"],
                ["Точек на эталоне", "87", "268"],
                ["Точность", "76%", "97%"],
            ], [130, 130, 130]),
            ("p", "ORB не ищет точки у самого края картинки — там не из чего строить дескриптор. "
                  "Уменьшив отступ, получаем втрое больше точек."),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Для лиц и для предметов нужны <b>разные методы</b>. Не бывает одного «лучшего» "
                          "алгоритма на все случаи.", ST["note"]),
                Paragraph("ORB <b>не находит гладкие предметы</b> (мяч, чашка без рисунка, лист бумаги): "
                          "у них нет углов — нет и ключевых точек.", ST["note"]),
                Paragraph("Параметры алгоритма — не священные константы. Их подбирают под свою задачу "
                          "и проверяют на своём наборе.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Сфотографируйте предмет 10 раз и соберите свою базу, проверьте на новом фото.",
                "Закройте на кадре половину знака: найдётся ли он? А четверть?",
                "Замерьте время поиска одного кадра — сколько кадров в секунду успевает робот?",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Почему у гладкой поверхности нет ключевых точек? · Зачем нужен тест Лоу? · "
                  "Что означает «инлайеров 3»?"),
        ],
    }


def lesson_09():
    return {
        "kicker": "ЗАНЯТИЕ 9 · ПРОЕКТ",
        "title": "Робот-охранник",
        "right_top": "Блок 2. Своя база и распознавание",
        "right_bottom": "≈ 90 минут",
        "lead": "Собираем работающую систему из всего, что прошли. Робот в коридоре: замечает человека, "
                "понимает свой он или чужой, видит знак, <b>записывает событие в журнал</b> и показывает отчёт.",
        "blocks": [
            ("h2", "Из чего собираем"),
            ("table", [
                ["Модуль", "Что делает", "Откуда"],
                ["find_faces", "находит лица на кадре", "занятие 5"],
                ["LBPH", "говорит, кто это", "занятие 6"],
                ["ORB", "находит дорожный знак", "занятие 8"],
            ], [90, 195, 100]),

            ("h2", "Фильтр мелких находок"),
            ("p", "Детектор иногда находит «лица» в узоре на стене или в пятне. Настоящий человек всегда "
                  "крупнее, поэтому отбрасываем всё, что заметно меньше самого большого лица в кадре."),
            ("code", """
def significant_faces(image, min_ratio=0.35):
    faces = find_faces(image)
    if len(faces) <= 1:
        return list(faces)
    widest = max(int(w) for (x, y, w, h) in faces)
    return [box for box in faces if int(box[2]) >= widest * min_ratio]
"""),

            ("h2", "Журнал событий"),
            ("p", "Настоящая система не просто смотрит — она <b>запоминает</b>: когда, что увидела, "
                  "насколько уверена, сохранённый кадр. Типы событий: <b>приветствие</b> (свой), "
                  "<b>ТРЕВОГА</b> (незнакомый), <b>знак</b>. Никого не нашли — молчим, чтобы не засорять журнал."),
            ("code", """
class EventLog:
    def add(self, kind, description, image=None, confidence=None):
        self.counter += 1
        if image is not None:
            cv2.imwrite(str(self.folder / f"event_{self.counter:03d}.jpg"), image)
        self.events.append({"time": time.strftime("%H:%M:%S"),
                            "kind": kind, "confidence": confidence})
"""),

            ("h2", "Что система пока не умеет"),
            ("table", [
                ["Ограничение", "Почему"],
                ["Не узнаёт в профиль", "LBPH обучен на лицах анфас"],
                ["Не работает в темноте", "шум камеры рушит LBPH"],
                ["Не находит гладкие предметы", "у них нет ключевых точек"],
                ["Один человек = одно событие", "нет слежения между кадрами"],
            ], [165, 260]),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Настоящая система — та, что ведёт журнал и умеет <b>объяснить</b> свои решения. "
                          "Честный список ограничений — обязательная часть инженерного отчёта.", ST["note"]),
                Paragraph("Итог курса: изображение — таблица чисел · детекция «где», распознавание «кто» · "
                          "база важнее алгоритма · порог превращает «самого похожего» в честный ответ.", ST["note"]),
            ]),

            ("h2", "Идеи для доработки"),
            ("numbers", [
                "Счётчик посетителей за смену.",
                "Записывать в журнал только тревоги.",
                "Добавить свой предмет: аптечка, пожарный выход.",
                "Сохранить журнал в CSV, чтобы открыть в Excel.",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Зачем фильтр по размеру лица? · Почему журнал важнее красивой картинки? · "
                  "Какое ограничение вы бы исправили первым и как?"),
        ],
    }


LESSONS = [lesson_00, lesson_01, lesson_02, lesson_03, lesson_04,
           lesson_05, lesson_06, lesson_07, lesson_08, lesson_09]


# ---------------------------------------------------------------------------
# Блок «Начала электроники»: занятия 10–16
# ---------------------------------------------------------------------------

def lesson_10():
    return {
        "kicker": "ЗАНЯТИЕ 10 · ЭЛЕКТРОНИКА",
        "title": "Ток, напряжение, питание",
        "right_top": "Блок 2. Начала электроники",
        "right_bottom": "≈ 50 минут",
        "lead": "Робот — не магия в коробке. Любой его узел описывается тремя числами, которые можно "
                "измерить мультиметром. 90% «робот не работает» — это не код, а питание.",
        "blocks": [
            ("h2", "Закон Ома и мощность"),
            ("p", "Напряжение — «давление», ток — «сколько течёт», сопротивление — «насколько узкая труба». "
                  "Мощность показывает, сколько энергии уходит в движение и нагрев."),
            ("code", """
I = U / R          ток = напряжение / сопротивление
P = U * I          мощность, ватты

5 В / 220 Ом = 22,7 мА, мощность 0,11 Вт
7,4 В / 0,1 Ом = 74 А — это короткое замыкание
"""),

            ("h2", "Светодиод без резистора сгорает"),
            ("p", "У светодиода почти нет своего сопротивления. Резистор считают так: на нём падает "
                  "<b>остаток</b> напряжения. <b>R = (U питания − U светодиода) / I</b>. "
                  "Берут ближайший <b>больший</b> номинал из ряда E24."),
            ("table", [
                ["Светодиод", "Напряжение", "Ток"],
                ["красный", "1,8–2,0 В", "10–20 мА"],
                ["зелёный", "2,0–2,2 В", "10–20 мА"],
                ["синий, белый", "3,0–3,4 В", "10–20 мА"],
            ], [110, 150, 110]),
            ("code", """
(5 - 1,8) / 0,020 = 160 Ом  ->  берём 160 Ом
(5 - 2,2) / 0,020 = 140 Ом  ->  берём 150 Ом
"""),

            ("h2", "Делитель напряжения"),
            ("p", "Плата измеряет только 0–5 В. Сигнал большего напряжения понижают двумя резисторами: "
                  "<b>U вых = U вх · R2 / (R1 + R2)</b>. Питать через делитель мотор нельзя — "
                  "резисторы рассчитаны на миллиамперы."),
            ("code", """
10 кОм и 6,8 кОм:  вход 10 В -> 4,05 В  (безопасно)
                   вход 15 В -> 6,07 В  (вход сгорит)
предел делителя:   12,4 В
"""),

            ("h2", "Батарея: сначала ток, потом ёмкость"),
            ("p", "Время работы = ёмкость · 0,8 / средний ток. Но выбирают батарею по <b>пиковому</b> току: "
                  "у моторов пусковой ток в 3–5 раз больше рабочего."),
            ("table", [
                ["Батарея", "Напряжение", "Ёмкость", "Пик"],
                ["4 × AA", "4,8 В", "2000 мА·ч", "1,5 А"],
                ["2 × 18650", "7,4 В", "3000 мА·ч", "5 А"],
                ["LiPo 2S", "7,4 В", "1500 мА·ч", "10 А"],
            ], [90, 95, 95, 90]),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Пиковый ток робота с двумя моторами, серво и дальномером — около <b>2,2 А</b>. "
                          "«Пальчиковые» батарейки такое не отдают: робот дёрнется и перезагрузится.", ST["note"]),
                Paragraph("LiPo нельзя разряжать «в ноль» и нельзя заряжать без балансира. "
                          "Никогда не оставляйте включённого робота без присмотра.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Подберите резистор для зелёного светодиода от 9 В при токе 15 мА.",
                "Посчитайте мощность на этом резисторе: хватит ли детали на 0,125 Вт?",
                "Подберите R1 и R2, чтобы из 24 В получить не больше 4,5 В.",
                "Робот ест 900 мА. Сколько проработает LiPo 1500 мА·ч?",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Что задаёт ток в цепи — батарея или нагрузка? · Почему номинал резистора берут в "
                  "большую сторону? · Чем делитель отличается от стабилизатора?"),
        ],
    }


def lesson_11():
    return {
        "kicker": "ЗАНЯТИЕ 11 · ЭЛЕКТРОНИКА",
        "title": "Мозг робота: Arduino и Pi",
        "right_top": "Блок 2. Начала электроники",
        "right_bottom": "≈ 50 минут",
        "lead": "Arduino — микроконтроллер: маленький, точный, без системы. Raspberry Pi — компьютер: "
                "камера, сеть, Linux. Это не «лучше» и «хуже», а два разных инструмента.",
        "blocks": [
            ("h2", "Два мира"),
            ("table", [
                ["Параметр", "Arduino Uno", "Raspberry Pi 4"],
                ["Что это", "микроконтроллер", "одноплатный компьютер"],
                ["Память", "2 КБ ОЗУ", "2–8 ГБ ОЗУ"],
                ["Язык", "C++", "Python, C++, любой"],
                ["Аналоговые входы", "6 (0–5 В)", "нет, нужен АЦП"],
                ["Напряжение логики", "5 В", "3,3 В"],
                ["Ток на вывод", "20 мА", "16 мА"],
                ["Сильная сторона", "точные тайминги", "камера, сеть, нейросети"],
                ["Слабая сторона", "нет камеры и сети", "может «задуматься»"],
            ], [100, 130, 145]),

            ("h2", "Цифра, аналог, ШИМ"),
            ("p", "Кнопка даёт 0 или 1 — но только с <b>подтяжкой</b>: висящий вход ловит помехи. "
                  "АЦП превращает 0–5 В в число 0–1023, шаг <b>4,88 мВ</b>. ШИМ даёт среднее напряжение: "
                  "так регулируют яркость и скорость."),
            ("code", """
pinMode(2, INPUT_PULLUP);            // подтяжка внутри платы
bool pressed = (digitalRead(2) == LOW);   // нажата = LOW!

шаг АЦП = 5 В / 1024 = 4,88 мВ
analogWrite(pin, 128);   // 128 / 255 = 50 % -> 2,5 В среднего
"""),

            ("h2", "5 В на входе Pi — сгоревшая плата"),
            ("p", "Arduino работает на 5 В, Raspberry Pi — на 3,3 В. Сигнал понижают делителем, "
                  "в обратную сторону нужен сдвиг уровней."),
            ("table", [
                ["R1", "R2", "Выход при 5 В", "Годится?"],
                ["—", "—", "5,00 В", "нет"],
                ["10 кОм", "20 кОм", "3,33 В", "на пределе"],
                ["10 кОм", "18 кОм", "3,21 В", "да"],
                ["10 кОм", "15 кОм", "3,00 В", "да, с запасом"],
            ], [70, 70, 120, 115]),

            ("h2", "Мотор — только через драйвер"),
            ("p", "Вывод платы держит 20 мА, мотор в момент старта берёт 1400 мА — в 70 раз больше. "
                  "Дорожка внутри микросхемы перегорит. Между пином и мотором ставят драйвер."),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Сложный робот делает <b>оба</b>: Raspberry Pi думает (камера, лица, сеть), "
                          "Arduino управляет железом (моторы, датчики). Связь — по UART.", ST["note"]),
                Paragraph("Правило выбора: нужны точные тайминги и моторы — Arduino; нужна камера, сеть "
                          "или Python — Raspberry Pi.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Какой код вернёт АЦП при 2,5 В? А при 3,3 В?",
                "Какое среднее напряжение даст `analogWrite(pin, 100)` при питании 7,4 В?",
                "Можно ли повесить на пин пять светодиодов по 15 мА?",
                "Выберите плату для робота, который считает проезжающие машины и пишет их в файл.",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Почему на Raspberry Pi нет аналоговых входов? · Что такое подтяжка и зачем она? · "
                  "Почему Linux «не гарантирует реакцию вовремя»?"),
        ],
    }


def lesson_12():
    return {
        "kicker": "ЗАНЯТИЕ 12 · ЭЛЕКТРОНИКА",
        "title": "Двигатели и драйверы",
        "right_top": "Блок 2. Начала электроники",
        "right_bottom": "≈ 50 минут",
        "lead": "Плата решила «ехать». Дальше — механика: редуктор, ток затора, H-мост. "
                "Драйвер выбирают по пиковому току, а не по рабочему.",
        "blocks": [
            ("h2", "Редуктор: обороты в момент"),
            ("p", "Мотор крутится быстро и слабо. Редуктор снижает обороты и во столько же раз "
                  "увеличивает момент. Скорость тележки: <b>об/мин / 60 · π · диаметр колеса</b>. "
                  "TT 1:48 с колесом 65 мм — 0,68 м/с; TT 1:120 — 0,27 м/с. Пешеход идёт 1,4 м/с."),

            ("h2", "Три тока мотора"),
            ("table", [
                ["Режим", "Что происходит", "TT-мотор"],
                ["холостой ход", "крутится в воздухе", "150–200 мА"],
                ["рабочий", "везёт робота", "250–400 мА"],
                ["затор (stall)", "колесо застряло", "1,2–1,5 А"],
            ], [95, 165, 105]),
            ("p", "В заторе мотор не крутится, но ток максимальный — вся энергия уходит в нагрев. "
                  "Пять секунд — и обмотка пахнет горелым лаком."),

            ("h2", "H-мост: направление и скорость"),
            ("table", [
                ["IN1", "IN2", "PWM", "Результат"],
                ["0", "0", "—", "выбег"],
                ["1", "0", "0–255", "вперёд"],
                ["0", "1", "0–255", "назад"],
                ["1", "1", "—", "тормоз"],
            ], [55, 55, 70, 185]),

            ("h2", "Драйвер отнимает напряжение"),
            ("p", "Ток проходит через транзисторы, и на них падает часть напряжения. "
                  "L298N теряет 1,8–2,5 В (мотору из 7,4 В остаётся 5,6 В), TB6612FNG — 0,3 В "
                  "(остаётся 7,1 В). Разница — четверть скорости."),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Драйвер выбирают по <b>току затора</b> с запасом не меньше 1,5. "
                          "Плавный старт обязателен: сразу 100 % ШИМ — удар по редуктору и просадка батареи. "
                          "Разгон 0,3–0,5 с ступенями по 10–20 единиц ШИМ.", ST["note"]),
            ]),

            ("h2", "Серво и шаговые"),
            ("p", "Серво управляется импульсами каждые 20 мс: 1,0 мс — 0°, 1,5 мс — 90°, 2,0 мс — 180°. "
                  "SG90 берёт 250 мА в движении и 700 мА в заторе, MG996R — 900 мА и 2,5 А. "
                  "Четыре SG90 в пике — 2,8 А: питают их <b>отдельно</b> и обязательно соединяют земли. "
                  "Шаговый мотор поворачивается шагами (200 на оборот) и обратной связи не требует."),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Колесо 43 мм, мотор 150 об/мин. Какая скорость у робота?",
                "Ток затора 2,5 А. Подойдёт ли TB6612FNG? Ответ обоснуйте запасом.",
                "Батарея 9 В, драйвер L298N: сколько вольт дойдёт до мотора?",
                "Манипулятор из 3 × MG996R: какой ток нужен блоку питания в пике?",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Зачем нужен редуктор? · Почему драйвер выбирают по току затора? · "
                  "Что произойдёт, если подать на мотор сразу 100 % ШИМ?"),
        ],
    }


def lesson_13():
    return {
        "kicker": "ЗАНЯТИЕ 13 · ЭЛЕКТРОНИКА",
        "title": "Датчики и обратная связь",
        "right_top": "Блок 2. Начала электроники",
        "right_bottom": "≈ 50 минут",
        "lead": "Датчик замыкает петлю: сделал → измерил → поправил. Но «просто прочитать значение» "
                "почти никогда не получается: мешают дребезг, шум и температура.",
        "blocks": [
            ("h2", "Четыре типа сигналов"),
            ("table", [
                ["Тип", "Что это", "Примеры"],
                ["цифровой", "0 или 1", "кнопка, концевик"],
                ["аналоговый", "0–5 В", "фоторезистор, ИК-дальномер"],
                ["импульсный", "длительность", "HC-SR04, энкодер"],
                ["шина", "протокол", "I2C, SPI, UART"],
            ], [90, 110, 175]),

            ("h2", "Дребезг кнопки"),
            ("p", "В момент нажатия контакты несколько миллисекунд «прыгают»: одно нажатие программа "
                  "видит как десяток. Лечится фильтром: новое состояние принимают после N одинаковых "
                  "чтений подряд."),
            ("code", """
def debounce(readings, stable_count=3):
    result, state, same = [], readings[0], 0
    for value in readings:
        if value == state:
            same = 0
        else:
            same += 1
            if same >= stable_count:
                state, same = value, 0
        result.append(state)
    return result
"""),

            ("h2", "Порог нельзя зашивать в код"),
            ("p", "Порог зависит от освещения в классе, краски на полу и времени суток. Его находят "
                  "<b>калибровкой</b>: показать датчику «светло» и «темно», взять середину. "
                  "На свету 826, в тени 116 — порог 471. Зашьёте 500 — в тёмном классе «свет» везде; "
                  "зашьёте 700 — на солнце не увидите ничего."),

            ("h2", "Ультразвук и гистерезис"),
            ("p", "HC-SR04 измеряет время эха, звук идёт <b>дважды</b>: <b>d = v · t / 2</b>, "
                  "где v = 331,3 + 0,606 · T. Ближе 2 см эхо не успевает вернуться — робот «слепнет» "
                  "вплотную к стене. На границе линии помогает гистерезис: порог включения и выключения "
                  "разные (линия меньше 440, фон больше 560, между — как было)."),

            ("h2", "Шум и фильтры"),
            ("p", "Среднее по окну сглаживает, но запаздывает и «размазывает» выброс. Медиана выбрасывает "
                  "одиночные выбросы. Цена гладкости — задержка реакции: для быстрого робота окно 3–5."),
            ("table", [
                ["Данные", "Ошибка (RMSE)"],
                ["сырые показания", "2,29 см"],
                ["среднее по 5", "1,05 см"],
                ["медиана по 5", "0,51 см"],
            ], [200, 150]),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Датчик без обратной связи — это машинка на пульте. Робот потому и робот, "
                          "что <b>сравнивает</b> измеренное с нужным и поправляется. "
                          "Энкодер считает обороты, а не перемещение: на льду он соврёт.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Эхо вернулось через 12 мс. Какое расстояние? А при −10 °C?",
                "Сравните среднее по 3 и по 15: где ошибка меньше, а задержка больше?",
                "Сколько импульсов наберёт робот за 3 м при 960 импульсах на оборот?",
                "Придумайте, как калибровать датчик линии на переменном свете.",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Зачем нужен антидребезг? · Почему порог калибруют, а не зашивают? · "
                  "Почему энкодер не спасёт, если колесо буксует?"),
        ],
    }


def lesson_14():
    return {
        "kicker": "ЗАНЯТИЕ 14 · ЭЛЕКТРОНИКА",
        "title": "Сборка: провода, пайка, проверка",
        "right_top": "Блок 2. Начала электроники",
        "right_bottom": "≈ 50 минут",
        "lead": "Все узлы знаем по отдельности — теперь соединить. «Не работает» в 9 случаях из 10 "
                "означает плохой контакт, а не ошибку в коде.",
        "blocks": [
            ("h2", "Три способа соединить"),
            ("table", [
                ["Способ", "Когда", "Минус"],
                ["макетная плата", "прототип", "контакт пропадает"],
                ["пайка", "постоянная схема", "трудно переделывать"],
                ["разъёмы Dupont", "модули, датчики", "нужна обжимка"],
            ], [120, 140, 135]),
            ("p", "Правило кружка: <b>сначала макетка, потом пайка</b>. Паять имеет смысл только схему, "
                  "которая уже работает."),

            ("h2", "Цвета проводов — это язык"),
            ("table", [
                ["Цвет", "Что это"],
                ["красный", "плюс питания"],
                ["чёрный", "земля, минус"],
                ["жёлтый", "сигнал"],
                ["оранжевый", "3,3 В"],
            ], [110, 285]),
            ("p", "Все земли соединяются <b>вместе</b>: батареи, платы, драйвера, серво. "
                  "Если земля «висит» — сигнал не читается, датчики показывают случайные числа."),

            ("h2", "Мультиметр: четыре проверки до включения"),
            ("numbers", [
                "<b>Прозвонка</b>: нет короткого замыкания плюс—земля.",
                "<b>Полярность</b>: плюс батареи идёт на плюс платы.",
                "<b>Напряжение батареи</b>: вместо 7,4 В не 5,1 В.",
                "<b>Напряжение после драйвера</b>: растёт вместе с ШИМ.",
            ]),
            ("code", """
проверка                          измерено   итог
нет КЗ VCC-GND                      0,00 Ом  СТОП
полярность батареи                   7,42 В  ОК
батарея заряжена                     7,40 В  ОК
драйвер пропускает напряжение        7,05 В  ОК
земля общая у всех модулей           0,10 Ом  ОК
"""),

            ("h2", "Пайка и типичные ошибки"),
            ("p", "Греть надо <b>место пайки</b>, а не припой. Хорошая пайка блестит и держится; "
                  "матовая «сосулька» — холодная, контакт будет пропадать. Паяльник всегда в подставке, "
                  "питание отключено, помещение проветривается."),
            ("table", [
                ["Ошибка", "Симптом"],
                ["земля не общая", "датчики врут, сервы дёргаются"],
                ["сигнал и питание перепутаны", "модуль греется, плата перезагружается"],
                ["плохой контакт в макетке", "«то работает, то нет»"],
                ["мотор рядом с датчиком", "шум в показаниях"],
            ], [150, 245]),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("<b>Правило одного изменения.</b> Меняйте за раз одну вещь. Поменяли провод и код "
                          "одновременно — и не узнаете, что помогло.", ST["note"]),
                Paragraph("Порядок сборки: механика → питание → плата → <b>один</b> мотор → остальные узлы "
                          "по одному → датчики → всё вместе.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Нарисуйте схему своего робота и раскрасьте провода по правилам.",
                "Составьте пять проверок мультиметром именно для своей схемы.",
                "Робот перезагружается при старте моторов. Назовите три причины.",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Почему земля должна быть общей? · Как отличить хорошую пайку от плохой? · "
                  "Почему нельзя паять под напряжением?"),
        ],
    }


def lesson_15():
    return {
        "kicker": "ЗАНЯТИЕ 15 · ЭЛЕКТРОНИКА",
        "title": "Как робот едет по линии",
        "right_top": "Блок 2. Начала электроники",
        "right_bottom": "≈ 60 минут",
        "lead": "Между «прочитал датчики» и «поехал» лежит алгоритм управления. Его можно понять без "
                "железа: соберём модель робота в ноутбуке и сравним регуляторы.",
        "blocks": [
            ("h2", "Модель вместо железной платы"),
            ("p", "Состояние робота — три числа: <b>x, y</b> (где стоит) и <b>theta</b> (куда смотрит). "
                  "Датчики опрашиваются раз в 20 мс, моторы не меняют скорость мгновенно."),
            ("code", """
трасса: круг радиусом 40 см, линия 20 мм
робот : 0,3 м/с, 5 датчиков, инерция моторов 40 мс

ошибка = где линия: -2 (слева) ... +2 (справа)
поворот = kp * ошибка          <- П-регулятор
"""),

            ("h2", "Реле дёргается, П едет гладко"),
            ("p", "Релейный регулятор всегда даёт полный поворот: робот едет «змейкой». "
                  "П-регулятор подаёт команду пропорционально ошибке — плавно."),
            ("table", [
                ["Регулятор", "Максимум", "Коррекций"],
                ["реле", "3,5 мм", "86"],
                ["П, kp = 4", "0,6 мм", "0"],
            ], [130, 130, 135]),

            ("h2", "Настройка kp"),
            ("table", [
                ["kp", "Смещение на дуге", "Что происходит"],
                ["0,5", "28 мм", "не успевает довернуть"],
                ["1", "15 мм", "отстаёт, но держит"],
                ["4", "4 мм", "попадание в ритм"],
                ["16", "1 мм", "рыскает, руль перебарщивает"],
            ], [55, 130, 210]),
            ("p", "На дуге П-регулятор <b>всегда</b> немного отстаёт: чтобы ехать по кругу, нужен "
                  "постоянный поворот, а он выдаёт поворот только при ошибке. "
                  "<b>Смещение = нужный поворот / kp</b>."),
            ("code", """
0,3 м/с / 0,4 м = 0,75 рад/с нужно
при kp = 1 смещение 0,75 единицы = 15 мм
(в прогоне 14,6 мм — формула работает)
"""),

            ("h2", "Как это выглядит на Arduino"),
            ("code", """
float error = weighted / total;        // где линия
int correction = KP * error * 10;      // П-регулятор
int left  = constrain(BASE + correction, -255, 255);
int right = constrain(BASE - correction, -255, 255);
analogWrite(ENA, abs(left));
analogWrite(ENB, abs(right));
delay(20);                             // тот же период, что в модели
"""),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Маленький kp — уезжает с линии, большой — рыскает. Рабочее значение между ними, "
                          "и его находят <b>прогонами</b>, а не угадывают.", ST["note"]),
                Paragraph("И-часть убирает отставание на дуге, Д-часть гасит рыскание. Вместе — ПИД. "
                          "Но и ПИД не спасёт от плохих датчиков.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Измените порог реле с 0,05 на 0,2 — что стало с коррекциями?",
                "Найдите kp с минимальной средней ошибкой: проверьте 3, 4, 5, 6.",
                "Добавьте накопление ошибки (И-часть) и обнулите смещение на дуге.",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Почему реле дёргается? · Почему П-регулятор отстаёт на повороте? · "
                  "Что будет, если kp слишком большой?"),
        ],
    }


def lesson_16():
    return {
        "kicker": "ЗАНЯТИЕ 16 · ПРОЕКТ",
        "title": "Робот-линейщик с объездом",
        "right_top": "Блок 2. Начала электроники",
        "right_bottom": "≈ 90 минут",
        "lead": "Итог блока: проехать трассу по линии, объехать три препятствия, вернуться на линию "
                "и сдать протокол испытаний. Робот, который «где-то ездит», — не проект.",
        "blocks": [
            ("h2", "Критерии приёмки"),
            ("table", [
                ["№", "Критерий"],
                ["1", "проезжает трассу без помощи человека"],
                ["2", "объезжает все три препятствия"],
                ["3", "после объезда возвращается на линию (не дальше 2 см)"],
                ["4", "не теряет линию дольше 0,5 с"],
                ["5", "есть отчёт: схема, код, протокол испытаний"],
            ], [30, 365]),

            ("h2", "Спецификация"),
            ("table", [
                ["Узел", "Что берём", "₽"],
                ["плата и драйвер", "Arduino Nano + TB6612FNG", "800"],
                ["движение", "2 × TT 1:48, колёса 65 мм", "600"],
                ["датчики", "5 × TCRT5000 + HC-SR04", "500"],
                ["питание", "2 × 18650 с держателем", "700"],
                ["корпус и мелочь", "фанера, провода, стойки", "700"],
            ], [110, 175, 60]),

            ("h2", "Логика: конечный автомат"),
            ("p", "Три состояния описывают всё поведение. Такую логику проверяют <b>до</b> сборки — "
                  "таблицей ситуаций: «что увидел → что решил»."),
            ("table", [
                ["Состояние", "Что делает", "Когда переходит"],
                ["LINE", "едет по линии, П-регулятор", "препятствие ближе 25 см"],
                ["AVOID", "уходит влево и едет прямо", "препятствие позади"],
                ["RETURN", "ищет линию и возвращается", "линия под центром"],
                ["STOP", "стоит", "линия потеряна дольше 0,5 с"],
            ], [70, 165, 160]),

            ("h2", "Протокол испытаний"),
            ("table", [
                ["№", "Что проверяли", "Результат"],
                ["1", "моторы крутятся в одну сторону", "да / нет"],
                ["2", "датчики видят линию", "5 значений"],
                ["3", "дальномер меряет 20 см", "19–21 см"],
                ["4", "едет по прямой 2 м", "отклонение 2 см"],
                ["5", "объезжает коробку", "объехал"],
                ["6", "возвращается на линию", "за 0,6 с"],
                ["7", "круг целиком", "время ___ с"],
            ], [30, 235, 130]),
            ("note", [
                Paragraph("ЗАПОМНИТЕ", ST["note_head"]),
                Paragraph("Пункт, который «не проверяли», честно помечают <b>«не проверено»</b>. "
                          "Придуманный результат виден сразу: он не совпадает с видео. "
                          "Прогон в модели — не испытание: модель не знает про блики, стыки скотча "
                          "и проскальзывание колёс.", ST["note"]),
            ]),

            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Добавьте состояние TURN_RIGHT: слева стена ближе 20 см — объезжать справа.",
                "Поднимите порог объезда до 40 см — как изменились метрики?",
                "Придумайте поведение «поиск линии», если после объезда её не видно.",
            ]),
            ("h2", "Проверьте себя"),
            ("p", "Зачем критерии приёмки? · Почему логику проверяют до пайки? · "
                  "Чем протокол испытаний отличается от красивого видео?"),
        ],
    }


LESSONS_EL = [lesson_10, lesson_11, lesson_12, lesson_13, lesson_14, lesson_15, lesson_16]

ALL_LESSONS = LESSONS + LESSONS_EL

TOTAL_PAGES = len(ALL_LESSONS)
DOC_SUBTITLE = "Автономные транспортные системы · 14–16 лет"


# ---------------------------------------------------------------------------
# Сборка PDF
# ---------------------------------------------------------------------------

def make_document(path: Path, lessons, subtitle=DOC_SUBTITLE):
    global TOTAL_PAGES

    TOTAL_PAGES = len(lessons)
    doc = BaseDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=MARGIN_X, rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP, bottomMargin=MARGIN_BOTTOM,
        title="Автономные транспортные системы — раздаточные листы",
        author="Курс «Автономные транспортные системы»",
    )
    frame = Frame(
        MARGIN_X, MARGIN_BOTTOM,
        PAGE_W - 2 * MARGIN_X,
        PAGE_H - MARGIN_TOP - MARGIN_BOTTOM,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
        id="page",
    )
    doc.addPageTemplates([PageTemplate(id="lesson", frames=[frame], onPage=footer)])

    width = PAGE_W - 2 * MARGIN_X
    story = []
    for index, builder in enumerate(lessons):
        story.extend(build_lesson(builder(), width))
        if index != len(lessons) - 1:
            story.append(PageBreak())

    doc.build(story)
    return doc


def count_pages(path: Path) -> int:
    """Считает страницы в готовом PDF по объектам /Type /Page."""
    import re

    return len(re.findall(rb"/Type\s*/Page[^s]", path.read_bytes()))


def pages_per_lesson(lessons) -> list:
    """Собирает каждый лист отдельно и сообщает, сколько страниц он занял."""
    import shutil

    width = PAGE_W - 2 * MARGIN_X
    result = []

    # Временная папка — рядом с курсом: системный temp может быть недоступен.
    tmp = ROOT / "work" / "_pdfcheck"
    tmp.mkdir(parents=True, exist_ok=True)
    target = tmp / "one.pdf"

    try:
        for builder in lessons:
            doc = BaseDocTemplate(
                str(target), pagesize=A4,
                leftMargin=MARGIN_X, rightMargin=MARGIN_X,
                topMargin=MARGIN_TOP, bottomMargin=MARGIN_BOTTOM,
            )
            frame = Frame(
                MARGIN_X, MARGIN_BOTTOM,
                PAGE_W - 2 * MARGIN_X, PAGE_H - MARGIN_TOP - MARGIN_BOTTOM,
                leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0, id="page",
            )
            doc.addPageTemplates([PageTemplate(id="lesson", frames=[frame])])
            doc.build(build_lesson(builder(), width))
            result.append(count_pages(target))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    return result


def check(name: str, lessons, start: int = 0) -> bool:
    """Собирает PDF и проверяет, что каждый лист занимает ровно одну страницу."""
    path = OUT / name
    make_document(path, lessons)

    pages = count_pages(path)
    size_kb = path.stat().st_size / 1024
    print(f"{path.name}: {pages} страниц, {size_kb:.0f} КБ")

    per_lesson = pages_per_lesson(lessons)
    bad = [(start + index, count) for index, count in enumerate(per_lesson) if count != 1]

    if bad:
        print()
        print("Эти листы не помещаются на одну страницу:")
        for index, count in bad:
            print(f"  занятие {index:02d}: {count} стр. — сократите текст")
        return False

    print("Каждый лист занимает ровно одну страницу A4.")
    return True


def main():
    register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)

    ok = check("handouts_A4.pdf", ALL_LESSONS)
    print()
    ok = check("handouts_A4_el.pdf", LESSONS_EL, start=10) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
