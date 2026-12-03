"""
Готовит учебный набор «много разных людей» из базы ORL (AT&T Laboratories
Cambridge, 40 человек по 10 фотографий).

Зачем он нужен:
    В базе data/faces_demo всего 3 человека, и снимки каждого — это серия кадров
    с одной съёмки. На такой базе распознаватель почти не ошибается, и изучать
    «что портит распознавание» бессмысленно: портить нечего.
    Здесь у каждого человека 10 РАЗНЫХ фотографий: другое выражение лица,
    другой поворот головы, другие очки. На них видно, как падает точность.

Что получается:
    data/faces_orl/человек_01/01.png ... 10.png
    data/faces_orl/человек_02/...

Запуск (из корня курса, при активированном venv):
    python tools/build_orl_faces.py
"""

from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "data" / "raw_orl"
TARGET = ROOT / "data" / "faces_orl"

SIZE = 100          # приводим все снимки к одному размеру
PEOPLE = 40         # сколько человек оставить


def main():
    if not SOURCE.is_dir():
        raise SystemExit(
            "Нет папки data/raw_orl.\n"
            "Она нужна только для сборки набора и в комплект курса не входит."
        )

    if TARGET.exists():
        for old in sorted(TARGET.rglob("*.png")):
            old.unlink()

    total = 0
    subjects = sorted(p for p in SOURCE.iterdir() if p.is_dir())[:PEOPLE]

    for number, folder in enumerate(subjects, start=1):
        person = TARGET / f"person_{number:02d}"
        person.mkdir(parents=True, exist_ok=True)

        photos = sorted(folder.glob("*.pgm"), key=lambda p: int(p.stem))
        for index, path in enumerate(photos, start=1):
            data = np.fromfile(str(path), dtype=np.uint8)
            image = cv2.imdecode(data, cv2.IMREAD_GRAYSCALE)
            if image is None:
                continue
            image = cv2.resize(image, (SIZE, SIZE), interpolation=cv2.INTER_AREA)
            image = cv2.equalizeHist(image)
            ok, buffer = cv2.imencode(".png", image)
            if ok:
                buffer.tofile(str(person / f"{index:02d}.png"))
                total += 1

        print(f"  {person.name}: {len(photos)} снимков")

    print(f"\nГотово: {len(subjects)} человек, {total} снимков в {TARGET}")
    print("Источник: база ORL (AT&T Laboratories Cambridge), 40 человек по 10 фото.")


if __name__ == "__main__":
    main()
