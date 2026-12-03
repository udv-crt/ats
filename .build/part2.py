"""Ноутбуки 05-07: своя база лиц, обучение LBPH, качество распознавания."""

from common import CAMERA_HELPERS, FACE_TOOLS, HELPERS, PREAMBLE, code, md, write_notebook


def nb05():
    cells = [
        md(r"""
# Урок 5. Собираем свою базу лиц

Чтобы робот узнал **Вас**, ему нужно сначала Вас запомнить. Запоминание для
робота — это **база снимков**: несколько десятков фотографий лица, разложенных
по папкам.

В этом уроке мы:

* разберёмся, какие снимки годятся, а какие только портят базу;
* соберём базу с камеры (или из готовых фотографий, если камеры нет);
* автоматически вырежем лица и приведём их к одному виду;
* проверим качество базы.

> **Главная мысль урока:** качество распознавания на 80% определяется качеством
> базы, а не хитростью алгоритма. Плохие снимки не спасёт никакая программа.
"""),
        code(PREAMBLE),
        code(HELPERS),
        code(CAMERA_HELPERS),
        md(r"""
## 1. Как устроена база

База — это обычные папки: **одна папка = один человек**. Имя папки становится
именем человека в программе.

```
data/my_faces/
    анна/
        анна_00.png
        анна_01.png
        ...
    максим/
        максим_00.png
        ...
```

> **Почему папками, а не файлом со списком?** Так удобно: добавили папку —
> появился новый человек в базе. Ничего переписывать не нужно.
"""),
        code(r'''
MY_DATASET = DATA / "my_faces"        # сюда складываем свои снимки
DEMO_DATASET = DATA / "faces_demo"    # готовая учебная база

def has_photos(folder):
    """Есть ли в папке хоть один снимок."""
    if not folder.is_dir():
        return False
    return any(p.suffix.lower() in {".png", ".jpg", ".jpeg", ".bmp"} for p in folder.rglob("*"))

if has_photos(MY_DATASET):
    DATASET = MY_DATASET
    print("Используем вашу базу:", DATASET)
else:
    DATASET = DEMO_DATASET
    print("Своей базы пока нет — работаем с готовой учебной базой:", DATASET)

for folder in sorted(p for p in DATASET.iterdir() if p.is_dir()):
    print(f"  {folder.name:12s} {len(list(folder.glob('*.png'))):3d} снимков")
'''),
        md(r"""
## 2. Какие снимки годятся

Снимок лица — это не «фотография человека», а **квадратик с лицом**. Поэтому
важно, чтобы лицо было крупным и хорошо освещённым.

| Требование | Почему |
|---|---|
| Лицо занимает больше половины кадра | мелкое лицо после сжатия превращается в кашу |
| Свет спереди, а не сзади | иначе лицо — тёмное пятно |
| Без резких теней | тень делит лицо на «светлое» и «тёмное» — это сбивает программу |
| Разные повороты головы: ±15° | чтобы программа узнавала вас не только «по паспорту» |
| Разные выражения лица | улыбка и серьёзное лицо — это тоже вы |
| 10–20 снимков | меньше 5 — плохо, больше 40 — почти нет пользы |
| Фон не важен | программа смотрит на лицо, а не на стену |

**Чего избегать:**

* очки с тёмными стёклами и медицинские маски;
* съёмка снизу вверх или сверху вниз;
* человек на фото смотрит в сторону (детектор лица его не найдёт);
* снимки с разных камер без пересъёмки — но это допустимо.
"""),
        md(r"""
## 3. Инструменты: вырезаем и приводим к одному виду

Два правила, без которых база не работает:

1. **Все снимки одного размера.** Программа сравнивает гистограммы, а они
   должны быть одинаковыми по форме. Возьмём 100x100.
2. **Все снимки в оттенках серого.** Цвет — лишняя информация, а освещение
   важнее цвета кожи.

Ещё добавим поле вокруг лица (18%): если обрезать вплотную, теряются углы
подбородка и лба — а они помогают узнавать.
"""),
        code(r'''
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


print("Инструменты готовы.")
print("Размер снимка:", FACE_SIZE, "x", FACE_SIZE)
'''),
        md(r"""
Проверим на готовой фотографии: найдём лицо, вырежем и подготовим.
"""),
        code(r'''
sample = read_image(DEMO / "people_obama.jpg")
boxes = find_faces(sample)
print("Найдено лиц:", len(boxes))

box = boxes[0]
crop = cut_face(sample, box)
prepared = prepare_face(crop)

print("Рамка лица       :", tuple(int(v) for v in box))
print("Вырезали         :", crop.shape)
print("Подготовили      :", prepared.shape, prepared.dtype)

show_images([sample, crop, prepared], ["фото", "вырезали лицо", "подготовили"])
'''),
        md(r"""
## 4. Съёмка с камеры

Если камера есть — сделаем серию снимков. Важно **не показывать окно в цикле**
(ноутбук зависнет), а просто читать кадры с паузой и складывать их в список.

Перед запуском:

1. впишите своё имя в `PERSON_NAME` (латиницей, без пробелов);
2. сядьте напротив камеры на расстоянии вытянутой руки;
3. во время съёмки медленно поворачивайте голову.

Камера делает снимок каждые 0.35 секунды — всего 12 снимков, около 4 секунд.
"""),
        code(r'''
import time

PERSON_NAME = "student"   # <- впишите сюда своё имя
SHOTS = 12                # сколько снимков сделать

camera = open_camera()

if camera is None:
    print("Камеры нет — съёмку пропускаем.")
    print("Ниже будет путь без камеры, он даёт такой же результат.")
    raw_shots = []
else:
    print("Камера открыта. Смотрите в камеру и медленно поворачивайте голову...")
    raw_shots = []
    for number in range(SHOTS):
        ok, frame = camera.read()
        if ok:
            raw_shots.append(frame)
            print(f"  снимок {number + 1} из {SHOTS}")
        time.sleep(0.35)
    camera.release()
    print("Камера отпущена. Снимков:", len(raw_shots))
'''),
        code(r'''
if raw_shots:
    print("Проверим, на скольких снимках нашлось лицо:")
    found = 0
    for frame in raw_shots:
        if len(find_faces(frame)) > 0:
            found += 1
    print(f"  лицо найдено на {found} из {len(raw_shots)} снимков")

    if raw_shots:
        show_images([prepare_face(cut_face(f, find_faces(f)[0])) for f in raw_shots[:4]
                     if len(find_faces(f)) > 0], ["снимок 1", "снимок 2", "снимок 3", "снимок 4"])
else:
    print("Своих снимков нет — смотрим готовую базу.")
'''),
        md(r"""
## 5. Путь без камеры

Камеры может не быть — это не мешает учиться. Возьмём готовые фотографии людей и
прогоним их через тот же самый конвейер: нашли лицо → вырезали → подготовили.

Именно так работает реальный робот: ему всё равно, откуда пришёл кадр — с камеры
или из файла.
"""),
        code(r'''
def build_from_photos(source_folder, target_folder, person_name, limit=20):
    """Собирает базу из обычных фотографий: ищет лица и сохраняет вырезанные.

    Возвращает список путей к сохранённым снимкам.
    """
    target_folder.mkdir(parents=True, exist_ok=True)
    for old in target_folder.glob("*.png"):
        old.unlink()

    saved = []
    for path in sorted(source_folder.glob("*")):
        if path.suffix.lower() not in {".jpg", ".jpeg", ".png", ".bmp"}:
            continue
        image = read_image(path)
        if image is None:
            continue
        for box in find_faces(image):
            crop = cut_face(image, box)
            if crop is None:
                continue
            prepared = prepare_face(crop)
            output = target_folder / f"{person_name}_{len(saved):02d}.png"
            save_image(output, prepared)
            saved.append(output)
            if len(saved) >= limit:
                return saved
    return saved


print("Функция сборки базы готова.")
'''),
        md(r"""
Соберём учебную базу из готовых фотографий. У нас есть по 1–2 фотографии
каждого человека — посмотрим, сколько снимков получится.
"""),
        code(r'''
import shutil

PHOTO_PEOPLE = {
    "obama": ["people_obama.jpg", "people_obama2.jpg"],
    "biden": ["people_biden.jpg"],
    "hamilton": ["people_hamilton.png"],
}

staging = DATA / "_staging"
if staging.exists():
    shutil.rmtree(staging)

for person, files in PHOTO_PEOPLE.items():
    person_source = staging / person
    person_source.mkdir(parents=True, exist_ok=True)
    for name in files:
        source = DEMO / name
        if source.exists():
            (person_source / name).write_bytes(source.read_bytes())

built = DATA / "faces_from_photos"
if built.exists():
    shutil.rmtree(built)

for folder in sorted(staging.iterdir()):
    if not folder.is_dir():
        continue
    saved = build_from_photos(folder, built / folder.name, folder.name)
    print(f"{folder.name:10s} {len(list(folder.glob('*'))):2d} фото -> {len(saved):2d} снимков лица")
'''),
        md(r"""
**Стоп. Проблема.** Из двух фотографий получилось два снимка, а не двенадцать.
Для базы этого мало — мы уже знаем, что нужно 8–12 снимков на человека.

Причина простая: **на одной фотографии — одно лицо**. Чтобы получить много
снимков, камера должна снять человека много раз.

У робота это происходит само: он снимает **серию кадров** — человек поворачивает
голову, меняет выражение лица, и каждый кадр даёт новый снимок. Именно так
работает съёмка с камеры из раздела 4.

Поэтому в курсе есть **готовая учебная база** `data/faces_demo`: она собрана тем
же самым конвейером, но из серии кадров. Проверим её.
"""),
        code(r'''
print("Готовая учебная база:", DEMO_DATASET)
for folder in sorted(p for p in DEMO_DATASET.iterdir() if p.is_dir()):
    print(f"  {folder.name:12s} {len(list(folder.glob('*.png'))):3d} снимков")

print()
print("Один человек — 12 снимков: повороты головы, разная яркость, лёгкий сдвиг.")
print("Так выглядит «серия кадров с камеры», которую робот делает за пару секунд.")
'''),
        md(r"""
## 6. Собираем итоговую базу

Теперь соберём рабочую базу в папку `data/my_faces` — именно её будет
использовать следующий урок.

Правило простое:

* **есть свои снимки с камеры** — они становятся вашей базой;
* **камеры нет** — берём готовую учебную базу (она уже подготовлена тем же
  конвейером).

В обоих случаях дальше всё работает одинаково.
"""),
        code(r'''
TARGET = DATA / "my_faces"
if TARGET.exists():
    shutil.rmtree(TARGET)
TARGET.mkdir(parents=True)

# 1. Свои снимки с камеры — если они есть
if raw_shots:
    person_folder = TARGET / PERSON_NAME
    person_folder.mkdir(parents=True)
    saved = 0
    for frame in raw_shots:
        for box in find_faces(frame):
            crop = cut_face(frame, box)
            if crop is None:
                continue
            save_image(person_folder / f"{PERSON_NAME}_{saved:02d}.png", prepare_face(crop))
            saved += 1
            break                     # с одного кадра — одно лицо
    print(f"Ваши снимки: {saved} штук, папка «{PERSON_NAME}»")

# 2. Готовая учебная база — если своих снимков не набралось
if not raw_shots:
    shutil.copytree(DEMO_DATASET, TARGET, dirs_exist_ok=True)
    print("Своих снимков нет — скопировали учебную базу.")

print()
print("Итоговая база:", TARGET)
for folder in sorted(p for p in TARGET.iterdir() if p.is_dir()):
    print(f"  {folder.name:12s} {len(list(folder.glob('*.png'))):3d} снимков")
'''),
        md(r"""
## 7. Проверяем качество базы

Хорошая база — это не только количество снимков. Проверим три вещи:

* **яркость** — если снимки слишком тёмные, детектор и распознаватель будут
  ошибаться;
* **резкость** — смазанные снимки бесполезны;
* **размер лица** — лицо должно занимать большую часть кадра.

Резкость считают через дисперсию лапласиана: у чёткой картинки много резких
перепадов, у смазанной — мало.
"""),
        code(r'''
def photo_stats(path):
    """Возвращает яркость, резкость и размер снимка."""
    image = read_image(path, cv2.IMREAD_GRAYSCALE)
    if image is None:
        return None
    brightness = float(image.mean())
    sharpness = float(cv2.Laplacian(image, cv2.CV_64F).var())
    return brightness, sharpness, image.shape


rows = []
for folder in sorted(p for p in TARGET.iterdir() if p.is_dir()):
    stats = [photo_stats(p) for p in sorted(folder.glob("*.png"))]
    stats = [s for s in stats if s is not None]
    if not stats:
        continue
    brightness = sum(s[0] for s in stats) / len(stats)
    sharpness = sum(s[1] for s in stats) / len(stats)
    height, width = stats[0][2]

    verdict = "годится"
    if len(stats) < 8:
        verdict = "мало снимков"
    elif brightness < 60 or brightness > 200:
        verdict = "плохой свет"
    elif sharpness < 25:
        verdict = "смазано"

    rows.append([folder.name, len(stats), f"{brightness:.0f}", f"{sharpness:.0f}",
                 f"{width}x{height}", verdict])

show_table(rows, ["человек", "снимков", "яркость", "резкость", "размер", "вывод"])
'''),
        code(r'''
gallery = []
titles = []
for folder in sorted(p for p in TARGET.iterdir() if p.is_dir()):
    for path in sorted(folder.glob("*.png"))[:6]:
        gallery.append(read_image(path, cv2.IMREAD_GRAYSCALE))
        titles.append(folder.name)

show_images(gallery, titles, width=110)
print("Так выглядит база глазами программы: маленькие серые квадратики 100x100.")
print("Всё, что «видит» распознаватель, — это вот эти числа.")
'''),
        md(r"""
## Практика

1. **Своя база.** Снимите себя 12 раз с камеры (или возьмите 12 своих
   фотографий). Проверьте таблицу качества.
2. **Плохой снимок.** Специально добавьте в базу один снимок в темноте. Как
   изменилась средняя яркость и вывод?
3. **Второй человек.** Добавьте в базу одноклассника — отдельной папкой.
4. **Правила съёмки.** Сфотографируйте себя сбоку (профиль). Найдёт ли детектор
   лицо? Сделайте вывод.
5. **Со звёздочкой.** Напишите функцию, которая сама отбраковывает снимки с
   резкостью ниже 30 и вместо них делает новый снимок с камеры.

## Итог

* База лиц — это папки: один человек — одна папка.
* Все снимки приводятся к одному размеру и переводятся в оттенки серого.
* Качество базы важнее алгоритма: свет, резкость, разнообразие ракурсов.
* Проверять базу нужно **до** обучения, а не после.

В следующем уроке мы обучим распознаватель на этой базе.
"""),
    ]
    return write_notebook("05_face_database.ipynb", cells)


