r"""
Диагностика окружения курса (необязательный инструмент).

Запускать не нужно — всё, что здесь проверяется, урок 0 проверяет сам.
Этот файл пригодится преподавателю, если у ученика что-то не работает и надо
быстро понять, что именно.

Запуск из папки курса:

    .\.venv\Scripts\python.exe tools\check_environment.py

Если скрипт завершился с кодом 0 — окружение в порядке.
"""

from pathlib import Path
import os
import sys

# Тихий режим OpenCV: без этого в вывод попадают сообщения про OpenCL и
# про камеру, которой может не быть. Настраивать надо до импорта cv2.
os.environ.setdefault("OPENCV_OPENCL_RUNTIME", "disabled")
os.environ.setdefault("OPENCV_LOG_LEVEL", "SILENT")
os.environ.setdefault("OPENCV_VIDEOIO_PRIORITY_MSMF", "0")

ROOT = Path(__file__).resolve().parent.parent

PROBLEMS = []
WARNINGS = []


def ok(message):
    print(f"  OK   {message}")


def problem(message, hint=""):
    PROBLEMS.append((message, hint))
    print(f"  ОШИБКА  {message}")
    if hint:
        print(f"          {hint}")


def warn(message, hint=""):
    WARNINGS.append((message, hint))
    print(f"  !    {message}")
    if hint:
        print(f"          {hint}")


def section(title):
    print()
    print(f"== {title}")


# ---------------------------------------------------------------------------
section("Python")

print(f"  Версия   : {sys.version.split()[0]}")
print(f"  Программа: {sys.executable}")

if sys.version_info[:2] != (3, 14):
    problem(
        f"нужен Python 3.14, а запущен {sys.version_info.major}.{sys.version_info.minor}",
        "поставьте Python 3.14 и создайте окружение заново (урок 0, шаг 2)",
    )
else:
    ok("Python 3.14")

if sys.prefix == sys.base_prefix:
    problem(
        "код запущен вне виртуального окружения курса",
        "в VS Code выберите ядро .venv\\Scripts\\python.exe (урок 0, шаг 3)",
    )
else:
    ok(f"виртуальное окружение: {sys.prefix}")

# ---------------------------------------------------------------------------
section("Библиотеки")

try:
    import numpy as np
    ok(f"numpy {np.__version__}")
except ImportError:
    problem("numpy не установлен", "запустите шаг 2 урока 0")
    np = None

try:
    import cv2
    ok(f"opencv {cv2.__version__}")
except ImportError:
    problem("opencv не установлен", "запустите шаг 2 урока 0")
    cv2 = None

try:
    import PIL
    ok(f"Pillow {PIL.__version__}")
except ImportError:
    problem("Pillow не установлен", "запустите шаг 2 урока 0")
    PIL = None

try:
    import ipykernel
    ok(f"ipykernel {ipykernel.__version__}")
except ImportError:
    problem(
        "ipykernel не установлен — VS Code не сможет выполнять ячейки",
        "запустите шаг 2 урока 0",
    )

if cv2 is not None:
    print()
    print("  Возможности OpenCV:")

    try:
        cascades = list(Path(cv2.data.haarcascades).glob("*.xml"))
        if cascades:
            ok(f"каскады Хаара: {len(cascades)} файлов")
        else:
            problem("нет файлов каскадов Хаара", "переустановите opencv-contrib-python")
    except AttributeError:
        problem("нет cv2.data — неполная установка OpenCV")

    try:
        hog = cv2.HOGDescriptor()
        hog.setSVMDetector(cv2.HOGDescriptor_getDefaultPeopleDetector())
        ok("детектор людей HOG")
    except Exception as exc:  # noqa: BLE001
        problem(f"детектор людей HOG не работает: {exc}")

    try:
        cv2.face.LBPHFaceRecognizer_create()
        ok("распознавание лиц (cv2.face)")
    except AttributeError:
        problem(
            "в OpenCV нет модуля face",
            "нужен именно opencv-contrib-python, а не opencv-python",
        )
    except Exception as exc:  # noqa: BLE001
        problem(f"cv2.face не работает: {exc}")

    try:
        cv2.ORB_create()
        ok("поиск по ключевым точкам (ORB)")
    except Exception as exc:  # noqa: BLE001
        problem(f"ORB не работает: {exc}")

# ---------------------------------------------------------------------------
section("Учебные данные")

EXPECTED = {
    "data/demo": ("фотографии и видео", 10),
    "data/faces_demo": ("база лиц: 3 человека", 36),
    "data/faces_orl": ("база лиц: 40 человек", 400),
    "data/signs": ("набор дорожных знаков", 130),
    "notebooks": ("ноутбуки уроков", 10),
}

for relative, (description, minimum) in EXPECTED.items():
    folder = ROOT / relative
    if not folder.is_dir():
        problem(f"нет папки {relative}", "распакуйте архив курса целиком")
        continue
    count = sum(1 for p in folder.rglob("*") if p.is_file())
    if count < minimum:
        warn(f"{relative}: {count} файлов вместо {minimum}", description)
    else:
        ok(f"{relative}: {count} файлов — {description}")

# ---------------------------------------------------------------------------
section("Проверка на живых данных")

demo = ROOT / "data" / "demo"
if cv2 is not None and demo.is_dir():
    path = demo / "people_two.jpg"
    if path.exists():
        image = cv2.imread(str(path))
        if image is None:
            problem("не читается data/demo/people_two.jpg")
        else:
            gray = cv2.equalizeHist(cv2.cvtColor(image, cv2.COLOR_BGR2GRAY))
            cascade = cv2.CascadeClassifier(
                str(Path(cv2.data.haarcascades) / "haarcascade_frontalface_default.xml")
            )
            faces = cascade.detectMultiScale(gray, 1.1, 5, minSize=(30, 30))
            if len(faces) >= 1:
                ok(f"на тестовой фотографии найдено лиц: {len(faces)}")
            else:
                problem("детектор лиц не нашёл ни одного лица на тестовой фотографии")

    video = demo / "vtest.avi"
    if video.exists():
        capture = cv2.VideoCapture(str(video))
        if capture.isOpened():
            read_ok, frame = capture.read()
            capture.release()
            if read_ok:
                ok(f"видео читается: кадр {frame.shape[1]}x{frame.shape[0]}")
            else:
                problem("видео открылось, но кадр не читается")
        else:
            problem("не открывается data/demo/vtest.avi")

    signs = ROOT / "data" / "signs"
    if signs.is_dir():
        refs = sorted((signs / "stop").glob("*.png"))
        if refs:
            image = cv2.imread(str(refs[0]), cv2.IMREAD_GRAYSCALE)
            orb = cv2.ORB_create(nfeatures=500, edgeThreshold=10)
            keypoints, descriptors = orb.detectAndCompute(image, None)
            if keypoints and len(keypoints) > 20:
                ok(f"ORB находит точки на эталоне знака: {len(keypoints)}")
            else:
                problem("ORB не находит точки на эталоне знака")

# ---------------------------------------------------------------------------
section("Итог")

if PROBLEMS:
    print(f"  Найдено проблем: {len(PROBLEMS)}")
    for message, hint in PROBLEMS:
        print(f"    - {message}")
        if hint:
            print(f"      {hint}")
    print()
    print("  Окружение НЕ готово. Исправьте проблемы и запустите проверку снова.")
    sys.exit(1)

if WARNINGS:
    print(f"  Предупреждений: {len(WARNINGS)} (работать можно)")
else:
    print("  Предупреждений нет.")

print()
print("  Окружение ГОТОВО. Открывайте ноутбуки и работайте.")
sys.exit(0)
