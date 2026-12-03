# ats — курс по компьютерному зрению на OpenCV

Учебный проект: ноутбуки по обработке изображений и распознаванию лиц на Python + OpenCV.

## Содержание курса

| Ноутбук | Тема |
| --- | --- |
| `notebooks/00_start.ipynb` | Введение, настройка окружения, проверка venv |
| `notebooks/01_image_basics.ipynb` | Изображение как массив: каналы, пиксели, срезы, HSV |
| `notebooks/02_people_hog.ipynb` | Детектирование людей методом HOG + SVM |
| `notebooks/03_faces_haar.ipynb` | Поиск лиц каскадами Хаара |
| `notebooks/04_video_camera.ipynb` | Работа с видео и камерой, чтение кадров |
| `notebooks/05_face_database.ipynb` | Построение базы лиц из фотографий |
| `notebooks/06_face_recognition_lbph.ipynb` | Распознавание лиц методом LBPH |
| `notebooks/07_recognition_quality.ipynb` | Оценка качества распознавания |

## Структура

```
notebooks/    учебные ноутбуки (порядок — по номеру)
tools/        скрипты подготовки данных
  build_demo_faces.py     нарезка лиц из демо-фотографий
  build_orl_faces.py      подготовка базы Olivetti Research Lab
  generate_signs.py       генерация изображений знаков
data/         наборы данных для занятий
  demo/                   демонстрационные изображения и видео
  faces_demo/             нарезанные лица
  faces_orl/, raw_orl/    база ORL (400 изображений, 40 человек)
  my_faces/               лица публичных людей для примеров
  signs/                  синтетические знаки
models/       обученные модели (faces_lbph.yml)
output/       результаты выполнения ноутбуков
.build/       служебные скрипты сборки и прогона ноутбуков
```

## Запуск

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
pip install opencv-contrib-python numpy jupyter
jupyter lab notebooks/
```

Ноутбуки открываются в любом порядке, но идут по номерам. Корень курса
определяется автоматически — ноутбук сам находит каталоги `data/` и `notebooks/`.

## Требования

- Python 3.13
- `opencv-contrib-python` (модуль `cv2.face` для LBPH входит в contrib)
- `numpy`, `jupyter`
