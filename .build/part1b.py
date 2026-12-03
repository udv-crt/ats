"""Ноутбуки 03-04: лица и видео/камера."""

from common import CAMERA_HELPERS, HELPERS, PREAMBLE, code, md, write_notebook


def nb03():
    cells = [
        md(r"""
# Урок 3. Ищем лица: каскады Хаара

В прошлом уроке мы искали человека целиком. Но часто роботу нужно именно
**лицо**: чтобы понять, смотрит ли на него человек, и чтобы потом узнать, кто
это.

Сегодня мы научимся находить лица, глаза и улыбки. А ещё увидим, что один и тот
же детектор при разных настройках ведёт себя по-разному.
"""),
        code(PREAMBLE),
        code(HELPERS),
        md(r"""
## 1. Идея: каскад простых вопросов

Представьте игру «угадай, что на картинке»: вам разрешено задавать только
простые вопросы вида «левая половина темнее правой?».

Один такой вопрос ничего не решает. Но если задать тысячу вопросов подряд и
каждый раз отбрасывать неподходящие варианты — ответ находится быстро.

**Каскад Хаара** работает именно так:

1. картинка разбивается на крошечные окошки;
2. в каждом считается разница яркости между соседними прямоугольниками
   (**признак Хаара**);
3. если ответ «не похоже на лицо» — окошко отбрасывается сразу (это быстро);
4. только «подозрительные» окошки проверяются следующими, более строгими
   признаками.

Поэтому каскад работает на обычном процессоре в реальном времени. Обучен он
заранее, на тысячах фотографий, и лежит готовым файлом в OpenCV.

> **Сравните с HOG:** HOG смотрит на весь силуэт и работает медленнее. Хаар
> смотрит на лицо и работает очень быстро. В реальном роботе их часто
> используют вместе: сначала быстро нашли лицо, потом проверили, чьё оно.
"""),
        md(r"""
## 2. Загружаем каскад

Каскады — это XML-файлы, которые идут в комплекте с OpenCV. Посмотрим, какие
есть.
"""),
        code(r'''
cascades_folder = Path(cv2.data.haarcascades)
print("Папка с каскадами:", cascades_folder)
print()

for path in sorted(cascades_folder.glob("*.xml")):
    print(" ", path.name)
'''),
        code(r'''
face_cascade = cv2.CascadeClassifier(str(cascades_folder / "haarcascade_frontalface_default.xml"))

print("Каскад загружен:", not face_cascade.empty())
print("Если тут False — файл каскада не найден, дальше работать не будет.")
'''),
        md(r"""
## 3. Ищем лица на фотографии

Порядок работы всегда один и тот же:

1. перевести в оттенки серого;
2. **выровнять яркость** (`equalizeHist`) — иначе при плохом свете каскад
   ошибается;
3. вызвать `detectMultiScale`.
"""),
        code(r'''
image = read_image(DEMO / "people_two.jpg")
gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
gray_equalized = cv2.equalizeHist(gray)

faces = face_cascade.detectMultiScale(
    gray_equalized,
    scaleFactor=1.1,    # во сколько раз растёт окно поиска
    minNeighbors=5,     # сколько «соседей» должно подтвердить находку
    minSize=(30, 30),   # меньше этого лица не ищем
)

print("Найдено лиц:", len(faces))
for box in faces:
    print("  x, y, ширина, высота:", tuple(int(v) for v in box))
'''),
        code(r'''
marked = image.copy()
for index, (x, y, w, h) in enumerate(faces, start=1):
    marked = draw_plate(marked, f"лицо {index}", (x, y), (x + w, y + h), color=(0, 200, 0))

show_image(marked, "Найденные лица", width=620)
'''),
        md(r"""
## 4. Зачем выравнивать яркость

Посмотрите на разницу: без `equalizeHist` и с ним. При недостатке света каскад
может не найти ни одного лица.
"""),
        code(r'''
plain = face_cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
equalized = face_cascade.detectMultiScale(gray_equalized, 1.1, 5, minSize=(30, 30))

print("Без выравнивания:", len(plain), "лиц")
print("С выравниванием :", len(equalized), "лиц")

dark = np.clip(gray.astype(np.float32) * 0.45, 0, 255).astype(np.uint8)
dark_equalized = cv2.equalizeHist(dark)

print()
print("На искусственно затемнённой картинке:")
print("  без выравнивания:", len(face_cascade.detectMultiScale(dark, 1.1, 5, minSize=(30, 30))), "лиц")
print("  с выравниванием :", len(face_cascade.detectMultiScale(dark_equalized, 1.1, 5, minSize=(30, 30))), "лиц")

show_images([dark, dark_equalized], ["затемнено", "яркость выровнена"])
'''),
        md(r"""
## 5. Эксперимент с настройками

Два главных параметра:

* **`scaleFactor`** — насколько сильно увеличивается окно поиска на каждом шаге.
  Чем ближе к 1.0, тем точнее и медленнее. Обычно 1.05–1.2.
* **`minNeighbors`** — сколько соседних окошек должны «проголосовать» за лицо.
  Мало — будут ложные срабатывания, много — пропустим настоящие лица.

Проверим это таблицей.
"""),
        code(r'''
import time

rows = []
for scale_factor in (1.02, 1.1, 1.3):
    for min_neighbors in (2, 5, 9):
        started = time.perf_counter()
        found = face_cascade.detectMultiScale(gray_equalized, scale_factor, min_neighbors, minSize=(30, 30))
        elapsed = (time.perf_counter() - started) * 1000
        rows.append([scale_factor, min_neighbors, len(found), f"{elapsed:.0f} мс"])

show_table(rows, ["scaleFactor", "minNeighbors", "найдено лиц", "время"])
'''),
        md(r"""
**Как читать таблицу.** Строки с `minNeighbors=2` часто дают лишние находки, а
`scaleFactor=1.02` заметно медленнее остальных. Рабочая середина — `1.1` и `5`.

> **Правило для робота.** Если робот едет быстро, важнее скорость: берите
> `scaleFactor=1.2`. Если робот стоит и охраняет — важнее точность: `1.05`.
"""),
        md(r"""
## 6. Глаза и улыбка

Хитрость: искать глаза и рот **не на всей картинке**, а только внутри уже
найденного лица. Так быстрее и почти нет ложных срабатываний.

Сначала найдём лицо покрупнее, а потом внутри верхней половины лица поищем
глаза.
"""),
        code(r'''
eye_cascade = cv2.CascadeClassifier(str(cascades_folder / "haarcascade_eye.xml"))
smile_cascade = cv2.CascadeClassifier(str(cascades_folder / "haarcascade_smile.xml"))

portrait = read_image(DEMO / "people_hamilton.png")
portrait_gray = cv2.equalizeHist(cv2.cvtColor(portrait, cv2.COLOR_BGR2GRAY))
portrait_faces = face_cascade.detectMultiScale(portrait_gray, 1.1, 5, minSize=(60, 60))

print("Лиц найдено:", len(portrait_faces))

picture = portrait.copy()
for (x, y, w, h) in portrait_faces:
    picture = draw_plate(picture, "лицо", (x, y), (x + w, y + h), color=(0, 200, 0))

    # верхняя часть лица — там глаза
    upper = portrait_gray[y:y + h // 2, x:x + w]
    eyes = eye_cascade.detectMultiScale(upper, 1.1, 8, minSize=(15, 15))
    for (ex, ey, ew, eh) in eyes:
        cv2.rectangle(picture, (x + ex, y + ey), (x + ex + ew, y + ey + eh), (255, 200, 0), 2)
    print(f"  глаза внутри лица: {len(eyes)}")

    # нижняя часть — там улыбка
    lower = portrait_gray[y + h // 2:y + h, x:x + w]
    smiles = smile_cascade.detectMultiScale(lower, 1.7, 22, minSize=(25, 25))
    for (sx, sy, sw, sh) in smiles:
        cv2.rectangle(picture, (x + sx, y + h // 2 + sy), (x + sx + sw, y + h // 2 + sy + sh), (0, 128, 255), 2)
    print(f"  улыбок внутри лица: {len(smiles)}")

show_image(picture, "Лицо, глаза и улыбка", width=460)
'''),
        md(r"""
> **Почему улыбка находится не всегда?** Каскад улыбки обучен на очень явных
> улыбках. Нейтральное выражение лица он не считает улыбкой — и это правильно.

## 7. Лицо в профиль

Каскад `frontalface` ищет лицо **анфас**. Если человек повернулся — нужен другой
каскад, `profileface`.
"""),
        code(r'''
profile_cascade = cv2.CascadeClassifier(str(cascades_folder / "haarcascade_profileface.xml"))

for name in ["people_obama2.jpg", "people_two.jpg", "people_biden.jpg"]:
    picture = read_image(DEMO / name)
    if picture is None:
        continue
    prepared = cv2.equalizeHist(cv2.cvtColor(picture, cv2.COLOR_BGR2GRAY))
    front = face_cascade.detectMultiScale(prepared, 1.1, 5, minSize=(40, 40))
    side = profile_cascade.detectMultiScale(prepared, 1.1, 5, minSize=(40, 40))
    print(f"{name:20s} анфас: {len(front):2d}   профиль: {len(side):2d}")
'''),
        md(r"""
## 8. Сравниваем два подхода

| | Каскад Хаара | HOG + SVM |
|---|---|---|
| Что ищет | лицо | человека в полный рост |
| Скорость | очень быстро | медленнее |
| Требует | лицо повёрнуто к камере | виден силуэт целиком |
| Где пригодится | узнавание людей | безопасность, подсчёт пешеходов |

Проверим на одном кадре, кто из них быстрее.
"""),
        code(r'''
cap = cv2.VideoCapture(str(DEMO / "vtest.avi"))
ok, frame = cap.read()
cap.release()

prepared = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))

hog = cv2.HOGDescriptor()
hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

started = time.perf_counter()
haar_found = face_cascade.detectMultiScale(prepared, 1.1, 5, minSize=(30, 30))
haar_time = (time.perf_counter() - started) * 1000

started = time.perf_counter()
hog_found, _ = hog.detectMultiScale(frame, winStride=(8, 8), padding=(8, 8), scale=1.05)
hog_time = (time.perf_counter() - started) * 1000

show_table(
    [["каскад Хаара (лица)", len(haar_found), f"{haar_time:.0f} мс"],
     ["HOG + SVM (люди)", len(hog_found), f"{hog_time:.0f} мс"]],
    ["метод", "найдено", "время"],
)
print("На кадре люди далеко, лиц не разглядеть — поэтому Хаар и не нашёл ничего.")
print("Это тоже важный вывод: метод выбирают под задачу.")
'''),
        md(r"""
## Практика

1. **Своё фото.** Загрузите любую фотографию с человеком и найдите лицо.
2. **Групповое фото.** Попробуйте `people_two.jpg` и `people_hamilton.png`.
   Сколько лиц находит каскад?
3. **Сложный свет.** Затемните картинку в 3 раза и проверьте, помогает ли
   выравнивание яркости.
4. **Ошибки.** Подберите `minNeighbors`, при котором появляются ложные
   срабатывания. Найдите минимальное значение, где они исчезают.
5. **Со звёздочкой.** Напишите функцию `find_faces(image)`, которая принимает
   картинку и возвращает список рамок. Пригодится в следующих уроках.

## Итог

* Каскад Хаара — быстрый детектор лиц, встроенный в OpenCV.
* Перед поиском картинку делают серой и выравнивают яркость.
* `scaleFactor` и `minNeighbors` — главные настройки.
* Глаза и улыбку ищут **внутри** найденного лица.
* Для профиля нужен отдельный каскад.

Дальше — самое интересное: научимся работать с камерой и видеопотоком.
"""),
    ]
    return write_notebook("03_faces_haar.ipynb", cells)


