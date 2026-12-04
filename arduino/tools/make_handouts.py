r"""Собирает раздаточные листы к модулю «Робот на Arduino».

Что получается::

    arduino/docs/handouts/handouts_A4.pdf   — 10 листов, один на занятие
    arduino/docs/handouts/lesson_XX.pdf     — по одному листу отдельно

Запуск (из папки курса)::

    .\.venv\Scripts\python.exe arduino\tools\make_handouts.py

Печать: A4, книжная ориентация, поля «как есть», масштаб 100%.
Листы рассчитаны на чёрно-белую печать: цвет только акцентный.

Скрипт проверяет, что каждый лист занимает ровно одну страницу, и
останавливается с ошибкой, если текст перестал помещаться.
"""

from __future__ import annotations

import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import registerFontFamily
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Flowable, Frame, KeepTogether,
                                PageBreak, PageTemplate, Paragraph, Spacer,
                                Table, TableStyle)

ROOT = Path(__file__).resolve().parent.parent          # .../arduino
OUT = ROOT / "docs" / "handouts"

TOTAL_PAGES = 10
DOC_SUBTITLE = ("Робот на Arduino · Uno R4 WiFi и Mega 2560 · "
                "блок «Датчики и механизмы»")

# ---------------------------------------------------------------------------
# Шрифты
# ---------------------------------------------------------------------------

FONT_DIR = Path(r"C:\Windows\Fonts")

FONTS = {
    "Arial": "arial.ttf",
    "Arial-Bold": "arialbd.ttf",
    "Arial-Italic": "ariali.ttf",
    "Consolas": "consola.ttf",
    "Consolas-Bold": "consolab.ttf",
}


def register_fonts() -> None:
    for name, filename in FONTS.items():
        path = FONT_DIR / filename
        if not path.exists():
            raise SystemExit(f"не найден шрифт {path}")
        pdfmetrics.registerFont(TTFont(name, str(path)))

    registerFontFamily("Arial", normal="Arial", bold="Arial-Bold",
                       italic="Arial-Italic", boldItalic="Arial-Bold")
    registerFontFamily("Consolas", normal="Consolas", bold="Consolas-Bold",
                       italic="Consolas", boldItalic="Consolas-Bold")


# ---------------------------------------------------------------------------
# Оформление
# ---------------------------------------------------------------------------

ACCENT = colors.HexColor("#1F4E79")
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


def styles() -> dict[str, ParagraphStyle]:
    base = dict(fontName="Arial", textColor=TEXT, alignment=TA_LEFT)
    return {
        "lead": ParagraphStyle("lead", fontSize=9.4, leading=12.4, spaceAfter=4, **base),
        "h2": ParagraphStyle("h2", fontName="Arial-Bold", fontSize=9.8, leading=12,
                             textColor=ACCENT, spaceBefore=5, spaceAfter=2.5),
        "body": ParagraphStyle("body", fontSize=8.9, leading=11.6, spaceAfter=2.5, **base),
        "bullet": ParagraphStyle("bullet", fontSize=8.9, leading=11.6, leftIndent=9,
                                 bulletIndent=1.5, spaceAfter=1.8, **base),
        "num": ParagraphStyle("num", fontSize=8.9, leading=11.6, leftIndent=12,
                              bulletIndent=1, spaceAfter=2.4, **base),
        "note": ParagraphStyle("note", fontSize=8.7, leading=11.2, **base),
        "small": ParagraphStyle("small", fontName="Arial", fontSize=7.6, leading=9.8,
                                textColor=MUTED, alignment=TA_LEFT),
    }


ST = styles()


# ---------------------------------------------------------------------------
# Свои блоки
# ---------------------------------------------------------------------------

class CodeBlock(Flowable):
    """Кусок кода на светлой подложке с полосой слева."""

    def __init__(self, code, width):
        super().__init__()
        self.lines = code.strip("\n").split("\n")
        self.width = width
        self.font_size = 7.4
        self.leading = 9.3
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
        text = canvas.beginText(self.padding + 3,
                                self.height - self.padding - self.leading + 2)
        text.setLeading(self.leading)
        for line in self.lines:
            text.textLine(line.replace("\t", "    "))
        canvas.drawText(text)
        canvas.restoreState()


class NoteBox(Flowable):
    """Рамка «Запомните»."""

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
    """Шапка листа."""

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
    return [Paragraph(
        f"<font name='Arial-Bold' color='#1F4E79'>{n}.</font>&nbsp;{item}",
        ST["num"]) for n, item in enumerate(items, start=1)]


def h2(text):
    return Paragraph(text, ST["h2"])


def note(text):
    return ("note", [Paragraph(text, ST["note"])])


