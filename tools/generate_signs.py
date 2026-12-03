"""
Генератор учебного набора дорожных знаков.

Зачем он нужен:
    Тема курса — автономные транспортные системы, а один из главных навыков
    такого робота — узнать дорожный знак на кадре с камеры. Настоящие фотографии
    знаков трудно собрать в нужном количестве и трудно разметить, поэтому набор
    рисуется программно: у нас есть точная правильная разметка (какой знак и где).

Что получается:
    data/signs/<класс>/ref_XX.png      — эталонные снимки знака (по ним строим базу)
    data/signs/scenes/scene_XXX.jpg    — «кадр с камеры»: знак вклеен в настоящую
                                         фотографию под случайным углом и масштабом
    data/signs/scenes/answers.json     — правильные ответы для проверки

Запуск (из корня курса, при активированном venv):
    python tools/generate_signs.py
"""

from pathlib import Path
import json

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
DST = ROOT / "data" / "signs"
PHOTOS = ROOT / "data" / "demo"

SIZE = 128              # сторона эталонного знака в пикселях
REFS_PER_CLASS = 10     # сколько эталонных снимков на класс
SCENES = 12             # сколько "кадров с камеры" на класс
SEED = 20260101

CLASSES = ["stop", "speed40", "pedestrian", "children", "bike", "noentry"]

TITLES = {
    "stop": "Стоп",
    "speed40": "Ограничение 40",
    "pedestrian": "Пешеходный переход",
    "children": "Дети",
    "bike": "Велосипедная дорожка",
    "noentry": "Въезд запрещён",
}


# --------------------------------------------------------------------------
# рисование самих знаков
# --------------------------------------------------------------------------

def _canvas(size=SIZE):
    return np.full((size, size, 3), 245, np.uint8)


def _octagon(size, margin):
    c = size / 2
    r = size / 2 - margin
    points = []
    for k in range(8):
        a = np.pi / 8 + k * np.pi / 4
        points.append([int(c + r * np.cos(a)), int(c + r * np.sin(a))])
    return np.array(points, np.int32)


