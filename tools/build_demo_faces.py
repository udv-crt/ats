"""
Собирает демонстрационную базу лиц из фотографий, лежащих в data/demo.

Зачем это нужно:
    Чтобы ноутбуки курса запускались даже на компьютере без камеры, в комплекте
    идёт маленькая готовая база "знакомых людей". Она собрана из открытых
    примеров библиотеки face_recognition (лицензия MIT).

Что делает скрипт:
    1. находит лица на исходных фотографиях каскадом Хаара;
    2. вырезает самое крупное лицо с каждой фотографии;
    3. приводит к одному размеру (100x100, оттенки серого);
    4. размножает каждый снимок лёгкими изменениями (поворот, сдвиг, яркость) —
       так мы имитируем серию кадров, сделанных камерой.

Запуск (из корня курса, при активированном venv):
    python tools/build_demo_faces.py
"""

from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "data" / "demo"
DST = ROOT / "data" / "faces_demo"

SIZE = 100          # размер лица, к которому приводим все снимки
PER_PERSON = 12     # сколько снимков получится у каждого человека
SEED = 20260101     # фиксированное зерно: набор всегда собирается одинаково

# кто на какой фотографии.
# в файле people_two.jpg два человека: слева obama, справа biden.
SOURCES = {
    "obama": [
        ("people_obama.jpg", None),
        ("people_obama2.jpg", None),
        ("people_two.jpg", 0),      # 0 — самое левое лицо на фото
    ],
    "biden": [
        ("people_biden.jpg", None),
        ("people_two.jpg", 1),      # 1 — второе слева лицо
    ],
    "hamilton": [
        ("people_hamilton.png", None),
    ],
}


def load_detector():
    """Каскад Хаара для поиска лица анфас — тот же, что и в уроках."""
    path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    return cv2.CascadeClassifier(path)


def find_faces(gray, cascade):
    """Возвращает список прямоугольников лиц, отсортированный слева направо."""
    faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(40, 40))
    if len(faces) == 0:
        return []
    faces = sorted(faces, key=lambda f: int(f[0]))
    return faces


def crop_face(image, box, margin=0.18):
    """Вырезает лицо вместе с небольшим полем вокруг — так же, как в уроке."""
    x, y, w, h = [int(v) for v in box]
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
        for old in sorted(DST.glob("*.png")):
            old.unlink()

    for person, files in SOURCES.items():
        person_dir = DST / person
        person_dir.mkdir(parents=True, exist_ok=True)
        for old in person_dir.glob("*.png"):
            old.unlink()

        bases = []
        for filename, index in files:
            image = cv2.imread(str(SRC / filename))
            if image is None:
                print(f"  !! нет файла {filename}")
                continue
            gray = cv2.equalizeHist(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
            boxes = find_faces(gray, cascade)
            if not boxes:
                print(f"  !! на {filename} лицо не найдено")
                continue
            box = boxes[index] if index is not None and index < len(boxes) else boxes[0]
            bases.append(normalize(crop_face(image, box)))
            print(f"  {filename}: лицо {tuple(int(v) for v in box)}")

        if not bases:
            print(f"  !! для {person} нет исходных лиц")
            continue

        # первое фото идёт как есть, остальные — вариации базовых снимков
        saved = 0
        for base in bases:
            person_dir.joinpath(f"{person}_{saved:02d}.png").write_bytes(
                cv2.imencode(".png", base)[1].tobytes()
            )
            saved += 1

        while saved < PER_PERSON:
            base = bases[saved % len(bases)]
            image = augment(base, rng)
            person_dir.joinpath(f"{person}_{saved:02d}.png").write_bytes(
                cv2.imencode(".png", image)[1].tobytes()
            )
            saved += 1

        print(f"{person}: {saved} снимков")

    total = len(list(DST.rglob("*.png")))
    print(f"\nГотово: {total} снимков в {DST}")


if __name__ == "__main__":
    main()