def build_lesson(lesson, width):
    flow = [Header(lesson["kicker"], lesson["title"], lesson["right_top"],
                   lesson["right_bottom"], width), Spacer(1, 5)]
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
            rows, widths = block[1], block[2]
            table = Table(rows, colWidths=widths)
            table.setStyle(TableStyle([
                ("FONTNAME", (0, 0), (-1, -1), "Arial"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.0),
                ("LEADING", (0, 0), (-1, -1), 10.0),
                ("TEXTCOLOR", (0, 0), (-1, -1), TEXT),
                ("BACKGROUND", (0, 0), (-1, 0), ACCENT_LIGHT),
                ("FONTNAME", (0, 0), (-1, 0), "Arial-Bold"),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("TOPPADDING", (0, 0), (-1, -1), 2.4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2.4),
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
        "kicker": "ЗАНЯТИЕ 0 · ПЕРВЫЙ СКЕТЧ",
        "title": "Плата, IDE и первый скетч",
        "right_top": "Модуль «Робот на Arduino»",
        "right_bottom": "≈ 30 минут",
        "lead": "Микроконтроллер — маленький компьютер без экрана и клавиатуры. "
                "Программа у него одна и крутится вечно: setup() один раз, "
                "loop() бесконечно.",
        "blocks": [
            ("h2", "Две платы модуля"),
            ("table", [
                ["", "Uno R4 WiFi", "Mega 2560"],
                ["Процессор", "RA4M1, 48 МГц, 32 бита", "ATmega2560, 16 МГц, 8 бит"],
                ["RAM", "32 КБ", "8 КБ"],
                ["Выводы", "14 цифровых, 6 аналоговых", "54 цифровых, 16 аналоговых"],
                ["WiFi", "есть", "нет"],
                ["int", "4 байта", "2 байта"],
            ], [90, 190, 190]),
            ("h2", "Скелет любого скетча"),
            ("code", "void setup() {\n"
                     "  Serial.begin(9600);           // открыть порт\n"
                     "  pinMode(LED_BUILTIN, OUTPUT); // вывод 13 — выход\n"
                     "}\n"
                     "\n"
                     "void loop() {\n"
                     "  digitalWrite(LED_BUILTIN, HIGH);  // 5 В — горит\n"
                     "  delay(500);\n"
                     "  digitalWrite(LED_BUILTIN, LOW);   // 0 В — погас\n"
                     "  delay(500);\n"
                     "}"),
            ("h2", "Как залить"),
            ("numbers", [
                "Файл → Открыть → <font name='Consolas' size='7.6'>arduino/sketches/u00_blink/u00_blink.ino</font>",
                "Выбрать плату и порт в двух списках вверху окна",
                "Нажать <b>→</b> (Загрузить) и дождаться «Загрузка завершена»",
                "Открыть монитор порта и поставить скорость <b>9600</b>",
            ]),
            note("<b>Порт занят.</b> Пока открыт монитор порта или ноутбук держит "
                 "соединение, загрузка сорвётся. Закройте монитор и выполните "
                 "<font name='Consolas' size='7.6'>board.close()</font>."),
            ("h2", "Проверьте себя"),
            ("numbers", [
                "Сколько раз выполнится setup() за час работы?",
                "Почему на Mega число 40000 в переменной int — плохая идея?",
                "Что значит скорость порта 9600?",
            ]),
        ],
    }


def lesson_01():
    return {
        "kicker": "ЗАНЯТИЕ 1 · ЦИФРОВОЙ ВХОД",
        "title": "Кнопка, дребезг и события",
        "right_top": "Кнопка 2 · светодиод 3 · биппер 4",
        "right_bottom": "≈ 45 минут",
        "lead": "Кнопка — самый простой датчик и самый коварный: одно нажатие "
                "плата читает как пять. Сегодня мы это вылечим и научимся "
                "превращать нажатие в событие.",
        "blocks": [
            ("h2", "Схема"),
            ("code", "пин 2 ──── кнопка ──── GND        (подтяжка внутри платы)\n"
                     "пин 3 ──── 220 Ом ──── светодиод ──── GND\n"
                     "пин 4 ──── биппер (+)      биппер (−) ──── GND"),
            ("h2", "Почему нажатие — это LOW"),
            ("p", "С <font name='Consolas' size='7.6'>INPUT_PULLUP</font> пин через "
                  "резистор внутри платы соединён с +5 В. Не нажата — читаем "
                  "<b>HIGH</b>. Нажали — пин соединился с GND, читаем <b>LOW</b>. "
                  "Это сбивает с толку в первый день: «нажал, а там 0»."),
            ("h2", "Дребезг и как его победить"),
            ("p", "Металлическая пластинка отскакивает 5–20 мс, и плата успевает "
                  "насчитать несколько нажатий. Лечится программно: считаем "
                  "нажатием только то состояние, что продержалось дольше 30 мс."),
            ("code", "if (reading != buttonLastRead) {\n"
                     "  lastChangeMs = millis();      // запомнили момент\n"
                     "  buttonLastRead = reading;\n"
                     "}\n"
                     "if ((millis() - lastChangeMs) > 30 &&\n"
                     "    reading != buttonStable) {\n"
                     "  buttonStable = reading;       // это настоящее нажатие\n"
                     "}"),
            note("<b>Почему не delay(30)?</b> delay останавливает всю программу. "
                 "Пока «спим», робот не читает датчики и не слушает команды. "
                 "Правильный приём — запомнить время и сравнивать с millis()."),
            ("h2", "Состояние и событие"),
            ("p", "<font name='Consolas' size='7.6'>BTN 1</font> — состояние, его "
                  "шлют постоянно. <font name='Consolas' size='7.6'>E,15234,BTN,1</font> "
                  "— событие, оно приходит только когда что-то изменилось. "
                  "События и есть журнал робота: по нему видно, что было в "
                  "15 234-й миллисекунде."),
            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Сделайте «светофор»: три светодиода, каждое нажатие переключает цвет.",
                "Добавьте событие LONG: кнопку держат дольше секунды.",
                "Объясните, почему delay(500) внутри loop() мешает роботу ехать.",
            ]),
            ("h2", "Проверьте себя"),
            ("numbers", [
                "Почему при INPUT_PULLUP нажатая кнопка читается как LOW?",
                "Что будет, если убрать проверку дребезга?",
                "Сколько событий придёт за одно нажатие и отпускание?",
            ]),
        ],
    }