def _circle_mask(size, radius, center=None):
    mask = np.zeros((size, size), np.uint8)
    c = center or (size // 2, size // 2)
    cv2.circle(mask, c, int(radius), 255, -1)
    return mask


def draw_sign(kind, size=SIZE, rng=None):
    """Рисует знак нужного типа. Возвращает изображение BGR размером size x size.

    Сам знак занимает примерно 70% кадра: у ORB есть «слепая зона» у краёв, и
    если рисовать вплотную к границе, особых точек не останется вовсе.
    """
    rng = rng or np.random.default_rng(0)
    inner = int(size * 0.70)
    shape = _draw_shape(kind, inner, rng)

    plate = np.full((size, size, 3), 232, np.uint8)
    offset = (size - inner) // 2
    plate[offset:offset + inner, offset:offset + inner] = shape

    return _add_texture(plate, rng)


def _draw_shape(kind, size, rng):
    """Рисует сам знак без рамки; size — сторона квадратного холста."""
    img = _canvas(size)
    c = size // 2
    jitter = float(rng.uniform(-0.03, 0.03))

    if kind == "stop":
        cv2.fillPoly(img, [_octagon(size, size * 0.04)], (30, 30, 200))
        cv2.polylines(img, [_octagon(size, size * 0.13)], True, (250, 250, 250), 4)
        cv2.putText(img, "STOP", (int(size * 0.19), int(size * 0.60)),
                    cv2.FONT_HERSHEY_DUPLEX, 0.62 + jitter, (250, 250, 250), 2, cv2.LINE_AA)

    elif kind == "speed40":
        cv2.circle(img, (c, c), int(size * 0.46), (30, 30, 200), -1)
        cv2.circle(img, (c, c), int(size * 0.36), (250, 250, 250), -1)
        cv2.putText(img, "40", (int(size * 0.30), int(size * 0.63)),
                    cv2.FONT_HERSHEY_DUPLEX, 0.95 + jitter, (25, 25, 25), 3, cv2.LINE_AA)

    elif kind == "pedestrian":
        cv2.rectangle(img, (int(size * 0.06), int(size * 0.06)),
                      (int(size * 0.94), int(size * 0.94)), (190, 110, 30), -1)
        tri = np.array([[c, int(size * 0.20)], [int(size * 0.82), int(size * 0.80)],
                        [int(size * 0.18), int(size * 0.80)]], np.int32)
        cv2.fillPoly(img, [tri], (250, 250, 250))
        cv2.circle(img, (c, int(size * 0.44)), int(size * 0.055), (20, 20, 20), -1)
        cv2.line(img, (c, int(size * 0.50)), (c, int(size * 0.63)), (20, 20, 20), 4)
        cv2.line(img, (c, int(size * 0.63)), (c - int(size * 0.07), int(size * 0.76)), (20, 20, 20), 4)
        cv2.line(img, (c, int(size * 0.63)), (c + int(size * 0.07), int(size * 0.76)), (20, 20, 20), 4)
        cv2.line(img, (c, int(size * 0.54)), (c - int(size * 0.09), int(size * 0.58)), (20, 20, 20), 3)
        cv2.line(img, (c, int(size * 0.54)), (c + int(size * 0.09), int(size * 0.58)), (20, 20, 20), 3)

    elif kind == "children":
        tri = np.array([[c, int(size * 0.10)], [int(size * 0.92), int(size * 0.88)],
                        [int(size * 0.08), int(size * 0.88)]], np.int32)
        cv2.fillPoly(img, [tri], (30, 30, 200))
        inner = np.array([[c, int(size * 0.24)], [int(size * 0.80), int(size * 0.80)],
                          [int(size * 0.20), int(size * 0.80)]], np.int32)
        cv2.fillPoly(img, [inner], (245, 245, 245))
        for dx, h in ((-0.12, 0.50), (0.12, 0.55)):
            cx = int(c + size * dx)
            cv2.circle(img, (cx, int(size * h)), int(size * 0.042), (20, 20, 20), -1)
            cv2.line(img, (cx, int(size * (h + 0.06))), (cx, int(size * (h + 0.17))), (20, 20, 20), 3)
            cv2.line(img, (cx, int(size * (h + 0.17))), (cx - int(size * 0.045), int(size * (h + 0.27))), (20, 20, 20), 3)
            cv2.line(img, (cx, int(size * (h + 0.17))), (cx + int(size * 0.045), int(size * (h + 0.27))), (20, 20, 20), 3)

    elif kind == "bike":
        cv2.circle(img, (c, c), int(size * 0.46), (190, 110, 30), -1)
        cv2.circle(img, (c, c), int(size * 0.40), (250, 250, 250), -1)
        r = int(size * 0.11)
        cv2.circle(img, (c - int(size * 0.16), int(size * 0.60)), r, (30, 30, 30), 3)
        cv2.circle(img, (c + int(size * 0.16), int(size * 0.60)), r, (30, 30, 30), 3)
        cv2.line(img, (c - int(size * 0.16), int(size * 0.60)), (c, int(size * 0.60)), (30, 30, 30), 3)
        cv2.line(img, (c, int(size * 0.60)), (c - int(size * 0.05), int(size * 0.38)), (30, 30, 30), 3)
        cv2.line(img, (c - int(size * 0.05), int(size * 0.38)), (c + int(size * 0.12), int(size * 0.40)), (30, 30, 30), 3)
        cv2.line(img, (c + int(size * 0.12), int(size * 0.40)), (c + int(size * 0.16), int(size * 0.60)), (30, 30, 30), 3)

    elif kind == "noentry":
        cv2.circle(img, (c, c), int(size * 0.46), (30, 30, 200), -1)
        cv2.rectangle(img, (int(size * 0.20), int(size * 0.42)),
                      (int(size * 0.80), int(size * 0.58)), (250, 250, 250), -1)

    else:
        raise ValueError(f"неизвестный знак: {kind}")

    return img


def _add_texture(img, rng):
    """Добавляет «материал»: мелкие неровности краски, тонкий контур, заклёпки.

    Без текстуры у плоских нарисованных фигур почти нет особых точек, и поиск
    предмета по ключевым точкам (урок про ORB) работать не будет.
    """
    size = img.shape[0]
    texture = rng.normal(0, 1, (size, size))
    texture = cv2.GaussianBlur(texture, (0, 0), 1.6)
    texture = texture / (np.abs(texture).max() + 1e-6) * 10.0
    out = np.clip(img.astype(np.float32) + texture[..., None], 0, 255).astype(np.uint8)

    cv2.rectangle(out, (3, 3), (size - 4, size - 4), (70, 70, 70), 2, cv2.LINE_AA)

    for angle in (45, 135, 225, 315):
        a = np.deg2rad(angle)
        x = int(size / 2 + size * 0.42 * np.cos(a))
        y = int(size / 2 + size * 0.42 * np.sin(a))
        cv2.circle(out, (x, y), max(2, size // 48), (200, 200, 200), -1, cv2.LINE_AA)
        cv2.circle(out, (x, y), max(2, size // 48), (70, 70, 70), 1, cv2.LINE_AA)

    return out


# --------------------------------------------------------------------------
# «кадры с камеры»: знак вклеивается в настоящую фотографию
# --------------------------------------------------------------------------

def _backgrounds():
    names = ["vtest_frame.png", "messi5.jpg", "lena.jpg", "fruits.jpg", "people_two.jpg"]
    out = []
    for name in names:
        path = PHOTOS / name
        if path.exists():
            img = cv2.imread(str(path))
            if img is not None:
                out.append(img)
    return out


def _paste(sign, background, rng):
    """Накладывает знак на фон под случайным углом, масштабом и положением."""
    h, w = background.shape[:2]
    scale = float(rng.uniform(0.16, 0.40))
    side = int(min(h, w) * scale)
    resized = cv2.resize(sign, (side, side), interpolation=cv2.INTER_AREA)

    angle = float(rng.uniform(-18, 18))
    rot = cv2.getRotationMatrix2D((side / 2, side / 2), angle, 1.0)
    rotated = cv2.warpAffine(resized, rot, (side, side),
                             flags=cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0))
    mask = cv2.warpAffine(np.full((side, side), 255, np.uint8), rot, (side, side),
                          flags=cv2.INTER_NEAREST, borderMode=cv2.BORDER_CONSTANT, borderValue=0)

    margin = 8
    x = int(rng.integers(margin, max(margin + 1, w - side - margin)))
    y = int(rng.integers(margin, max(margin + 1, h - side - margin)))

    scene = background.copy()
    roi = scene[y:y + side, x:x + side]
    m = mask > 0
    roi[m] = cv2.addWeighted(rotated, 0.92, roi, 0.08, 0)[m]

    if rng.random() < 0.6:                      # немного шума матрицы
        noise = rng.normal(0, 5, scene.shape)
        scene = np.clip(scene + noise, 0, 255).astype(np.uint8)
    if rng.random() < 0.4:                      # лёгкое размытие
        scene = cv2.GaussianBlur(scene, (3, 3), 0)

    return scene, (x, y, side, side)


def _video_frame():
    """Первый кадр учебного видео — как ещё один фон."""
    video = PHOTOS / "vtest.avi"
    if not video.exists():
        return None
    cap = cv2.VideoCapture(str(video))
    ok, frame = cap.read()
    cap.release()
    return frame if ok else None


def main():
    rng = np.random.default_rng(SEED)
    DST.mkdir(parents=True, exist_ok=True)
    (DST / "scenes").mkdir(parents=True, exist_ok=True)

    frame = _video_frame()
    if frame is not None:
        cv2.imwrite(str(PHOTOS / "vtest_frame.png"), frame)

    for kind in CLASSES:
        folder = DST / kind
        folder.mkdir(exist_ok=True)
        for old in folder.glob("*.png"):
            old.unlink()
        for i in range(REFS_PER_CLASS):
            sign = draw_sign(kind, rng=rng)
            # каждый эталон чуть отличается: яркость и небольшой поворот
            gain = float(rng.uniform(0.85, 1.15))
            sign = np.clip(sign.astype(np.float32) * gain, 0, 255).astype(np.uint8)
            angle = float(rng.uniform(-6, 6))
            m = cv2.getRotationMatrix2D((SIZE / 2, SIZE / 2), angle, 1.0)
            sign = cv2.warpAffine(sign, m, (SIZE, SIZE), borderMode=cv2.BORDER_REPLICATE)
            cv2.imwrite(str(folder / f"ref_{i:02d}.png"), sign)
        print(f"{kind}: {REFS_PER_CLASS} эталонов")

    backgrounds = _backgrounds()
    if not backgrounds:
        raise SystemExit("нет фоновых фотографий в data/demo")

    answers = []
    index = 0
    for kind in CLASSES:
        for _ in range(SCENES):
            background = backgrounds[int(rng.integers(0, len(backgrounds)))]
            sign = draw_sign(kind, rng=rng)
            scene, box = _paste(sign, background, rng)
            name = f"scene_{index:03d}.jpg"
            cv2.imwrite(str(DST / "scenes" / name), scene, [cv2.IMWRITE_JPEG_QUALITY, 92])
            answers.append({"file": name, "label": kind, "title": TITLES[kind], "box": [int(v) for v in box]})
            index += 1

    (DST / "scenes" / "answers.json").write_text(
        json.dumps(answers, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nГотово: {index} кадров и {REFS_PER_CLASS * len(CLASSES)} эталонов в {DST}")


if __name__ == "__main__":
    main()
