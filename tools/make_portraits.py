"""
Готовит портреты для курса: обрезает исходные фотографии вокруг нужных лиц.

Зачем это нужно:
    На исторических снимках детектор лиц находит «лица» там, где их нет:
    на медалях, руках, складках одежды. Для уроков это плохо — ученик видит
    три рамки на портрете одного человека и думает, что детектор сломан.

    Поэтому мы обрезаем фотографии так, чтобы в кадре осталось ровно столько
    людей, сколько нужно для урока.

Что получается:
    work/_crops/people_*.jpg — обрезанные портреты
    Перенести на место (PowerShell, из корня курса):
        Move-Item work\\_crops\\*.jpg data\\demo\\ -Force

Запуск:
    python tools/make_portraits.py
"""

from pathlib import Path

import cv2

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "demo"
TARGET = ROOT / "work" / "_crops"

# файл -> (сколько людей оставить, вокруг какого лица центрировать)
#   "one"  — оставить одно лицо, самое близкое к заданной точке
#   "both" — оставить все крупные лица в кадре
PLAN = {
    "people_gagarin.jpg": {"mode": "one", "center": (0.50, 0.36), "margin": 1.6},
    "people_tsiolkovsky.jpg": {"mode": "one", "center": (0.53, 0.29), "margin": 1.7},
    "people_tereshkova.jpg": {"mode": "one", "center": (0.60, 0.27), "margin": 1.6},
    "people_two.jpg": {"mode": "both", "margin": 0.45},
}


def load_detector():
    path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    return cv2.CascadeClassifier(path)


def detect(image, cascade):
    gray = cv2.equalizeHist(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
    faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(40, 40))
    return [tuple(int(v) for v in face) for face in faces]


def nearest(faces, center, image_shape):
    """Лицо, ближайшее к точке center (доли ширины и высоты)."""
    height, width = image_shape[:2]
    tx, ty = center[0] * width, center[1] * height

    def distance(face):
        x, y, w, h = face
        return ((x + w / 2) - tx) ** 2 + ((y + h / 2) - ty) ** 2

    return min(faces, key=distance)


def crop_around(image, box, margin):
    """Обрезает картинку вокруг рамки: поле = margin * размер лица."""
    x, y, w, h = box
    pad = int(max(w, h) * margin)
    x0 = max(0, x - pad)
    y0 = max(0, y - pad)
    x1 = min(image.shape[1], x + w + pad)
    y1 = min(image.shape[0], y + h + pad)
    return image[y0:y1, x0:x1]


def crop_all(image, faces, margin):
    """Обрезает так, чтобы в кадр попали все переданные лица."""
    pad = int(max(w for (x, y, w, h) in faces) * margin)
    x0 = max(0, min(x for (x, y, w, h) in faces) - pad)
    y0 = max(0, min(y for (x, y, w, h) in faces) - pad)
    x1 = min(image.shape[1], max(x + w for (x, y, w, h) in faces) + pad)
    y1 = min(image.shape[0], max(y + h for (x, y, w, h) in faces) + pad)
    return image[y0:y1, x0:x1]


def main():
    cascade = load_detector()
    TARGET.mkdir(parents=True, exist_ok=True)

    for name, rule in PLAN.items():
        path = SOURCE / name
        if not path.exists():
            print(f"  !! нет файла {name}")
            continue

        image = cv2.imread(str(path))
        if image is None:
            print(f"  !! не читается {name}")
            continue

        faces = detect(image, cascade)
        if not faces:
            print(f"  !! {name}: лицо не найдено")
            continue

        if rule["mode"] == "one":
            # Отбрасываем мелочь, оставляем самое крупное лицо рядом с центром
            widest = max(w for (x, y, w, h) in faces)
            big = [f for f in faces if f[2] >= widest * 0.5]
            face = nearest(big, rule["center"], image.shape)
            result = crop_around(image, face, rule["margin"])
            print(f"  {name:26s} {len(faces)} находок -> 1 лицо {face}")
        else:
            widest = max(w for (x, y, w, h) in faces)
            big = [f for f in faces if f[2] >= widest * 0.6]
            result = crop_all(image, big, rule["margin"])
            print(f"  {name:26s} {len(faces)} находок -> {len(big)} лица")

        ok, buffer = cv2.imencode(".jpg", result, [cv2.IMWRITE_JPEG_QUALITY, 92])
        buffer.tofile(str(TARGET / name))

        # Проверяем, что получилось
        check = detect(result, cascade)
        widest = max((w for (x, y, w, h) in check), default=0)
        kept = [f for f in check if f[2] >= widest * 0.5]
        print(f"     итог {result.shape[1]}x{result.shape[0]}: лиц после обрезки {len(kept)}")

    print(f"\nГотово: {TARGET}")
    print("Перенести на место:")
    print(r"    Move-Item work\_crops\*.jpg data\demo\ -Force")


if __name__ == "__main__":
    main()