def lesson_02():
    return {
        "kicker": "ЗАНЯТИЕ 2 · АНАЛОГОВЫЙ ВХОД",
        "title": "Свет: АЦП, шум и калибровка",
        "right_top": "Фоторезистор на A0",
        "right_bottom": "≈ 45 минут",
        "lead": "АЦП превращает напряжение в число. 10 бит — это 1024 ступени "
                "по 4,9 мВ. Дальше всё просто: чем светлее, тем больше число — "
                "но только после калибровки.",
        "blocks": [
            ("h2", "Схема: делитель напряжения"),
            ("code", "+5В ──── фоторезистор ────┬──── A0\n"
                     "                        │\n"
                     "                     10 кОм\n"
                     "                        │\n"
                     "                       GND"),
            ("h2", "Ступени АЦП"),
            ("table", [
                ["Напряжение", "Отсчёт (10 бит)"],
                ["0 В", "0"],
                ["2,5 В", "512"],
                ["5 В", "1023"],
            ], [200, 270]),
            ("p", "У Uno R4 WiFi АЦП умеет 14 бит "
                  "(<font name='Consolas' size='7.6'>analogReadResolution(14)</font>), "
                  "у Mega — жёстко 10 бит. Мы держим 10 бит на обеих платах, "
                  "иначе пороги съедут в 16 раз."),
            ("h2", "Шум: почему нужен средний"),
            ("code", "int readLightRaw() {\n"
                     "  long sum = 0;\n"
                     "  for (int i = 0; i < 8; i++) {\n"
                     "    sum += analogRead(PIN_LIGHT);\n"
                     "    delay(2);\n"
                     "  }\n"
                     "  return (int)(sum / 8);\n"
                     "}"),
            ("h2", "Гистерезис: два порога вместо одного"),
            ("p", "Простое сравнение на границе «дребезжит»: значение колеблется "
                  "29–31, и реле щёлкает сотни раз. Два порога решают проблему: "
                  "включаемся ниже 28, выключаемся выше 34, между ними — ничего "
                  "не меняем."),
            note("<b>Правило.</b> Одиночный замер аналогового датчика почти всегда "
                 "плохой. Усредняйте 4–16 раз. Но 8 замеров с delay(2) — это 16 мс, "
                 "за которые робот проедет 3 мм."),
            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Соберите ночник: ниже 20 % — светодиод горит, выше 30 % — гаснет.",
                "Добавьте в телеметрию сырые отсчёты рядом с процентами.",
                "Замерьте свой датчик в темноте и на подоконнике, запишите числа.",
            ]),
            ("h2", "Проверьте себя"),
            ("numbers", [
                "Сколько ступеней у 10-битного АЦП?",
                "Почему порог без гистерезиса дребезжит?",
                "Что будет, если на R4 включить 14 бит, а порог оставить 500?",
            ]),
        ],
    }