def nb06():
    cells = [
        md(r"""
# Урок 6. Учим робота узнавать людей

У нас есть база лиц. Теперь научим программу отвечать на вопрос **«кто это?»**.

Мы используем метод **LBPH** (*Local Binary Patterns Histograms* — гистограммы
локальных бинарных шаблонов). Он встроен в OpenCV, работает на обычном
процессоре, не требует видеокарты и обучается за секунды.

> **Важно понять:** мы не «пишем нейросеть». Мы используем готовый алгоритм и
> учимся правильно его готовить и проверять. Это и есть работа инженера.
"""),
        code(PREAMBLE),
        code(HELPERS),
        code(FACE_TOOLS),
        md(r"""
## 1. Идея LBPH на пальцах

Возьмите лупу и посмотрите на маленький участок лица — например, на уголок
глаза. Сравните яркость центрального пикселя с восемью соседями:

* если сосед ярче центра — пишем `1`;
* если темнее — `0`.

Получилось 8 чисел — это **локальный бинарный шаблон**. Он описывает «рельеф»
кожи: где бугорок, где впадинка.

Дальше программа:

1. делит лицо на сетку 8x8 клеток;
2. в каждой клетке считает, как часто встречается каждый шаблон (гистограмма);
3. склеивает 64 гистограммы в один длинный вектор — это «отпечаток» лица;
4. сравнивает отпечаток нового лица с отпечатками из базы и выбирает самого
   похожего.

**Расстояние** (в OpenCV — `confidence`) показывает, насколько отпечатки
различаются. Чем меньше — тем похожее. `0` — точное совпадение.

> Обратите внимание: это **не вероятность**. `80` — не «80%». Это расстояние.
> Мы ещё разберёмся, как им пользоваться.
"""),
        code(r'''
def load_dataset(dataset_folder, size=100):
    """Читает базу лиц. Возвращает снимки, метки и словарь «номер -> имя»."""
    images = []
    labels = []
    names = {}

    for number, folder in enumerate(sorted(p for p in dataset_folder.iterdir() if p.is_dir()), start=1):
        names[number] = folder.name
        for path in sorted(folder.glob("*.png")):
            image = read_image(path, cv2.IMREAD_GRAYSCALE)
            if image is None:
                continue
            if image.shape[:2] != (size, size):
                image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
            images.append(image)
            labels.append(number)

    return images, labels, names


DATASET = DATA / "my_faces" if (DATA / "my_faces").is_dir() else DATA / "faces_demo"
images, labels, names = load_dataset(DATASET)

print("База       :", DATASET)
print("Снимков    :", len(images))
print("Людей      :", len(names))
print("Словарь    :", names)
print("Размер снимка:", images[0].shape)
'''),
        md(r"""
## 2. Делим базу на обучение и проверку

Это **самое важное правило** в машинном обучении.

Нельзя проверять программу на тех же снимках, на которых она училась: она их
просто «помнит». Это называется **переобучение**. Такой робот отлично узнаёт
фотографии из базы и беспомощен на новых.

Поэтому делим снимки каждого человека:

* **первые 8** — для обучения;
* **последние 4** — для проверки, программа их «не видела».
"""),
        code(r'''
PER_PERSON = 12
TRAIN_PER_PERSON = 8

train_images, train_labels = [], []
test_images, test_labels = [], []

# считаем, какой по счёту снимок у этого человека
counter = {}
for image, label in zip(images, labels):
    index = counter.get(label, 0)
    counter[label] = index + 1
    if index < TRAIN_PER_PERSON:
        train_images.append(image)
        train_labels.append(label)
    else:
        test_images.append(image)
        test_labels.append(label)

print("Для обучения :", len(train_images), "снимков")
print("Для проверки :", len(test_images), "снимков")
'''),
        md(r"""
## 3. Обучаем распознаватель

`cv2.face.LBPHFaceRecognizer_create` создаёт пустую модель, `train` — обучает.

Параметры:

* `radius` — радиус «лупы» вокруг пикселя (1 — стандарт);
* `neighbors` — сколько соседей сравниваем (8 — все вокруг);
* `grid_x`, `grid_y` — на сколько клеток делим лицо (8x8 — стандарт).
"""),
        code(r'''
recognizer = cv2.face.LBPHFaceRecognizer_create(radius=1, neighbors=8, grid_x=8, grid_y=8)

import time
started = time.perf_counter()
recognizer.train(train_images, np.array(train_labels))
elapsed = time.perf_counter() - started

print(f"Обучение заняло {elapsed:.2f} секунды")
print("Модель обучена на", len(train_images), "снимках")

# сохраним имена внутрь модели — удобно, но не обязательно
for number, name in names.items():
    recognizer.setLabelInfo(number, name)
'''),
        md(r"""
## 4. Первое распознавание

`predict` возвращает пару: `(номер человека, расстояние)`.

Проверим на снимках, которые программа **не видела** при обучении.
"""),
        code(r'''
rows = []
for image, true_label in list(zip(test_images, test_labels))[:12]:
    label, distance = recognizer.predict(image)
    rows.append([
        names[true_label],
        names.get(label, "?"),
        f"{distance:.1f}",
        "верно" if label == true_label else "ОШИБКА",
    ])

show_table(rows, ["на самом деле", "программа решила", "расстояние", "результат"])
'''),
        md(r"""
## 5. Считаем точность

Точность — это доля правильных ответов. Считаем на **всех** проверочных
снимках, а не на нескольких.
"""),
        code(r'''
correct = 0
confusions = []

for image, true_label in zip(test_images, test_labels):
    label, distance = recognizer.predict(image)
    if label == true_label:
        correct += 1
    else:
        confusions.append((names[true_label], names.get(label, "?"), distance))

accuracy = correct / len(test_images)
print(f"Правильных ответов: {correct} из {len(test_images)}")
print(f"Точность: {accuracy:.1%}")

if confusions:
    print("\nГде ошиблась программа:")
    for true_name, predicted, distance in confusions:
        print(f"  {true_name} -> {predicted} (расстояние {distance:.1f})")
'''),
        md(r"""
## 6. Матрица ошибок

Таблица «кого с кем путают» называется **матрицей ошибок**. По ней сразу видно,
каких людей программа различает плохо.

> Если два человека путаются между собой — скорее всего, в базе мало их
> снимков, или они похожи по освещению.
"""),
        code(r'''
ids = sorted(names)
header = [""] + [names[i] for i in ids]
matrix = {i: {j: 0 for j in ids} for i in ids}

for image, true_label in zip(test_images, test_labels):
    label, distance = recognizer.predict(image)
    matrix[true_label][label if label in matrix[true_label] else true_label] += 1

rows = []
for true_label in ids:
    rows.append([names[true_label]] + [matrix[true_label][predicted] for predicted in ids])

show_table(rows, header)
print("Строка — кто на самом деле, столбец — что решила программа.")
print("По диагонали — правильные ответы.")
'''),
        md(r"""
## 7. Незнакомый человек: «я его не знаю»

Представьте, что в кадр попал человек, которого **нет в базе**. Программа всё
равно вернёт какого-то «самого похожего» — и ошибётся.

Решение: ввести **порог**. Если расстояние больше порога — считаем, что человек
незнаком.

Как выбрать порог? Посмотрим на расстояния для «своих» и для «чужих».
"""),
        code(r'''
own_distances = []
for image, true_label in zip(test_images, test_labels):
    label, distance = recognizer.predict(image)
    if label == true_label:
        own_distances.append(distance)

print("Расстояние для СВОИХ людей:")
print(f"  минимум {min(own_distances):.1f}, среднее {np.mean(own_distances):.1f}, максимум {max(own_distances):.1f}")
'''),
        code(r'''
# «Чужие» — люди, которых в базе нет. Возьмём фотографии из папки demo.
stranger_crops = []      # подготовленные снимки лиц
stranger_names = []      # откуда взят снимок

for name in ["david1.jpg", "david2.jpg", "detect.jpg", "lena.jpg", "messi5.jpg", "100040721_1.jpg"]:
    path = DEMO / name
    if not path.exists():
        continue
    photo = read_image(path)
    if photo is None:
        continue
    for box in find_faces(photo):
        crop = cut_face(photo, box)
        if crop is None:
            continue
        stranger_crops.append(prepare_face(crop))
        stranger_names.append(name)

print("Найдено чужих лиц:", len(stranger_crops))
print()

distances = []
for name, crop in zip(stranger_names, stranger_crops):
    label, distance = recognizer.predict(crop)
    distances.append(distance)
    print(f"  {name:22s} программа думает «{names.get(label, '?')}», расстояние {distance:.1f}")

print()
print("Расстояние для ЧУЖИХ людей:")
print(f"  минимум {min(distances):.1f}, среднее {np.mean(distances):.1f}, максимум {max(distances):.1f}")
'''),
        md(r"""
Теперь видно «зазор»: свои — до ~100, чужие — от ~105. Порог ставим посередине.

```python
MAX_DISTANCE = 105
if distance > MAX_DISTANCE:
    print("незнакомый человек")
```

> **У вас числа будут другие.** Порог зависит от базы, камеры и освещения. Его
> всегда подбирают **под свою базу**, а не берут из учебника.
"""),
        code(r'''
MAX_DISTANCE = 105


def recognize(image, max_distance=MAX_DISTANCE):
    """Узнаёт человека на снимке лица.

    Возвращает (имя, расстояние). Если человека нет в базе — имя «незнакомый».
    """
    label, distance = recognizer.predict(image)
    if distance > max_distance:
        return "незнакомый", distance
    return names.get(label, "неизвестный"), distance


print("Свои люди (проверочные снимки):")
for image, true_label in list(zip(test_images, test_labels))[:5]:
    name, distance = recognize(image)
    mark = "верно" if name == names[true_label] else "ОШИБКА"
    print(f"  на самом деле {names[true_label]:10s} -> {name:12s} {distance:6.1f}  {mark}")

print()
print("Чужие люди:")
for name, crop in zip(stranger_names, stranger_crops):
    result, distance = recognize(crop)
    print(f"  {name:22s} -> {result:12s} {distance:6.1f}")
'''),
        md(r"""
## 8. Полный конвейер: от фотографии до имени

Робот не получает готовый «квадратик с лицом». Он получает целую фотографию.
Соберём всю цепочку:

```
фотография -> найти лица -> вырезать -> подготовить -> узнать -> подписать
```

Вот это и есть настоящая работа системы распознавания.
"""),
        code(r'''
def recognize_in_photo(path, max_distance=MAX_DISTANCE):
    """Находит всех людей на фотографии и подписывает их."""
    photo = read_image(path)
    if photo is None:
        print("Не удалось открыть", path)
        return None

    result = photo.copy()
    for (x, y, w, h) in find_faces(photo):
        crop = cut_face(photo, (x, y, w, h))
        if crop is None:
            continue
        name, distance = recognize(prepare_face(crop), max_distance)

        color = (0, 200, 0) if name != "незнакомый" else (0, 80, 220)
        result = draw_plate(result, f"{name} ({distance:.0f})", (x, y), (x + w, y + h), color=color)

    return result
'''),
        code(r'''
for name in ["people_two.jpg", "people_obama.jpg", "people_biden.jpg", "people_hamilton.png"]:
    path = DEMO / name
    if not path.exists():
        continue
    marked = recognize_in_photo(path)
    if marked is not None:
        show_image(marked, name, width=460)
'''),
        md(r"""
## 9. Сохраняем модель

Обучение занимает секунды, но зачем учить заново каждый раз? Модель можно
сохранить в файл и загрузить потом — например, чтобы робот не тратил время на
старте.

`recognizer.write(path)` сохраняет, `recognizer.read(path)` загружает.
"""),
        code(r'''
models = ROOT / "models"
models.mkdir(exist_ok=True)

model_path = models / "faces_lbph.yml"
recognizer.write(str(model_path))
print("Модель сохранена:", model_path)
print("Размер файла:", round(model_path.stat().st_size / 1024 / 1024, 2), "МБ")

loaded = cv2.face.LBPHFaceRecognizer_create()
loaded.read(str(model_path))

label, distance = loaded.predict(test_images[0])
print("Проверка загруженной модели:", names.get(label, "?"), f"расстояние {distance:.1f}")
print("Ожидалось:", names[test_labels[0]])
'''),
        md(r"""
> **Почему файл такой большой?** Внутри хранятся гистограммы для всех снимков.
> Чем больше база — тем больше файл. Для 36 снимков это около 4 МБ.

## Практика

1. **Своя база.** Обучите распознаватель на своей базе из урока 5. Какая
   точность?
2. **Меньше данных.** Оставьте для обучения по 4 снимка на человека. Как
   изменилась точность?
3. **Порог.** Подберите свой `MAX_DISTANCE` так, чтобы чужие точно не проходили,
   а свои — проходили.
4. **Третий человек.** Добавьте в базу ещё одного человека и переобучите модель.
5. **Со звёздочкой.** Сделайте так, чтобы программа показывала не только имя, но
   и «уверенность» в процентах: `100 - distance`, но не меньше нуля. Объясните,
   почему это не настоящая вероятность.

## Итог

* LBPH сравнивает «отпечатки» лиц, построенные из локальных шаблонов.
* `train` обучает, `predict` возвращает номер человека и расстояние.
* Проверять надо на снимках, которых **не было** при обучении.
* Порог превращает «самого похожего» в честное «не знаю».
* Модель можно сохранить в файл и загрузить.

В следующем уроке разберёмся, что именно делает базу хорошей и как не обмануть
самого себя.
"""),
    ]
    return write_notebook("06_face_recognition_lbph.ipynb", cells)


