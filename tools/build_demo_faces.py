"""
Собирает демонстрационную базу лиц из фотографий, лежащих в data/demo.

Зачем это нужно:
    Чтобы ноутбуки курса запускались даже на компьютере без камеры, в комплекте
    идёт маленькая готовая база «знакомых людей». Она собрана из портретов
    русских учёных и космонавтов, которые находятся в общественном достоянии
    или под свободной лицензией.

Что делает скрипт:
    1. находит лица на исходных фотографиях каскадом Хаара;
    2. выбирает нужное лицо — то, что ближе всего к указанной точке кадра
       (на портрете детектор иногда «видит» лицо ещё и на коленях или медалях);
    3. вырезает лицо с полем, приводит к 100x100 и оттенкам серого;
    4. размножает снимок лёгкими изменениями (поворот, сдвиг, яркость) —
       так мы имитируем серию кадров, сделанных камерой.

Имена папок — латиницей: cv2.imread на Windows не открывает файлы, если в пути
есть кириллица. Русские подписи задаются отдельно в ноутбуках.

Запуск (из корня курса, при активированном venv):
    python tools/build_demo_faces.py

Скрипт собирает набор в work/_build/faces_demo, а не сразу в data/faces_demo:
на некоторых компьютерах папка data защищена от записи. Перенести готовый
набор на место можно так (PowerShell, из корня курса):

    Remove-Item -Recurse -Force data\\faces_demo -ErrorAction SilentlyContinue
    Move-Item work\\_build\\faces_demo data\\faces_demo
"""

from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "demo"
DST = ROOT / "work" / "_build" / "faces_demo"

SIZE = 100          # размер лица, к которому приводим все снимки
PER_PERSON = 12     # сколько снимков получится у каждого человека
SEED = 20260101     # фиксированное зерно: набор всегда собирается одинаково

# Кто на какой фотографии.
#   файл      — имя файла в data/demo
#   центр     — примерное положение лица в кадре (доля ширины и высоты):
#               выбирается лицо, ближайшее к этой точке
#   подпись   — как человека зовут по-русски (для отчёта при сборке)
#
# На снимке people_two.jpg двое: слева Королёв, справа Гагарин. Поэтому Гагарин
# учится ещё и по этому фото — иначе на групповом снимке программа путает его
# с Королёвым: в маленьком кадре лица похожи по яркости и контрасту.
SOURCES = {
    "gagarin": [
        ("people_gagarin.jpg", (0.50, 0.36), "Юрий Гагарин"),
        ("people_two.jpg", (0.74, 0.50), "Юрий Гагарин"),
    ],
    "korolev": [
        ("people_two.jpg", (0.25, 0.52), "Сергей Королёв"),
    ],
    "tereshkova": [
        ("people_tereshkova.jpg", (0.60, 0.27), "Валентина Терешкова"),
    ],
    "tsiolkovsky": [
        ("people_tsiolkovsky.jpg", (0.53, 0.29), "Константин Циолковский"),
    ],
}


def load_detector():
    """Каскад Хаара для поиска лица анфас — тот же, что и в уроках."""
    path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    return cv2.CascadeClassifier(path)


def find_faces(gray, cascade):
    """Возвращает список прямоугольников лиц."""
    faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
    return [tuple(int(v) for v in face) for face in faces]


def pick_face(faces, center, image_shape):
    """Выбирает лицо, ближайшее к точке center (доли ширины и высоты кадра)."""
    if not faces:
        return None
    if len(faces) == 1:
        return faces[0]

    height, width = image_shape[:2]
    target_x, target_y = center[0] * width, center[1] * height

    def distance(face):
        x, y, w, h = face
        cx, cy = x + w / 2, y + h / 2
        return (cx - target_x) ** 2 + (cy - target_y) ** 2

    return min(faces, key=distance)


def crop_face(image, box, margin=0.18):
    """Вырезает лицо вместе с небольшим полем вокруг — так же, как в уроке."""
    x, y, w, h = box
    mx, my = int(w * margin), int(h * margin)
    x0, y0 = max(0, x - mx), max(0, y - my)
    x1, y1 = min(image.shape[1], x + w + mx), min(image.shape[0], y + h + my)
    return image[y0:y1, x0:x1]


def normalize(face):
    """Один размер + оттенки серого + выравнивание яркости."""
    gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY) if face.ndim == 3 else face
    gray = cv2.resize(gray, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
    return cv2.equalizeHist(gray)


def augment(face, rng):
    """Одна случайная вариация снимка: поворот, сдвиг, масштаб, яркость, шум."""
    angle = float(rng.uniform(-9, 9))
    scale = float(rng.uniform(0.92, 1.08))
    dx, dy = float(rng.uniform(-5, 5)), float(rng.uniform(-5, 5))

    matrix = cv2.getRotationMatrix2D((SIZE / 2, SIZE / 2), angle, scale)
    matrix[0, 2] += dx
    matrix[1, 2] += dy
    out = cv2.warpAffine(face, matrix, (SIZE, SIZE), borderMode=cv2.BORDER_REPLICATE)

    if rng.random() < 0.5:                       # половину снимков отражаем
        out = cv2.flip(out, 1)

    gain = rng.uniform(0.82, 1.18)               # яркость
    out = np.clip(out.astype(np.float32) * gain, 0, 255)

    if rng.random() < 0.4:                       # лёгкое размытие, как при движении
        out = cv2.GaussianBlur(out, (3, 3), 0)

    noise = rng.normal(0, 4, out.shape)          # шум матрицы камеры
    out = np.clip(out + noise, 0, 255).astype(np.uint8)
    return out


def main():
    rng = np.random.default_rng(SEED)
    cascade = load_detector()

    if DST.exists():
        for old in sorted(DST.rglob("*.png")):
            old.unlink()

    for person, sources in SOURCES.items():
        person_dir = DST / person
        person_dir.mkdir(parents=True, exist_ok=True)

        bases = []
        for filename, center, title in sources:
            path = SRC / filename
            if not path.exists():
                print(f"  !! нет файла {filename}")
                continue

            image = cv2.imread(str(path))
            if image is None:
                print(f"  !! не читается {filename}")
                continue

            gray = cv2.equalizeHist(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
            faces = find_faces(gray, cascade)
            box = pick_face(faces, center, image.shape)
            if box is None:
                print(f"  !! на {filename} лицо не найдено")
                continue

            bases.append(normalize(crop_face(image, box)))
            print(f"  {title:24s} {filename:26s} лицо {box}")

        if not bases:
            print(f"  !! для {person} нет исходных лиц")
            continue

        # Сохраняем только изменённые варианты: если положить в базу исходный
        # снимок, то на этой же фотографии расстояние станет 0.0 и ученик
        # решит, что распознавание идеальное. С вариациями расстояние живое.
        saved = 0
        while saved < PER_PERSON:
            base = bases[saved % len(bases)]
            ok, buffer = cv2.imencode(".png", augment(base, rng))
            buffer.tofile(str(person_dir / f"{person}_{saved:02d}.png"))
            saved += 1

        print(f"{person}: {saved} снимков")

    total = len(list(DST.rglob("*.png")))
    print(f"\nГотово: {total} снимков в {DST}")


if __name__ == "__main__":
    main()