def lesson_03():
    return {
        "kicker": "ЗАНЯТИЕ 3 · ИСПОЛНИТЕЛЬНЫЕ МЕХАНИЗМЫ",
        "title": "ШИМ и мотор: мёртвая зона",
        "right_top": "L298N: ENA 9, IN1 7, IN2 8",
        "right_bottom": "≈ 45 минут",
        "lead": "Вывод платы даёт 20 мА, мотору нужно 500. Между ними — драйвер. "
                "А ещё мотор не крутится от маленькой команды: сначала надо "
                "преодолеть трение.",
        "blocks": [
            ("h2", "Зачем драйвер"),
            ("p", "L298N — усилитель: плата подаёт слабый сигнал, драйвер включает "
                  "сильный ток от батареи. <b>GND платы и GND драйвера обязательно "
                  "соединяются</b>, иначе сигналы «не понимают» друг друга."),
            ("h2", "Схема"),
            ("code", "плата 9  ──── ENA   (ШИМ, скорость)\n"
                     "плата 7  ──── IN1   ┐\n"
                     "плата 8  ──── IN2   ┘ направление\n"
                     "GND платы ─── GND драйвера\n"
                     "+12V драйвера ─── батарея"),
            ("h2", "Как ШИМ делает «медленно»"),
            ("code", "255:  ‾‾‾‾‾‾‾‾‾‾‾‾   всегда включён   полный газ\n"
                     "128:  ‾‾‾___‾‾‾___‾‾‾   половину времени\n"
                     " 64:  ‾_____‾_____‾__   четверть времени\n"
                     "  0:  ______________   стоит"),
            ("h2", "Мёртвая зона"),
            ("p", "При малом ШИМ мотор гудит, но не крутится: напряжения не хватает "
                  "на трение. Обычно это 30–60 из 255. Поэтому команда "
                  "<font name='Consolas' size='7.6'>M 20 20</font> не заставит "
                  "робота ехать медленно — он просто не поедет."),
            ("code", "if (speed > 0 && speed < MOTOR_MIN_PWM) {\n"
                     "  speed = MOTOR_MIN_PWM;   // поднимаем до рабочей\n"
                     "}"),
            ("table", [
                ["Команда", "0–39", "40", "100", "150", "255"],
                ["Скорость, см/с", "0", "4", "11", "16", "28"],
            ], [110, 70, 70, 70, 70, 70]),
            note("<b>Как найти свою зону:</b> поднимите робота на подставку "
                 "(колёса в воздухе), шлите PWM 20, 30, 40, 50… и слушайте, "
                 "при каком значении мотор начнёт уверенно крутиться."),
            ("h2", "Направление"),
            ("table", [
                ["IN1", "IN2", "Что делает мотор"],
                ["HIGH", "LOW", "вперёд"],
                ["LOW", "HIGH", "назад"],
                ["LOW", "LOW", "свободно катится"],
                ["HIGH", "HIGH", "тормозит"],
            ], [70, 70, 250]),
            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Найдите мёртвую зону своего мотора, запишите число.",
                "Замерьте путь за 2 секунды на команде 150.",
                "Сделайте «вежливый старт»: 300 мс на 60, потом на 150.",
            ]),
            ("h2", "Проверьте себя"),
            ("numbers", [
                "Почему мотор нельзя подключить к выводу напрямую?",
                "Что будет, если забыть общий GND?",
                "Чем LOW/LOW отличается от HIGH/HIGH?",
            ]),
        ],
    }


def lesson_04():
    return {
        "kicker": "ЗАНЯТИЕ 4 · ДАЛЬНОМЕР",
        "title": "Расстояние звуком и сервопривод",
        "right_top": "HC-SR04: TRIG 6, ECHO 5 · серво 11",
        "right_bottom": "≈ 45 минут",
        "lead": "Ультразвук измеряет расстояние эхом. Один замер врёт, три — "
                "уже нет. А сервопривод даёт датчику «шею», и робот начинает "
                "смотреть по сторонам.",
        "blocks": [
            ("h2", "Как считается расстояние"),
            ("code", "TRIG ──┐ 10 мкс\n"
                     "       └────\n"
                     "ECHO ──────┐         ┌────\n"
                     "           └─────────┘\n"
                     "           |← эхо, мкс →|   делим на 58 → см"),
            ("p", "Скорость звука 343 м/с — это 29 мкс на сантиметр в одну сторону. "
                  "Звук идёт туда и обратно, значит 58 мкс на сантиметр пути."),
            ("code", "digitalWrite(PIN_TRIG, HIGH);\n"
                     "delayMicroseconds(10);\n"
                     "digitalWrite(PIN_TRIG, LOW);\n"
                     "unsigned long us = pulseIn(PIN_ECHO, HIGH, 30000UL);\n"
                     "int cm = us / 58;      // 0 — эха не было"),
            ("h2", "Медиана вместо среднего"),
            ("p", "Ультразвук врёт на мягком, на наклонном и рядом со вторым "
                  "дальномером. Три замера и медиана отбрасывают «дикий» выброс "
                  "целиком, а среднее — тянет результат за собой."),
            ("code", "raw = [30, 31, 29, 400, 30]\n"
                     "среднее = 104 см   ← ошибка в три раза\n"
                     "медиана = 30 см    ← правильно"),
            ("h2", "Сервопривод"),
            ("code", "#include <Servo.h>\n"
                     "Servo head;\n"
                     "head.attach(11);\n"
                     "head.write(90);   // 1,5 мс — середина"),
            note("<b>На Mega библиотека Servo занимает таймер.</b> После attach() "
                 "перестаёт работать analogWrite на 44–46. На Uno R4 WiFi такой "
                 "проблемы нет."),
            ("h2", "Веер препятствий"),
            ("code", "SCAN  →  0°: 38 см   45°: 141 см   90°: 100 см\n"
                     "          135°: 63 см  180°: 28 см"),
            ("p", "Слева и справа далеко, прямо близко — препятствие по курсу. "
                  "Так выглядит простейшее планирование по трём направлениям."),
            ("h2", "Проверьте себя"),
            ("numbers", [
                "Почему делим на 58, а не на 29?",
                "Что вернёт pulseIn, если эха не было?",
                "Чем медиана из трёх лучше одного замера?",
                "Чем опасен pulseIn для едущего робота?",
            ]),
            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Поставьте книгу под углом 45° — что покажет дальномер?",
                "Сделайте «радар»: 13 замеров от 0° до 180° шагом 15°.",
            ]),
        ],
    }