def nb07():
    cells = [
        md(r"""
# Урок 7. Качество распознавания: эксперименты

В прошлом уроке мы получили точность. Хорошо это или плохо? Как сделать лучше?

Ответы дают **эксперименты**: меняем одно условие и смотрим, что стало с
точностью. Так работают инженеры — не «на глаз», а с числами.

Для честных опытов нужна **большая база с разными фотографиями**. В базе
`data/faces_demo` всего 3 человека, и снимки каждого — это серия кадров с одной
съёмки: там распознаватель почти не ошибается, и портить нечего.

Поэтому возьмём набор `data/faces_orl`: **40 человек по 10 разных фотографий**
(разные выражения лица, повороты головы, очки, освещение). Это классическая
научная база ORL, на которой проверяют алгоритмы распознавания лиц.
"""),
        code(PREAMBLE),
        code(HELPERS),
        code(FACE_TOOLS),
        md(r"""
## 1. Готовим инструменты

Соберём функции в одном месте — это уже почти настоящая библиотека проекта.

> **Обратите внимание на `split`.** Мы всегда делим базу одинаково: первые N
> фотографий человека идут в обучение, остальные — в проверку. Если делить
> по-разному, результаты опытов нельзя сравнивать между собой.
"""),
        code(r'''
DATASET = DATA / "faces_orl" if (DATA / "faces_orl").is_dir() else DATA / "faces_demo"


def load_dataset(folder, size=100):
    """Читает базу лиц: снимки, метки и словарь «номер -> имя»."""
    images, labels, names = [], [], {}
    for number, sub in enumerate(sorted(p for p in folder.iterdir() if p.is_dir()), start=1):
        names[number] = sub.name
        for path in sorted(sub.glob("*.png")):
            image = read_image(path, cv2.IMREAD_GRAYSCALE)
            if image is None:
                continue
            if image.shape[:2] != (size, size):
                image = cv2.resize(image, (size, size), interpolation=cv2.INTER_AREA)
            images.append(image)
            labels.append(number)
    return images, labels, names


def split(images, labels, train_per_person):
    """Первые N снимков каждого человека — в обучение, остальные — в проверку."""
    train_x, train_y, test_x, test_y = [], [], [], []
    counter = {}
    for image, label in zip(images, labels):
        index = counter.get(label, 0)
        counter[label] = index + 1
        if index < train_per_person:
            train_x.append(image)
            train_y.append(label)
        else:
            test_x.append(image)
            test_y.append(label)
    return train_x, train_y, test_x, test_y


def train_model(train_x, train_y):
    model = cv2.face.LBPHFaceRecognizer_create(radius=1, neighbors=8, grid_x=8, grid_y=8)
    model.train(train_x, np.array(train_y))
    return model


def evaluate(model, test_x, test_y):
    """Возвращает точность и среднее расстояние правильных ответов."""
    if not test_x:
        return 0.0, 0.0
    correct, distances = 0, []
    for image, true_label in zip(test_x, test_y):
        label, distance = model.predict(image)
        if label == true_label:
            correct += 1
            distances.append(distance)
    return correct / len(test_x), (float(np.mean(distances)) if distances else 0.0)


images, labels, names = load_dataset(DATASET)
print("База    :", DATASET)
print("Снимков :", len(images))
print("Людей   :", len(names))
print("Пример  :", ", ".join(list(names.values())[:5]), "...")
'''),
        md(r"""
## Эксперимент 1. Сколько фотографий нужно?

Обучим модель на разном количестве фотографий каждого человека и каждый раз
проверим на одних и тех же «отложенных» снимках.

> **Правило честного опыта:** меняем **только одно** условие. Тестовая часть
> должна оставаться одинаковой, иначе сравнивать бессмысленно.
"""),
        code(r'''
rows = []
for train_count in (2, 4, 6, 8):
    train_x, train_y, test_x, test_y = split(images, labels, train_count)
    if not test_x:
        continue
    model = train_model(train_x, train_y)
    accuracy, mean_distance = evaluate(model, test_x, test_y)
    rows.append([train_count, len(train_x), len(test_x), f"{accuracy:.1%}", f"{mean_distance:.1f}"])

show_table(rows, ["фото на человека", "в обучении", "в проверке", "точность", "среднее расстояние"])
print("Точность растёт с количеством фото — но рост замедляется.")
print("Первые фотографии дают самый большой прирост: дальше отдача меньше.")
'''),
        md(r"""
**Вывод.** 2 фотографии — мало, 6–8 — хорошо, дальше прирост небольшой. Если
точность низкая, первым делом добавляйте снимки, а не меняйте алгоритм.

Дальше везде обучаем на 6 фотографиях из 10 — это рабочая середина.
"""),
        code(r'''
train_x, train_y, test_x, test_y = split(images, labels, 6)
model = train_model(train_x, train_y)
base_accuracy, base_distance = evaluate(model, test_x, test_y)

print(f"Рабочая модель: обучение {len(train_x)} снимков, проверка {len(test_x)}")
print(f"Точность: {base_accuracy:.1%}, среднее расстояние: {base_distance:.1f}")
'''),
        md(r"""
## Эксперимент 2. Плохой свет

Затемним проверочные снимки — как будто человек сидит в тёмном углу. Модель **не
переобучаем**: меняем только условия съёмки.

Заодно проверим, спасает ли выравнивание яркости `equalizeHist`.
"""),
        code(r'''
def darken(image, factor):
    """Уменьшает яркость снимка в factor раз."""
    return np.clip(image.astype(np.float32) * factor, 0, 255).astype(np.uint8)


rows = []
for factor, comment in [(1.0, "нормальный свет"), (0.7, "полутень"), (0.5, "темно"), (0.35, "очень темно")]:
    darkened = [darken(image, factor) for image in test_x]
    plain, _ = evaluate(model, darkened, test_y)
    fixed, _ = evaluate(model, [cv2.equalizeHist(image) for image in darkened], test_y)
    rows.append([comment, f"x{factor}", f"{plain:.1%}", f"{fixed:.1%}"])

show_table(rows, ["условие", "множитель яркости", "точность", "с выравниванием"])
'''),
        md(r"""
**Что видно.** Общая темнота почти не вредит: LBPH сравнивает не яркость, а
**рельеф** — бугорки и впадинки кожи. А вот **неравномерный** свет (лампа сбоку,
тень от носа) — это уже другая картинка, и точность падает.

Проверим боковой свет отдельно.
"""),
        code(r'''
def side_light(image, strength, direction="left"):
    """Имитирует свет сбоку: одна сторона лица ярче другой."""
    height, width = image.shape
    ramp = np.linspace(0, 1, width)[None, :] if direction == "left" else np.linspace(1, 0, width)[None, :]
    mask = 1.0 - strength * ramp
    return np.clip(image.astype(np.float32) * mask, 0, 255).astype(np.uint8)


rows = []
for strength in (0.0, 0.3, 0.5, 0.7):
    lit = [side_light(image, strength) for image in test_x]
    plain, distance = evaluate(model, lit, test_y)
    rows.append([f"{strength:.0%}", f"{plain:.1%}", f"{distance:.1f}"])

show_table(rows, ["сила бокового света", "точность", "среднее расстояние"])
print("Вывод для робота: свет должен падать спереди. Боковая лампа — плохая идея.")
'''),
        md(r"""
## Эксперимент 3. Поворот головы

Повернём проверочные снимки на разные углы — так имитируется человек, который
смотрит не прямо в камеру.
"""),
        code(r'''
def rotate(image, angle):
    """Поворачивает снимок вокруг центра."""
    height, width = image.shape
    matrix = cv2.getRotationMatrix2D((width / 2, height / 2), angle, 1.0)
    return cv2.warpAffine(image, matrix, (width, height), borderMode=cv2.BORDER_REPLICATE)


rows = []
for angle in (0, 5, 10, 20, 30):
    rotated = [rotate(image, angle) for image in test_x]
    accuracy, distance = evaluate(model, rotated, test_y)
    rows.append([f"{angle}°", f"{accuracy:.1%}", f"{distance:.1f}"])

show_table(rows, ["поворот", "точность", "среднее расстояние"])
print("Небольшой поворот программа терпит, большой — уже нет.")
print("Поэтому в базе нужны снимки с разными поворотами головы.")
'''),
        md(r"""
## Эксперимент 4. Смазанное изображение

Человек в движении — кадр смазан. Имитируем размытием: оно стирает мелкие
детали, а LBPH держится именно на них.
"""),
        code(r'''
rows = []
for size in (1, 3, 5, 9, 15):
    blurred = list(test_x) if size == 1 else [cv2.GaussianBlur(image, (size, size), 0) for image in test_x]
    accuracy, distance = evaluate(model, blurred, test_y)
    rows.append([f"{size}x{size}", f"{accuracy:.1%}", f"{distance:.1f}"])

show_table(rows, ["размытие", "точность", "среднее расстояние"])
print("Сильное размытие рушит распознавание: мелкий рельеф кожи исчезает.")
'''),
        md(r"""
## Эксперимент 5. Маленькое лицо

Человек далеко от камеры — лицо занимает мало пикселей. Имитируем: уменьшим
снимок, а потом растянем обратно до 100x100.
"""),
        code(r'''
def shrink(image, side):
    """Уменьшает снимок до side пикселей и растягивает обратно — как далёкое лицо."""
    small = cv2.resize(image, (side, side), interpolation=cv2.INTER_AREA)
    return cv2.resize(small, (image.shape[1], image.shape[0]), interpolation=cv2.INTER_NEAREST)


rows = []
for side in (100, 60, 40, 25, 15):
    reduced = [shrink(image, side) for image in test_x]
    accuracy, distance = evaluate(model, reduced, test_y)
    rows.append([f"{side}x{side}", f"{accuracy:.1%}", f"{distance:.1f}"])

show_table(rows, ["сколько пикселей осталось", "точность", "среднее расстояние"])
print("Ниже 40x40 лицо распознать нельзя: информации физически не хватает.")
print("Для робота это значит: человек должен быть достаточно близко.")
'''),
        md(r"""
## Сводка: что сильнее всего портит распознавание

| Фактор | Влияние | Что делать |
|---|---|---|
| Мало снимков в базе | очень сильное | 6–10 снимков на человека |
| Лицо меньше 40x40 | очень сильное | подойти ближе, поднять камеру |
| Сильный поворот (больше 20°) | сильное | снимать с разных ракурсов |
| Смаз (движение) | сильное | меньше двигаться, короче выдержка |
| Неравномерный свет | среднее | свет спереди, без резких теней |
| Общая темнота | слабое | выровнять яркость `equalizeHist` |

**Практическое правило для робота:**

```
1. Сначала проверь, что лицо найдено и достаточно крупное.
2. Выровняй яркость.
3. Только потом пытайся узнать.
4. Если расстояние больше порога — честно скажи «не знаю».
```

## Практика

1. **Свои числа.** Повторите опыты на своей базе из урока 5. Совпадают ли
   выводы?
2. **Порог.** Для модели, обученной на 6 фото, постройте таблицу: как меняется
   доля правильных ответов при порогах от 60 до 140.
3. **Добавим трудные снимки.** Обучите модель только на первых 3 фотографиях,
   но повёрнутых на ±10°. Помогло ли это при проверке на повёрнутых снимках?
4. **Со звёздочкой.** Почему общая темнота почти не вредит, а боковой свет
   вредит сильно? Объясните через то, как устроен LBPH.

## Итог

* Качество распознавания определяется базой и условиями съёмки.
* Больше снимков — лучше, но отдача от каждого следующего падает.
* Общая темнота не страшна, неравномерный свет — страшен.
* Мелкое, смазанное и сильно повёрнутое лицо распознать нельзя, и робот должен
  это признавать, а не угадывать.
* Эксперимент — это когда меняют одно условие и смотрят на числа.

Теперь мы умеем узнавать людей. Дальше — узнавать **предметы**: дорожные знаки.
"""),
    ]
    return write_notebook("07_recognition_quality.ipynb", cells)
