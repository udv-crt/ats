# Шпаргалка ученика

Одна страница с самым нужным. Держите её открытой во время работы.

---

## Как начать работу

1. Откройте **VS Code**.
2. **File → Open Folder** → выберите **папку курса** (где лежат `notebooks`,
   `data`, `requirements.txt`).
3. Откройте `notebooks/00_start.ipynb`.
4. Справа сверху выберите ядро **Python 3.14** (системный).
5. Выполняйте ячейки по порядку: **Shift + Enter**.

Урок 0 сам создаст окружение `.venv` и поставит все библиотеки — это одна
ячейка, 2–5 минут, нужен интернет.

После неё **переключите ядро на `.venv`** (см. ниже) и нажмите **Restart**,
затем **Run All**.

### Если ячейка не запускается

1. Смотрите в **правый верхний угол** ноутбука — там написано, какой Python
   выбран.
2. Нажмите на эту надпись (**Select Kernel**).
3. Выберите **.venv\Scripts\python.exe** из папки курса.
4. Запустите ячейку снова.

> Признак правильного ядра: в уроке 0 строка `Окружение` заканчивается
> на `.venv`.

---

## Изображение

```python
image = cv2.imread(str(DEMO / "people_two.jpg"))   # читает картинку
cv2.imwrite(str(WORK / "result.png"), image)       # сохраняет картинку

image.shape        # (высота, ширина, каналы) — в таком порядке!
image[y, x]        # пиксель: СНАЧАЛА строка, потом столбец
```

> `DEMO` — папка с учебными данными, `WORK` — папка для ваших результатов.
> Обе уже созданы в шапке урока.

---

## Основные операции

| Что нужно | Код |
|---|---|
| Оттенки серого | `gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)` |
| Выровнять яркость | `gray = cv2.equalizeHist(gray)` |
| Изменить размер | `cv2.resize(image, (100, 100))` |
| Вырезать фрагмент | `image[y1:y2, x1:x2]` |
| Рамка | `cv2.rectangle(image, (x, y), (x+w, y+h), (0,255,0), 2)` |
| Подпись по-русски | `draw_plate(image, "человек", (x, y), (x+w, y+h))` |
| Показать в ноутбуке | `show_image(image, "подпись")` |
| Показать несколько | `show_images([a, b], ["первый", "второй"])` |
| Таблица | `show_table(rows, ["столбец1", "столбец2"])` |

**Цвета в OpenCV — BGR**, а не RGB: `(0, 255, 0)` — зелёный,
`(0, 0, 255)` — красный.

---

## Поиск людей (урок 2)

```python
hog = cv2.HOGDescriptor()
hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())

rects, weights = hog.detectMultiScale(frame, winStride=(8,8), padding=(8,8), scale=1.05)
```

Возвращает рамки `(x, y, w, h)` и уверенность. Ищет **силуэт в полный рост**.

---

## Поиск лиц (урок 3)

```python
cascade = cv2.CascadeClassifier(
    str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml"))

gray = cv2.equalizeHist(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=5, minSize=(30,30))
```

* `scaleFactor` меньше → точнее, но медленнее (1.05–1.2).
* `minNeighbors` больше → меньше ложных срабатываний, но можно пропустить лицо.

---

## Видео и камера (урок 4)

```python
cap = cv2.VideoCapture("video.avi")     # или cv2.VideoCapture(0) — камера
while True:
    ok, frame = cap.read()
    if not ok:
        break
    # ... обработка кадра ...
cap.release()                            # ОБЯЗАТЕЛЬНО отпустить!
```

Запись результата:

```python
writer = cv2.VideoWriter("out.avi", cv2.VideoWriter_fourcc(*"MJPG"), fps, (width, height))
writer.write(frame)
writer.release()
```

---

## Своя база лиц (уроки 5–6)

**Папки:** один человек — одна папка.

```
work/my_faces/
    анна/   анна_00.png ... анна_11.png
    максим/ максим_00.png ...
```

```python
# обучение
recognizer = cv2.face.LBPHFaceRecognizer_create(radius=1, neighbors=8, grid_x=8, grid_y=8)
recognizer.train(images, np.array(labels))

# распознавание: возвращает (номер человека, расстояние)
label, distance = recognizer.predict(face_100x100)

# «незнакомый», если расстояние слишком большое
if distance > 105:
    name = "незнакомый"
```

**Расстояние:** `0` — одно и то же лицо, `60–100` — свой человек,
больше `105` — чужой. Порог подбирают под свою базу!

---

## Своя база предметов (урок 8)

```python
orb = cv2.ORB_create(nfeatures=500, edgeThreshold=10)   # edge 10 важнее, чем кажется
keypoints, descriptors = orb.detectAndCompute(gray, None)

matcher = cv2.BFMatcher(cv2.NORM_HAMMING)
good = [m for m, n in matcher.knnMatch(des_ref, des_scene, k=2)
        if m.distance < 0.75 * n.distance]              # тест Лоу

matrix, mask = cv2.findHomography(src_points, dst_points, cv2.RANSAC, 5.0)
inliers = int(mask.sum())                                # сколько точек «согласны»
```

* `inliers < 8` → объекта из базы на кадре нет.
* Ищет **углы и грани**. Гладкие предметы (мяч, чашка без рисунка) не находит —
  у них нет ключевых точек.

---

## Три правила, без которых ничего не работает

1. **Ячейки — сверху вниз.** Не выполнили начало — не будет переменных.
2. **База важнее алгоритма.** Мало снимков или плохой свет — никакая программа
   не поможет.
3. **Проверять — только на тех снимках, которых не было при обучении.** Иначе
   результат «100%» ничего не значит.

---

## Что делать, если сломалось

| Симптом | Что делать |
|---|---|
| `NameError: name '...' is not defined` | выполните ячейки выше по порядку |
| `ModuleNotFoundError: No module named 'cv2'` | выбрано не то ядро: нажмите на версию Python в правом верхнем углу и выберите `.venv\Scripts\python.exe` |
| В списке ядер нет `.venv` | выполните шаг 2 урока 0, затем **Ctrl+Shift+P → Developer: Reload Window** |
| Ячейка висит | кнопка ■ (Stop), затем **Restart** и **Run All** |
| Камера не открывается | закройте Zoom/Skype; камера не обязательна |
| Русский текст на картинке — квадратики | нет шрифта `C:\Windows\Fonts\arial.ttf` |