def lesson_05():
    return {
        "kicker": "ЗАНЯТИЕ 5 · ШИНА I2C",
        "title": "Два провода на весь робот",
        "right_top": "Дисплей 1602 + PCF8574",
        "right_bottom": "≈ 45 минут",
        "lead": "I2C — это SDA и SCL: данные и такт. На двух проводах живут "
                "десятки устройств, у каждого свой адрес. Сегодня мы их найдём "
                "и выведем текст на экран.",
        "blocks": [
            ("h2", "Подключение"),
            ("table", [
                ["Модуль", "Uno R4 WiFi", "Mega 2560"],
                ["SDA", "A4", "20"],
                ["SCL", "A5", "21"],
                ["VCC / GND", "5V / GND", "5V / GND"],
            ], [120, 160, 160]),
            note("<b>На Mega это не A4 и A5!</b> Классические A4/A5 там тоже есть, "
                 "но I2C выведен на отдельные выводы 20 и 21. Wire.begin() сам "
                 "берёт правильные, поэтому в скетче плата не упоминается."),
            ("h2", "Сканер адресов"),
            ("code", "for (uint8_t addr = 1; addr < 127; addr++) {\n"
                     "  Wire.beginTransmission(addr);\n"
                     "  if (Wire.endTransmission() == 0) {\n"
                     "    Serial.print(\"I2C 0x\");\n"
                     "    Serial.println(addr, HEX);\n"
                     "  }\n"
                     "}"),
            ("p", "Адрес дисплея — 0x27 или 0x3F, зависит от переходника. "
                  "Сканер отвечает только «кто-то дома», но не «кто именно»."),
            ("h2", "Дисплей 1602: четыре бита данных"),
            ("table", [
                ["Бит PCF8574", "Что значит"],
                ["P0", "RS: 0 — команда, 1 — символ"],
                ["P1", "RW: всегда 0, только запись"],
                ["P2", "E: строб, 1→0 записывает полбайта"],
                ["P3", "подсветка"],
                ["P4–P7", "D4–D7, старшие четыре бита"],
            ], [110, 330]),
            ("code", "lcdCommand(0x28);  // 4 бита, 2 строки\n"
                     "lcdCommand(0x0C);  // экран включён\n"
                     "lcdCommand(0x06);  // курсор вправо\n"
                     "lcdCommand(0x01);  // очистить"),
            note("<b>Кириллицы на 1602 нет.</b> Пишите privet, а не привет. "
                 "Русский шрифт возможен, но его надо заливать в знакогенератор "
                 "дисплея отдельно."),
            ("h2", "Почему I2C «зависает»"),
            ("bullets", [
                "перепутаны SDA и SCL — поменять местами, шина не сгорит",
                "нет питания на модуле — измерить 5 В на VCC",
                "на Mega взяли A4/A5 вместо 20/21",
                "длинные провода — снизить частоту: Wire.setClock(100000)",
            ]),
            ("h2", "Проверьте себя"),
            ("numbers", [
                "Сколько проводов нужно на десять устройств I2C?",
                "Зачем дисплею два приёма на один символ?",
                "Почему на Mega нельзя брать A4 и A5?",
            ]),
        ],
    }


