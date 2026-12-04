"""Проверяет, что все скетчи модуля собираются для обеих плат.

Что делает
----------
1. **Arduino Mega 2560** — настоящая сборка через ``arduino-cli``
   (ядро ``arduino:avr``), с линковкой. Это полная проверка.
2. **Arduino Uno R4 WiFi** — проверка синтаксиса и типов компилятором
   ``arm-none-eabi-g++ -fsyntax-only`` с заголовками ядра renesas.
   Линковка не выполняется (нужен весь FSP платы), но все ошибки в вызовах
   функций, типах и именах методов ловятся.

Обе проверки нужны потому, что один и тот же файл заливается в разные платы,
и «работает у меня на Mega» — не аргумент.

Что нужно для запуска
---------------------
* ``arduino-cli`` — идёт в комплекте с Arduino IDE 2.x (путь по умолчанию
  указан ниже) и ставится отдельно с arduino.github.io/arduino-cli;
* ядро ``arduino:avr`` — ставится в Arduino IDE через Boards Manager;
* библиотека ``Servo`` — ставится в Arduino IDE через Library Manager;
* для проверки R4 — исходники ядра `ArduinoCore-renesas` (публичный
  репозиторий на GitHub) и компилятор ``arm-none-eabi-g++`` (например,
  из пакета STM32, он же ставится в Arduino IDE).

Если чего-то нет, скрипт честно пишет, что именно, и подсказывает команду.

Запуск (из папки курса)::

    .\\.venv\\Scripts\\python.exe arduino\\tools\\check_sketches.py
    .\\.venv\\Scripts\\python.exe arduino\\tools\\check_sketches.py u07   # один скетч

Пути к инструментам можно переопределить переменными окружения:
    ARDUINO_CLI      — путь к arduino-cli.exe
    ARM_GCC          — путь к arm-none-eabi-g++.exe
    RENESAS_CORE     — папка с исходниками ядра ArduinoCore-renesas
    SERVO_LIB        — папка библиотеки Servo (внутри неё src/ или Servo.h)
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # .../arduino
SKETCHES = ROOT / "sketches"
TOOLS = ROOT.parent / ".tools"                         # служебная папка курса

ARDUINO_CLI = os.environ.get(
    "ARDUINO_CLI",
    r"C:\Program Files\Arduino IDE\resources\app\lib\backend\resources\arduino-cli.exe",
)
ARM_GCC = os.environ.get(
    "ARM_GCC",
    str(Path(os.environ.get("LOCALAPPDATA", "")) /
        r"Arduino15\packages\STMicroelectronics\tools"
        r"\xpack-arm-none-eabi-gcc\14.2.1-1.1\bin\arm-none-eabi-g++.exe"),
)
RENESAS_CORE = Path(os.environ.get("RENESAS_CORE", TOOLS / "core-renesas"))
SERVO_LIB = Path(os.environ.get("SERVO_LIB", TOOLS / "libraries" / "Servo"))
#: Заглушка WiFiCommands.h — файл генерируется при сборке релиза ядра.
STUB_DIR = TOOLS / "stub"

MEGA_FQBN = "arduino:avr:mega"


def run(cmd: list[str], timeout: int = 600) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=timeout)


def check_mega(sketch: Path, build_dir: Path) -> tuple[bool, str]:
    """Настоящая сборка скетча для Mega 2560 (с линковкой)."""
    if not Path(ARDUINO_CLI).exists():
        return False, (f"не найден arduino-cli: {ARDUINO_CLI}\n"
                       "    подсказка: он лежит рядом с Arduino IDE или "
                       "ставится с arduino.github.io/arduino-cli")
    cmd = [ARDUINO_CLI, "compile", "--fqbn", MEGA_FQBN,
           "--build-path", str(build_dir / sketch.name)]
    if SERVO_LIB.exists():
        cmd += ["--libraries", str(SERVO_LIB.parent)]
    cmd.append(str(sketch))
    res = run(cmd)
    ok = res.returncode == 0
    tail = (res.stdout + res.stderr).strip().splitlines()
    return ok, "\n".join(tail[-6:])


def renesas_flags() -> list[str]:
    """Флаги компилятора для проверки скетча под Uno R4 WiFi."""
    v = RENESAS_CORE / "variants" / "UNOWIFIR4"
    includes = [
        RENESAS_CORE / "cores" / "arduino",
        RENESAS_CORE / "cores" / "arduino" / "api" / "deprecated",
        RENESAS_CORE / "cores" / "arduino" / "api" / "deprecated-avr-comp",
        RENESAS_CORE / "cores" / "arduino" / "tinyusb",
        v,
        v / "includes" / "ra" / "fsp" / "inc",
        v / "includes" / "ra" / "fsp" / "inc" / "api",
        v / "includes" / "ra" / "fsp" / "inc" / "instances",
        v / "includes" / "ra" / "arm" / "CMSIS_5" / "CMSIS" / "Core" / "Include",
        v / "includes" / "ra_gen",
        v / "includes" / "ra_cfg" / "fsp_cfg" / "bsp",
        v / "includes" / "ra_cfg" / "fsp_cfg",
        v / "includes" / "ra" / "fsp" / "src" / "r_usb_basic" / "src" / "driver" / "inc",
        v / "includes" / "ra" / "fsp" / "src" / "r_sce" / "crypto_procedures" / "src" / "sce5" / "plainkey" / "private" / "inc",
        v / "includes" / "ra" / "fsp" / "src" / "r_sce" / "crypto_procedures" / "src" / "sce5" / "plainkey" / "public" / "inc",
    ]
    # Servo лежит отдельно, Wire/WiFi/LED_Matrix — внутри ядра renesas.
    for lib in (SERVO_LIB, *(RENESAS_CORE / "libraries").glob("*")):
        src = lib / "src"
        includes.append(src if src.exists() else lib)
    if STUB_DIR.exists():
        includes.append(STUB_DIR)

    flags = ["-fsyntax-only", "-include", "Arduino.h",
             "-mcpu=cortex-m4", "-mthumb", "-mfpu=fpv4-sp-d16",
             "-mfloat-abi=hard", "-DF_CPU=48000000", "-DARDUINO=10607",
             "-DARDUINO_UNOR4_WIFI", "-DARDUINO_ARCH_RENESAS", "-DARDUINO_FSP",
             "-D_RA_CORE=CM4", "-D_RENESAS_RA_", "-D_XOPEN_SOURCE=700",
             "-x", "c++"]
    flags += [f"-I{p}" for p in includes if Path(p).exists()]
    return flags


def check_r4(sketch: Path) -> tuple[str, str]:
    """Проверка синтаксиса под Uno R4 WiFi.

    Возвращает ``("ok" | "fail" | "skip", сообщение)``. ``skip`` — когда
    инструментов для R4 на машине нет: это не ошибка скетча, а отсутствие
    проверки, и итоговый код возврата из-за него не портится.
    """
    if not Path(ARM_GCC).exists():
        return "skip", ("не найден arm-none-eabi-g++: "
                        f"{ARM_GCC}\n    проверка R4 пропущена")
    if not RENESAS_CORE.exists():
        return "skip", ("нет исходников ядра renesas: "
                        f"{RENESAS_CORE}\n    проверка R4 пропущена")
    res = run([ARM_GCC, *renesas_flags(), str(sketch)])
    if res.returncode == 0:
        return "ok", ""
    text = (res.stdout + res.stderr).strip()
    lines = [ln for ln in text.splitlines() if "error" in ln.lower()][:8]
    return "fail", "\n".join(lines) if lines else text[-800:]


MARKS = {"ok": "OK", "fail": "ОШИБКА", "skip": "пропущено"}


def main() -> int:
    only = sys.argv[1] if len(sys.argv) > 1 else None
    sketches = sorted(p for p in SKETCHES.iterdir() if p.is_dir())
    if only:
        sketches = [p for p in sketches if only in p.name]
    if not sketches:
        print("не найдено ни одного скетча в", SKETCHES)
        return 1

    results = []
    build_root = TOOLS / "build"
    build_root.mkdir(parents=True, exist_ok=True)

    for sketch in sketches:
        print(f"\n=== {sketch.name} ===")
        ok_mega, msg_mega = check_mega(sketch, build_root)
        print(f"  Mega 2560 : {'OK' if ok_mega else 'ОШИБКА'}")
        if not ok_mega:
            print("   ", msg_mega.replace("\n", "\n    "))
        state_r4, msg_r4 = check_r4(sketch / (sketch.name + ".ino"))
        print(f"  Uno R4    : {MARKS[state_r4]}")
        if msg_r4:
            print("   ", msg_r4.replace("\n", "\n    "))
        results.append((sketch.name, ok_mega, state_r4))

    print("\n--- итог ---")
    bad = 0
    skipped = 0
    for name, ok_mega, state_r4 in results:
        good = ok_mega and state_r4 in ("ok", "skip")
        if not good:
            bad += 1
        if state_r4 == "skip":
            skipped += 1
        mark = "ok " if good else "ПЛОХО"
        print(f"{mark}  {name:<16} mega={'+' if ok_mega else '-'}  "
              f"r4={'+' if state_r4 == 'ok' else ('?' if state_r4 == 'skip' else '-')}")

    if skipped:
        print(f"\nпроверка R4 пропущена для {skipped} скетчей: "
              "нет исходников ядра или компилятора ARM (см. шапку файла)")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