def nb04():
    cells = [
        md(r"""
# Урок 4. Видео и камера

До сих пор мы работали с отдельными фотографиями. Но робот видит **поток
кадров** — 20–30 картинок в секунду.

Хорошая новость: видео — это просто много картинок подряд. Всё, что вы умеете
делать с фотографией, работает и с кадром видео.

В этом уроке мы:

* прочитаем видеофайл и узнаем его параметры;
* обработаем каждый кадр и сохраним размеченное видео;
* измерим скорость работы;
* подключим камеру (если она есть).
"""),
        code(PREAMBLE),
        code(HELPERS),
        code(CAMERA_HELPERS),
        md(r"""
## 1. Читаем видеофайл

`cv2.VideoCapture` открывает видео так же, как `cv2.imread` открывает картинку.
Дальше кадры читаются по одному методом `read()`.

`read()` возвращает пару: `(получилось_ли, кадр)`. Когда кадры заканчиваются,
первое значение становится `False` — это сигнал остановить цикл.
"""),
        code(r'''
video_path = DEMO / "vtest.avi"
cap = cv2.VideoCapture(str(video_path))

print("Видео открыто:", cap.isOpened())
print("Ширина       :", int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)))
print("Высота       :", int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT)))
print("Кадров в сек.:", cap.get(cv2.CAP_PROP_FPS))
print("Всего кадров :", int(cap.get(cv2.CAP_PROP_FRAME_COUNT)))
print("Длительность :", round(cap.get(cv2.CAP_PROP_FRAME_COUNT) / cap.get(cv2.CAP_PROP_FPS), 1), "сек")
'''),
        code(r'''
ok, frame = cap.read()
print("Первый кадр прочитан:", ok, "| форма:", frame.shape)
show_image(frame, "Первый кадр видео", width=620)

cap.release()
print("\nПосле release() видео закрыто — файл больше не занят.")
'''),
        md(r"""
> **Всегда вызывайте `release()`.** Если не отпустить видео или камеру, файл
> останется занятым, а камера — недоступной для других программ.
"""),
        md(r"""
## 2. Перематываем на нужный кадр

`cap.set(cv2.CAP_PROP_POS_FRAMES, номер)` перематывает видео. Это удобно, чтобы
взять кадр для опыта, не читая всё подряд.

> Номер кадра начинается с **нуля**.
"""),
        code(r'''
cap = cv2.VideoCapture(str(video_path))
frames = []
for number in (0, 100, 300, 500):
    cap.set(cv2.CAP_PROP_POS_FRAMES, number)
    ok, picture = cap.read()
    if ok:
        picture = draw_text(picture, f"кадр {number}", (20, 40), color=(0, 255, 255), size=28)
        frames.append(picture)
cap.release()

show_images(frames, [f"кадр {n}" for n in (0, 100, 300, 500)], width=300)
'''),
        md(r"""
## 3. Обрабатываем каждый кадр

Классический шаблон работы с видео:

```python
while True:
    ok, frame = cap.read()
    if not ok:
        break
    result = обработать(frame)
    показать(result)
```

Обработаем кадры детектором лиц и посчитаем статистику.
"""),
        code(r'''
face_cascade = cv2.CascadeClassifier(str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))

cap = cv2.VideoCapture(str(video_path))
total_faces = 0
processed = 0
best = None

while True:
    ok, frame = cap.read()
    if not ok:
        break
    processed += 1
    if processed % 10 != 0:        # каждый 10-й кадр, иначе долго
        continue

    prepared = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    found = face_cascade.detectMultiScale(prepared, 1.2, 6, minSize=(40, 40))
    total_faces += len(found)
    if best is None or len(found) > best[0]:
        best = (len(found), frame.copy(), found)

cap.release()

print("Обработано кадров:", processed // 10)
print("Всего найдено лиц:", total_faces)
if best:
    print("Лучший кадр:", best[0], "лиц")
'''),
        md(r"""
**Заметили?** На этом видео люди далеко от камеры, поэтому лиц почти нет.
Детектор лиц хорошо работает, когда человек **смотрит в камеру и находится
близко**. Запомните это — пригодится в уроке 8.
"""),
        md(r"""
## 4. Сохраняем размеченное видео

`cv2.VideoWriter` создаёт новый видеофайл. Ему нужны:

* имя файла;
* кодек (`MJPG` — работает почти везде);
* частота кадров;
* размер кадра — **точно такой же, как у записываемых кадров**.
"""),
        code(r'''
output_folder = ROOT / "output"
output_folder.mkdir(exist_ok=True)

cap = cv2.VideoCapture(str(video_path))
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
fps = cap.get(cv2.CAP_PROP_FPS)

target = output_folder / "urok04_faces.avi"
writer = cv2.VideoWriter(str(target), cv2.VideoWriter_fourcc(*"MJPG"), fps, (width, height))
print("Видео для записи открыто:", writer.isOpened())

written = 0
while written < 150:              # запишем первые 150 кадров
    ok, frame = cap.read()
    if not ok:
        break
    prepared = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))
    for (x, y, w, h) in face_cascade.detectMultiScale(prepared, 1.2, 6, minSize=(40, 40)):
        frame = draw_plate(frame, "лицо", (x, y), (x + w, y + h))
    writer.write(frame)
    written += 1

cap.release()
writer.release()

print("Записано кадров:", written)
print("Файл:", target)
print("Размер файла:", round(target.stat().st_size / 1024 / 1024, 2), "МБ")
'''),
        md(r"""
> **Почему `MJPG`, а не `mp4v`?** Для кодека `H.264` нужна внешняя библиотека,
> которой может не оказаться. `MJPG` пишет в контейнер AVI и открывается везде —
> для учёбы это надёжнее.
"""),
        md(r"""
## 5. Измеряем скорость: сколько кадров в секунду успеваем

Роботу важно успевать обрабатывать кадры **в реальном времени**. Если камера
даёт 30 кадров в секунду, а программа обрабатывает 5 — робот «думает» с
задержкой в 6 раз.

Посчитаем, сколько времени занимает обработка одного кадра.
"""),
        code(r'''
import time

cap = cv2.VideoCapture(str(video_path))
ok, frame = cap.read()
cap.release()

prepared = cv2.equalizeHist(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY))

runs = 20
started = time.perf_counter()
for _ in range(runs):
    face_cascade.detectMultiScale(prepared, 1.1, 5, minSize=(30, 30))
elapsed = time.perf_counter() - started

per_frame = elapsed / runs
print(f"Один кадр {frame.shape[1]}x{frame.shape[0]}: {per_frame * 1000:.1f} мс")
print(f"Значит, максимум {1 / per_frame:.0f} кадров в секунду")
print()
print("Для сравнения: камера обычно даёт 30 кадров в секунду.")
print("Если наша скорость ниже — картинка будет «дёргаться».")
'''),
        md(r"""
## 6. Подключаем камеру

Камера в OpenCV — это тот же `VideoCapture`, только с номером вместо имени файла:
`cv2.VideoCapture(0)` — первая камера, `1` — вторая.

Проблема Windows: камеру можно открыть разными способами (DirectShow или Media
Foundation), и на разных компьютерах работают разные. Функция `open_camera()`
пробует их по очереди.

Запустите ячейку: если камеры нет, она честно об этом скажет, и урок
продолжится на видеофайле.
"""),
        code(r'''
camera = open_camera()

if camera is None:
    print("Камеры нет — дальше работаем с видеофайлом.")
    print("Все приёмы этого урока одинаковы для файла и для камеры.")
else:
    ok, snapshot = camera.read()
    camera.release()
    print("Снимок с камеры получен:", ok)
    if ok:
        show_image(snapshot, "Снимок с камеры", width=460)
'''),
        md(r"""
### Как сделать серию снимков с камеры

Простой и надёжный способ: сделать несколько снимков подряд с паузой, а потом
отпустить камеру. Такой код вы напишете в уроке 5, когда будем собирать базу
лиц.

```python
camera = open_camera()
for number in range(10):
    ok, frame = camera.read()
    if ok:
        cv2.imwrite(f"snapshot_{number}.jpg", frame)
    time.sleep(0.3)          # пауза, чтобы успеть повернуть голову
camera.release()
```

> **Важно:** в ноутбуке нельзя показывать окно с камерой «в реальном времени»
> бесконечным циклом — ноутбук зависнет. Для прямой трансляции есть отдельные
> инструменты, а в учёбе достаточно серии снимков или записи короткого видео.
"""),
        md(r"""
## Практика

1. **Длительность.** Выведите длительность `vtest.avi` в секундах и минутах.
2. **Каждый кадр.** Прогоните детектор по каждому 30-му кадру и найдите кадр с
   наибольшим числом людей.
3. **Своё видео.** Запишите 5 секунд видео на телефон, положите в `data/demo` и
   прочитайте его этим ноутбуком.
4. **Скорость.** Сравните время обработки кадра при `scaleFactor=1.05` и `1.3`.
   Во сколько раз отличаются?
5. **Со звёздочкой.** Сделайте видео, где найденные лица обводятся, а в углу
   кадра пишется номер кадра. Сохраните в `output/`.

## Итог

* Видео — это последовательность кадров, каждый кадр — обычная картинка.
* `VideoCapture` открывает файл или камеру, `read()` даёт кадр, `release()`
  закрывает.
* `VideoWriter` сохраняет результат.
* Скорость обработки измеряется в миллисекундах на кадр и определяет, сможет
  ли робот работать в реальном времени.

Теперь у нас есть все инструменты. В следующем уроке начинается блок 2: соберём
**свою базу лиц**.
"""),
    ]
    return write_notebook("04_video_camera.ipynb", cells)