def lesson_06():
    return {
        "kicker": "ЗАНЯТИЕ 6 · ДВИЖЕНИЕ",
        "title": "Два мотора, повороты и путь",
        "right_top": "ENA 9, IN1 7, IN2 8 · ENB 10, IN3 12, IN4 13",
        "right_bottom": "≈ 45 минут",
        "lead": "Дифференциальный привод: два колеса по бокам решают и руль, "
                "и газ. Сегодня робот поедет прямо, повернёт и научится считать "
                "пройденный путь.",
        "blocks": [
            ("h2", "Четыре режима"),
            ("table", [
                ["Левый", "Правый", "Что получается"],
                ["вперёд", "вперёд", "едет прямо"],
                ["вперёд", "медленнее", "плавный поворот вправо"],
                ["вперёд", "назад", "разворот на месте"],
                ["назад", "назад", "едет назад"],
            ], [110, 110, 220]),
            ("h2", "Почему робот уезжает в сторону"),
            ("p", "Два «одинаковых» мотора крутятся по-разному: трение, шестерни, "
                  "диаметр колеса. Робот едет прямо два метра, потом уходит в дугу. "
                  "Лечится поправкой TRIM: скорость одного мотора умножается "
                  "на коэффициент."),
            ("code", "applyMotor(PIN_ENB, PIN_IN3, PIN_IN4, speedRight, trim);\n"
                     "// TRIM 1.05 — правый мотор на 5 % быстрее"),
            note("<b>Как подобрать TRIM.</b> Робот ушёл вправо — правый мотор "
                 "быстрее, TRIM уменьшаем (0.95). Подбирайте шагом 0,02, пока "
                 "за 2 метра уход не станет меньше 10 см."),
            ("h2", "Одометрия без энкодеров"),
            ("code", "путь    = скорость × время\n"
                     "поворот = разница скоростей × время × коэффициент"),
            ("p", "Это грубо: если робот забуксовал, он «насчитает» лишние "
                  "сантиметры. Но для учебных задач хватает. Скетч отдаёт "
                  "накопленное по команде ODO."),
            ("h2", "Поворот на месте"),
            ("code", "M -130 130        // моторы в разные стороны\n"
                     "// 120 °/с при полной разнице => 90° ≈ 0,75 с"),
            ("h2", "Попробуйте сами"),
            ("numbers", [
                "Замерьте CM_PER_SECOND_AT_255: M 255 255 на 2 секунды и рулетка.",
                "Замерьте DEG_PER_SECOND_AT_255: разворот на 180° и время.",
                "Напишите план «объехать круг» из 12 поворотов по 30°.",
            ]),
            ("h2", "Проверьте себя"),
            ("numbers", [
                "Как развернуться на месте, не сдвинувшись?",
                "Почему одинаковые моторы едут по-разному?",
                "Что будет с одометрией, если робот забуксует?",
            ]),
        ],
    }


def lesson_07():
    return {
        "kicker": "ЗАНЯТИЕ 7 · АВТОМАТ",
        "title": "Робот объезжает препятствия",
        "right_top": "Моторы + дальномер + биппер",
        "right_bottom": "≈ 60 минут",
        "lead": "«Если близко — назад» не работает: робот дёргается у стены. "
                "Работает конечный автомат: несколько состояний и понятные "
                "правила перехода между ними.",
        "blocks": [
            ("h2", "Почему простое «если» дёргается"),
            ("code", "if (dist < 25) назад(); else вперёд();\n"
                     "// 50 мс спустя решение принимается заново —\n"
                     "// подъехал, отъехал, подъехал, отъехал…"),
            ("h2", "Состояния"),
            ("table", [
                ["Состояние", "Что делает", "Когда уходит дальше"],
                ["DRIVE", "едет вперёд", "увидел препятствие ближе порога"],
                ["STOP", "стоит, пищит", "через 200 мс"],
                ["BACK", "отъезжает назад", "через 500 мс или путь свободен"],
                ["TURN", "разворачивается", "через 800 мс"],
            ], [90, 130, 230]),
            ("h2", "Как это выглядит в коде"),
            ("code", "void driveStep(int dist) {\n"
                     "  switch (state) {\n"
                     "    case ST_DRIVE:\n"
                     "      if (dist < threshold) {\n"
                     "        setMotors(0, 0);\n"
                     "        setState(ST_STOP);\n"
                     "      }\n"
                     "      break;\n"
                     "    case ST_STOP:\n"
                     "      if (millis() - stateSince > 200) {\n"
                     "        setMotors(-120, -120);\n"
                     "        setState(ST_BACK);\n"
                     "      }\n"
                     "      break;\n"
                     "  }\n"
                     "}"),
            note("<b>stateSince — время входа в состояние.</b> Все таймеры "
                 "считаются от него, поэтому состояние ведёт себя одинаково "
                 "при каждом входе."),
            ("h2", "Подбор порога"),
            ("table", [
                ["Порог", "20 см", "25 см", "30 см", "45 см", "55 см"],
                ["Мин. дистанция", "19", "24", "27", "13", "19"],
                ["Событий OBSTACLE", "4", "4", "5", "7", "8"],
            ], [110, 70, 70, 70, 70, 70]),
            ("p", "Маленький порог — тормозит поздно. Большой — дёргается и на "
                  "развороте утыкается в другое препятствие. Золотая середина "
                  "для учебного робота — около 30 см."),
            ("h2", "Проверьте себя"),
            ("numbers", [
                "Почему без состояний робот дёргается?",
                "Зачем в STOP что-то ждать, если можно сразу назад?",
                "Что будет, если из TURN никогда не выходить?",
            ]),
        ],
    }


def lesson_08():
    return {
        "kicker": "ЗАНЯТИЕ 8 · ПРОТОКОЛ",
        "title": "Команды, телеметрия, события",
        "right_top": "Одна прошивка на все задачи",
        "right_bottom": "≈ 60 минут",
        "lead": "У настоящего робота прошивка одна: она умеет всё, а меняется "
                "только программа на компьютере. Для этого нужен договор — "
                "протокол из текстовых строк.",
        "blocks": [
            ("h2", "Четыре вида строк"),
            ("table", [
                ["Начало", "Что это", "Кто читает"],
                ["T,", "телеметрия: числа сейчас", "графики, журнал"],
                ["E,", "событие: что-то случилось", "журнал, отладка"],
                ["OK / ERR", "ответ на команду", "программа ждёт ответа"],
                ["#", "служебная строка", "человек глазами"],
            ], [80, 190, 180]),
            ("h2", "Строка телеметрии"),
            ("code", "T,15234,42,512,150,150,AUTO,DRIVE\n"
                     "  │     │  │   │   │   └─ режим\n"
                     "  │     │  │   │   └───── правый мотор\n"
                     "  │     │  │   └───────── левый мотор\n"
                     "  │     │  └───────────── свет, 0..100\n"
                     "  │     └──────────────── дистанция, см\n"
                     "  └────────────────────── время с включения, мс"),
            ("h2", "Команды"),
            ("code", "PING                 → PONG uno-r4-wifi u08 1.0\n"
                     "M 150 150            → OK M 150 150\n"
                     "MODE AUTO            → OK MODE AUTO\n"
                     "TH 30                → OK TH 30\n"
                     "STOP                 → OK STOP\n"
                     "STATUS               → T,15234,42,512,150,150,AUTO,DRIVE\n"
                     "T ON 200             → OK T ON 200"),
            note("<b>Одна команда — один ответ.</b> Если плата молчит, программа "
                 "не знает, дошло ли. Дождались OK — команда принята."),
            ("h2", "Журнал в CSV"),
            ("code", "board.send(\"MODE AUTO\")\n"
                     "rows = list(board.telemetry(seconds=15))\n"
                     "al.save_csv(rows, \"work/output/lesson08_log.csv\")"),
            ("p", "CSV открывается в Excel: время, дистанция, свет, моторы, "
                  "режим, состояние. По нему считают статистику и строят графики."),
            ("h2", "Почему протокол удобен"),
            ("bullets", [
                "скетч не меняется — новая программа на компьютере",
                "всё видно глазами в мониторе порта",
                "новая команда — это ещё один else if, старые работают",
                "ошибка видна сразу: ERR UNKNOWN XYZ — опечатка",
            ]),
            ("h2", "Проверьте себя"),
            ("numbers", [
                "Почему T и E начинаются с разных букв?",
                "Что делать программе, если пришёл ERR AUTO?",
                "Зачем сохранять журнал, если есть график?",
            ]),
        ],
    }


def lesson_09():
    return {
        "kicker": "ЗАНЯТИЕ 9 · WiFi И ПРОЕКТ",
        "title": "Пульт в браузере",
        "right_top": "Uno R4 WiFi · HTTP-сервер",
        "right_bottom": "≈ 60 минут",
        "lead": "Пока робот на проводе, он ездит на длину кабеля. С WiFi он "
                "ездит по всей комнате, а вы смотрите на него с телефона.",
        "blocks": [
            ("h2", "Три роли в сети"),
            ("table", [
                ["Режим", "Что делает плата", "Когда нужен"],
                ["клиент", "подключается к школьному WiFi", "обычный случай"],
                ["точка доступа", "создаёт сеть ROBOT-01", "WiFi нет"],
                ["сервер", "отвечает на http://адрес/", "всегда"],
            ], [100, 180, 170]),
            ("code", "#include <WiFiS3.h>\n"
                     "\n"
                     "WiFi.begin(\"CLASSROOM\", \"12345678\");\n"
                     "WiFiServer server(80);\n"
                     "server.begin();"),
            note("<b>Только 2,4 ГГц.</b> ESP32-S3 на плате не умеет 5 ГГц. "
                 "Если сеть «5G-only», плата её не увидит."),
            ("h2", "Цикл сервера"),
            ("code", "void loop() {\n"
                     "  WiFiClient client = server.available();\n"
                     "  if (client) {\n"
                     "    handleHttp(client);   // прочитать и ответить\n"
                     "  }\n"
                     "}"),
            ("p", "Внутри две ветки: страница (GET /) и команда "
                  "(GET /cmd?go=forward). Команда отвечает редиректом 303 "
                  "обратно на страницу — браузер сам её перезагружает, и вы "
                  "видите свежие числа."),
            ("h2", "Что на странице"),
            ("code", "Дистанция: 42 см\n"
                     "Свет: 61 %\n"
                     "Моторы: 150 / -120\n"
                     "[вперёд] [назад] [влево] [вправо] [стоп] [бип]"),
            ("h2", "Итоговый проект"),
            ("numbers", [
                "Едет и объезжает препятствия в режиме AUTO.",
                "Слушается пульта: вперёд, назад, влево, вправо, стоп, бип.",
                "Показывает состояние: дистанция, свет, скорости моторов.",
                "Пишет журнал: каждая команда и каждое препятствие.",
                "<b>Переживает потерю связи:</b> 5 секунд без команд — стоп.",
            ]),
            note("<b>Пункт 5 — самый забываемый.</b> Если телефон выйдет из зоны "
                 "WiFi во время движения, робот должен остановиться, а не "
                 "ехать в стену. Это проверяют на каждом проекте."),
            ("h2", "Проверьте себя"),
            ("numbers", [
                "Почему страница отвечает 303, а не отдаёт новую сразу?",
                "Что будет, если телефон выйдет из зоны WiFi?",
                "Чем точка доступа лучше школьной сети и чем хуже?",
            ]),
            ("h2", "Домашнее задание"),
            ("numbers", [
                "Допишите таймаут связи в скетч.",
                "Добавьте на страницу кнопки AUTO и STOP.",
                "Снимите видео: три препятствия, управление с телефона, стоп.",
            ]),
        ],
    }


LESSONS = [lesson_00, lesson_01, lesson_02, lesson_03, lesson_04,
           lesson_05, lesson_06, lesson_07, lesson_08, lesson_09]


# ---------------------------------------------------------------------------
# Сборка PDF
# ---------------------------------------------------------------------------

def make_document(path: Path, title: str) -> BaseDocTemplate:
    doc = BaseDocTemplate(
        str(path), pagesize=A4, title=title,
        leftMargin=MARGIN_X, rightMargin=MARGIN_X,
        topMargin=MARGIN_TOP, bottomMargin=MARGIN_BOTTOM,
        author="Курс «Робот на Arduino»",
    )
    frame = Frame(MARGIN_X, MARGIN_BOTTOM, PAGE_W - 2 * MARGIN_X,
                  PAGE_H - MARGIN_TOP - MARGIN_BOTTOM, id="body",
                  leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    doc.addPageTemplates([PageTemplate(id="lesson", frames=[frame],
                                       onPage=footer)])
    return doc


def build() -> int:
    register_fonts()
    OUT.mkdir(parents=True, exist_ok=True)
    width = PAGE_W - 2 * MARGIN_X

    problems = []

    for number, factory in enumerate(LESSONS):
        lesson = factory()
        single = OUT / f"lesson_{number:02d}.pdf"
        doc = make_document(single, f"Занятие {number}. {lesson['title']}")
        doc.build(build_lesson(lesson, width))
        if doc.page != 1:
            problems.append((number, doc.page))

    combined = OUT / "handouts_A4.pdf"
    doc = make_document(combined, "Робот на Arduino: раздаточные листы")
    flow = []
    for number, factory in enumerate(LESSONS):
        lesson = factory()
        flow.extend(build_lesson(lesson, width))
        if number < len(LESSONS) - 1:
            flow.append(PageBreak())
    doc.build(flow)

    print(f"собрано: {combined}  ({doc.page} страниц)")
    print(f"отдельные листы: {OUT}/lesson_00.pdf … lesson_09.pdf")

    if doc.page != TOTAL_PAGES:
        problems.append(("handouts_A4", doc.page))
    if problems:
        print("\nТЕКСТ НЕ ПОМЕЩАЕТСЯ:")
        for name, pages in problems:
            print(f"  {name}: {pages} стр. вместо 1")
        return 1
    print("все листы занимают ровно одну страницу")
    return 0


if __name__ == "__main__":
    sys.exit(build())
