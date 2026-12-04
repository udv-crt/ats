"""Общая библиотека для ноутбуков модуля «Робот на Arduino».

Зачем она нужна
---------------
В уроках ученик общается с платой по последовательному порту (Serial):
шлёт команды строками и читает строки ответов. Одинаковые куски кода —
поиск платы, открытие порта, разбор строки телеметрии — вынесены сюда,
чтобы в ноутбуке оставалась только суть урока.

Второй режим — **модель робота** (класс :class:`SimBoard`). Она отвечает
теми же строками, что и настоящая плата, но живёт целиком в Python.
Это нужно, когда платы под рукой нет: урок всё равно проходится, команды
и формат данных видно, а числа получаются правдоподобные.

Протокол (одинаковый для платы и модели)
----------------------------------------
Команды — по одной в строке, латиницей, аргументы через пробел::

    PING                 -> PONG <плата> <скетч> <версия>
    LED 0|1              -> OK LED 1
    BEEP <мс>            -> OK BEEP 100
    PWM <пин> <0..255>   -> OK PWM 9 128
    M <лев> <прав>       -> OK M 120 120      (скорости -255..255)
    STOP                 -> OK STOP
    MODE AUTO|MAN        -> OK MODE AUTO
    TH <см>              -> OK TH 25
    T ON|OFF [мс]        -> OK T ON 500       (поток телеметрии)
    STATUS               -> одна строка телеметрии
    CAL                  -> OK CAL <min> <max>
    I2C                  -> I2C <адрес> ... I2C END

Ответы платы делятся на три вида:

* ``T,<мс>,<дист>,<свет>,<лев>,<прав>,<режим>,<состояние>`` — телеметрия;
* ``E,<мс>,<имя>,<значение>`` — событие (нажали кнопку, увидели препятствие);
* ``OK ...`` / ``PONG ...`` / ``ERR ...`` — ответ на команду;
* строки, начинающиеся с ``#``, — служебные (загрузка, отладка).

Пример строки телеметрии::

    T,15234,42,512,120,120,AUTO,DRIVE
     ^ время, мс  ^ дистанция, см
                 ^ освещённость (0..1023)
                     ^ скорости моторов
                          ^ режим и состояние автомата

Модуль сознательно не тянет за собой ничего, кроме pyserial: его должно
быть просто читать школьнику 14–16 лет.
"""

from __future__ import annotations

import math
import random
import time
from dataclasses import dataclass, field
from pathlib import Path

__all__ = [
    "BAUD",
    "Telemetry",
    "Event",
    "Board",
    "SimBoard",
    "connect",
    "find_board",
    "list_ports",
    "parse_line",
    "save_csv",
    "load_csv",
    "plot_telemetry",
    "show_sketch",
    "speed_for_command",
    "fetch_page",
    "parse_page",
    "SKETCH_ROOT",
]

#: Скорость порта. Меняется в скетчах одной строкой, поэтому вынесена сюда.
BAUD = 9600

#: Где лежат скетчи модуля (пригодится в ноутбуках для ссылок на файлы).
SKETCH_ROOT = Path(__file__).resolve().parent.parent / "sketches"


# ---------------------------------------------------------------------------
# Порты
# ---------------------------------------------------------------------------

def list_ports() -> list[tuple[str, str]]:
    """Возвращает список ``(имя порта, описание)`` для всех COM-портов.

    Если pyserial не установлен, возвращает пустой список — уроки от этого
    не падают, просто показывают «плата не найдена».
    """
    try:
        from serial.tools import list_ports as lp
    except ImportError:  # pragma: no cover - зависит от окружения
        return []
    return [(p.device, p.description or "") for p in lp.comports()]


#: Слова, по которым узнаём плату в описании порта.
_BOARD_HINTS = ("arduino", "ch340", "ch341", "usb-serial", "usb serial",
                "cp210", "ftdi", "mega", "uno")


def find_board(prefer: str | None = None) -> str | None:
    """Ищет порт платы Arduino и возвращает его имя (``COM5``) или ``None``.

    ``prefer`` — имя порта, которое надо взять, если оно существует
    (ученик может вписать своё в ноутбук).
    """
    ports = list_ports()
    names = [name for name, _ in ports]
    if prefer and prefer in names:
        return prefer
    for name, description in ports:
        low = description.lower()
        if any(hint in low for hint in _BOARD_HINTS):
            return name
    # Ничего не узнали, но порт всего один — скорее всего это плата.
    if len(ports) == 1:
        return ports[0][0]
    return None


# ---------------------------------------------------------------------------
# Разбор строк платы
# ---------------------------------------------------------------------------

@dataclass
class Telemetry:
    """Одна строка телеметрии ``T,...``."""

    ms: int
    dist_cm: int
    light: int
    left: int
    right: int
    mode: str = "MAN"
    state: str = "IDLE"

    @property
    def speed(self) -> float:
        """Средняя скорость моторов: -255..255."""
        return (self.left + self.right) / 2

    @property
    def turn(self) -> int:
        """Разница скоростей: >0 — поворот вправо, <0 — влево."""
        return self.right - self.left

    def as_dict(self) -> dict:
        return {
            "ms": self.ms,
            "dist_cm": self.dist_cm,
            "light": self.light,
            "left": self.left,
            "right": self.right,
            "mode": self.mode,
            "state": self.state,
        }


@dataclass
class Event:
    """Событие ``E,<мс>,<имя>,<значение>``."""

    ms: int
    name: str
    value: str = ""

    def __str__(self) -> str:
        return f"{self.ms:>7} мс  {self.name:<10} {self.value}"


def parse_line(line: str) -> Telemetry | Event | str | None:
    """Превращает строку платы в объект.

    Возвращает :class:`Telemetry`, :class:`Event`, обычную строку (ответ
    ``OK ...``) или ``None`` для пустых строк и комментариев ``#``.
    """
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    parts = [p.strip() for p in line.split(",")]
    try:
        if parts[0] == "T" and len(parts) >= 7:
            return Telemetry(
                ms=int(parts[1]),
                dist_cm=int(parts[2]),
                light=int(parts[3]),
                left=int(parts[4]),
                right=int(parts[5]),
                mode=parts[6],
                state=parts[7] if len(parts) > 7 else "",
            )
        if parts[0] == "E" and len(parts) >= 3:
            return Event(ms=int(parts[1]), name=parts[2],
                         value=",".join(parts[3:]))
    except ValueError:
        return line
    return line


# ---------------------------------------------------------------------------
# Настоящая плата
# ---------------------------------------------------------------------------

class Board:
    """Плата, подключённая по USB.

    Пример::

        board = Board("COM5")
        print(board.query("PING"))
        board.send("LED 1")
        for t in board.telemetry(seconds=3):
            print(t.dist_cm)
        board.close()
    """

    def __init__(self, port: str, baud: int = BAUD, timeout: float = 0.2):
        import serial  # импорт внутри: без pyserial модуль всё равно полезен
        self.port = port
        self.serial = serial.Serial(port, baud, timeout=timeout)
        # Плата перезагружается при открытии порта — даём ей время.
        time.sleep(2.0)
        self.serial.reset_input_buffer()
        self.last_events: list[Event] = []

    # -- низкий уровень ----------------------------------------------------
    def send(self, command: str) -> None:
        """Отправляет одну команду (перевод строки добавится сам)."""
        self.serial.write((command.strip() + "\n").encode("ascii", "replace"))
        self.serial.flush()

    def read_line(self, timeout: float = 1.0) -> str | None:
        """Читает одну строку или возвращает ``None`` по таймауту."""
        deadline = time.monotonic() + timeout
        buf = bytearray()
        while time.monotonic() < deadline:
            chunk = self.serial.readline()
            if not chunk:
                continue
            buf.extend(chunk)
            if chunk.endswith(b"\n"):
                return buf.decode("utf-8", "replace").rstrip("\r\n")
        return None

    def read_lines(self, seconds: float = 2.0) -> list[str]:
        """Читает всё, что плата пришлёт за ``seconds`` секунд."""
        deadline = time.monotonic() + seconds
        lines = []
        while time.monotonic() < deadline:
            line = self.read_line(timeout=min(0.3, seconds))
            if line is not None:
                lines.append(line)
        return lines

    def query(self, command: str, seconds: float = 1.5) -> list[str]:
        """Отправляет команду и возвращает ответы (без эха команды)."""
        self.send(command)
        return self.read_lines(seconds)

    # -- удобные обёртки ---------------------------------------------------
    def telemetry(self, seconds: float = 5.0):
        """Включает поток телеметрии и отдаёт объекты :class:`Telemetry`."""
        self.send("T ON 200")
        self.last_events = []
        deadline = time.monotonic() + seconds
        try:
            while time.monotonic() < deadline:
                line = self.read_line(timeout=0.5)
                if line is None:
                    continue
                obj = parse_line(line)
                if isinstance(obj, Telemetry):
                    yield obj
                elif isinstance(obj, Event):
                    self.last_events.append(obj)
        finally:
            self.send("T OFF")

    def close(self) -> None:
        try:
            self.serial.close()
        except Exception:  # pragma: no cover
            pass

    # -- протокол контекстного менеджера ------------------------------------
    def __enter__(self) -> "Board":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


# ---------------------------------------------------------------------------
# Модель робота: та же плата, но в Python
# ---------------------------------------------------------------------------

#: Сколько сантиметров в секунду даёт команда «оба мотора 255».
MAX_SPEED_CM_S = 28.0
#: Сколько градусов в секунду даёт полная разница скоростей.
MAX_TURN_DEG_S = 120.0
#: Ниже этой команды мотор не крутится (мёртвая зона драйвера).
MOTOR_DEADBAND = 40


def speed_for_command(command: int) -> float:
    """Скорость робота в см/с для команды мотору -255..255.

    Учитывает мёртвую зону: при команде меньше 40 мотор гудит, но не
    крутится, поэтому робот стоит. Этой же формулой пользуется модель,
    чтобы числа в уроке совпадали с тем, что видно на столе.
    """
    if abs(command) < MOTOR_DEADBAND:
        return 0.0
    return command / 255.0 * MAX_SPEED_CM_S


def show_sketch(name: str, first: int | None = None,
                last: int | None = None) -> None:
    """Печатает скетч урока с номерами строк.

    ``name`` — имя папки в ``sketches`` (например, ``u01_button``).
    ``first``/``last`` — показать только часть файла (номера с 1).
    """
    path = SKETCH_ROOT / name / f"{name}.ino"
    if not path.exists():
        print(f"нет файла {path}")
        return
    lines = path.read_text(encoding="utf-8").splitlines()
    lo = (first or 1) - 1
    hi = last or len(lines)
    print(f"--- {path.name} (строки {lo + 1}-{hi} из {len(lines)}) ---")
    for i in range(lo, min(hi, len(lines))):
        print(f"{i + 1:4} | {lines[i]}")


@dataclass
class Obstacle:
    """Круглое препятствие в мире модели (координаты в сантиметрах)."""

    x: float
    y: float
    radius: float = 6.0


@dataclass
class World:
    """Плоский мир 200x200 см, по краям — стены."""

    width: float = 200.0
    height: float = 200.0
    obstacles: list[Obstacle] = field(default_factory=list)

    def ray_distance(self, x: float, y: float, heading_deg: float,
                     max_cm: float = 400.0) -> float:
        """Расстояние от точки по направлению до ближайшей преграды."""
        rad = math.radians(heading_deg)
        dx, dy = math.cos(rad), math.sin(rad)
        best = max_cm

        # Стены: луч упирается в каждую из четырёх плоскостей.
        for plane_x in (0.0, self.width):
            if abs(dx) > 1e-9:
                t = (plane_x - x) / dx
                if t > 0:
                    best = min(best, t)
        for plane_y in (0.0, self.height):
            if abs(dy) > 1e-9:
                t = (plane_y - y) / dy
                if t > 0:
                    best = min(best, t)

        # Круги: решаем квадратное уравнение для луча и окружности.
        for ob in self.obstacles:
            ox, oy = x - ob.x, y - ob.y
            b = 2 * (ox * dx + oy * dy)
            c = ox * ox + oy * oy - ob.radius * ob.radius
            disc = b * b - 4 * c
            if disc < 0:
                continue
            t = (-b - math.sqrt(disc)) / 2
            if t > 0:
                best = min(best, t)
        return best


def make_world(seed: int = 7, count: int = 6) -> World:
    """Собирает мир со случайными препятствиями (воспроизводимо по seed)."""
    rng = random.Random(seed)
    world = World()
    for _ in range(count):
        world.obstacles.append(
            Obstacle(
                x=rng.uniform(30, world.width - 30),
                y=rng.uniform(30, world.height - 30),
                radius=rng.uniform(4, 9),
            )
        )
    return world


class SimBoard:
    """Модель робота, которая отвечает как настоящая плата.

    Повторяет логику скетчей модуля: те же команды, те же строки телеметрии,
    тот же автомат объезда препятствий. Нужна, чтобы урок проходился без
    железа, и чтобы проверять свои программы до включения робота.
    """

    def __init__(self, world: World | None = None, seed: int = 1,
                 board_name: str = "uno-r4-wifi", adc_max: int = 1023,
                 obstacles_ahead: float = 45.0):
        self.world = world or make_world(seed=seed)
        self.rng = random.Random(seed)
        self.board_name = board_name
        self.adc_max = adc_max
        self.x = 100.0
        self.y = 100.0
        self.heading = 0.0          # 0 — на восток, растёт против часовой
        self.left = 0
        self.right = 0
        self.mode = "MAN"
        self.state = "IDLE"
        self.threshold = 25
        self.led = 0
        self._t0 = time.monotonic()
        self._last = self._t0
        self.ms = 0
        self._telemetry_on = False
        self._telemetry_period = 200
        self._next_telemetry = 0
        self._outbox: list[str] = []
        self.last_events: list[Event] = []
        self._state_timer = 0.0
        self.odometry_cm = 0.0
        self.turn_deg = 0.0
        self.log: list[Telemetry | Event] = []
        self._boot(obstacles_ahead)
        self._last = time.monotonic()

    # -- служебное ---------------------------------------------------------
    def _boot(self, obstacles_ahead: float) -> None:
        # Ставим одно препятствие прямо по курсу — так интереснее смотреть,
        # как робот его объезжает.
        self.world.obstacles.append(
            Obstacle(self.x + obstacles_ahead, self.y, radius=7.0))
        self._outbox.append("# BOOT sim")
        self._outbox.append(f"PONG {self.board_name} sim 1.0")
        self._outbox.append(f"E,0,BOOT,{self.board_name}")

    def _emit(self, line: str) -> None:
        self._outbox.append(line)

    def _event(self, name: str, value: str = "") -> None:
        self._emit(f"E,{self.ms},{name},{value}")

    # -- время -------------------------------------------------------------
    def advance(self, seconds: float) -> None:
        """Прокручивает модель на ``seconds`` секунд."""
        step = 0.02
        left = seconds
        while left > 0:
            dt = min(step, left)
            self._step(dt)
            left -= dt

    def _step(self, dt: float) -> None:
        self.ms += int(dt * 1000)
        # Скорость считаем с учётом мёртвой зоны: команда 20 не двигает
        # робота, хотя плата её приняла и честно сообщает в телеметрии.
        speed = (speed_for_command(self.left)
                 + speed_for_command(self.right)) / 2
        turn = (self.right - self.left) / 2 / 255 * MAX_TURN_DEG_S
        rad = math.radians(self.heading)
        self.x += math.cos(rad) * speed * dt
        self.y += math.sin(rad) * speed * dt
        self.heading = (self.heading + turn * dt) % 360
        self.odometry_cm += abs(speed) * dt
        self.turn_deg += abs(turn) * dt
        self._state_timer += dt

        if self.mode == "AUTO":
            self._auto_step(dt)

        if self._telemetry_on and self.ms >= self._next_telemetry:
            self._next_telemetry = self.ms + self._telemetry_period
            self._emit(self.telemetry_line())

    def _auto_step(self, dt: float) -> None:
        """Тот же автомат, что в скетче урока 9."""
        dist = self.distance_cm()
        if self.state == "DRIVE":
            if dist < self.threshold:
                self._stop()
                self.state = "STOP"
                self._state_timer = 0.0
                self._event("OBSTACLE", f"{dist}")
        elif self.state == "STOP":
            if self._state_timer > 0.2:
                self._set_motors(-120, -120)
                self.state = "BACK"
                self._state_timer = 0.0
        elif self.state == "BACK":
            if self._state_timer > 0.5 or dist > 35:
                self._set_motors(-120, 120)
                self.state = "TURN"
                self._state_timer = 0.0
        elif self.state == "TURN":
            if self._state_timer > 0.8:
                self._set_motors(150, 150)
                self.state = "DRIVE"
                self._state_timer = 0.0
                self._event("CLEAR")
        elif self.state == "IDLE":
            self._set_motors(150, 150)
            self.state = "DRIVE"
            self._state_timer = 0.0

    def _stop(self) -> None:
        self.left = self.right = 0

    def _set_motors(self, left: int, right: int) -> None:
        self.left = max(-255, min(255, int(left)))
        self.right = max(-255, min(255, int(right)))

    # -- измерения ---------------------------------------------------------
    def distance_cm(self) -> int:
        raw = self.world.ray_distance(self.x, self.y, self.heading)
        noisy = raw + self.rng.gauss(0, 0.8)
        if noisy < 2:
            noisy = 2
        return int(round(min(400, noisy)))

    def light_raw(self) -> int:
        base = 0.5 + 0.4 * math.sin(self.ms / 5000)
        noisy = base * self.adc_max + self.rng.gauss(0, self.adc_max * 0.01)
        return int(max(0, min(self.adc_max, noisy)))

    def telemetry_line(self) -> str:
        return (f"T,{self.ms},{self.distance_cm()},{self.light_raw()},"
                f"{self.left},{self.right},{self.mode},{self.state}")

    # -- протокол ----------------------------------------------------------
    def send(self, command: str) -> None:
        """Выполняет команду, как это сделала бы плата."""
        self.advance(0.0)
        parts = command.strip().split()
        if not parts:
            return
        cmd = parts[0].upper()
        try:
            if cmd == "PING":
                self._emit(f"PONG {self.board_name} sim 1.0")
            elif cmd == "LED":
                self.led = int(parts[1])
                self._emit(f"OK LED {self.led}")
            elif cmd == "BEEP":
                self._emit(f"OK BEEP {int(parts[1])}")
            elif cmd == "PWM":
                self._emit(f"OK PWM {int(parts[1])} {int(parts[2])}")
            elif cmd == "M":
                self.mode = "MAN"
                self.state = "DRIVE"
                self._set_motors(int(parts[1]), int(parts[2]))
                self._emit(f"OK M {self.left} {self.right}")
            elif cmd == "STOP":
                self._stop()
                self.state = "IDLE"
                self._emit("OK STOP")
            elif cmd == "MODE":
                self.mode = parts[1].upper()
                if self.mode == "AUTO":
                    self.state = "DRIVE"
                    self._set_motors(150, 150)
                else:
                    self.state = "IDLE"
                    self._stop()
                self._emit(f"OK MODE {self.mode}")
            elif cmd == "TH":
                self.threshold = int(parts[1])
                self._emit(f"OK TH {self.threshold}")
            elif cmd == "T":
                self._telemetry_on = parts[1].upper() == "ON"
                if len(parts) > 2:
                    self._telemetry_period = int(parts[2])
                self._next_telemetry = self.ms
                self._emit(f"OK T {'ON' if self._telemetry_on else 'OFF'} "
                           f"{self._telemetry_period}")
            elif cmd == "STATUS":
                self._emit(self.telemetry_line())
            elif cmd == "CAL":
                self._emit(f"OK CAL 0 {self.adc_max}")
            elif cmd == "I2C":
                self._emit("I2C 0x27")
                self._emit("I2C 0x3C")
                self._emit("I2C END")
            elif cmd == "SCAN":
                self._emit("OK SCAN")
                for angle in (0, 45, 90, 135, 180):
                    dist = self.world.ray_distance(self.x, self.y, angle)
                    self._emit(f"SCAN,{angle},{int(round(dist))}")
            elif cmd == "RAMP":
                self._emit("OK RAMP")
                for value in range(0, 256, 15):
                    self._emit(f"RAMP,{value}")
                self._emit("RAMP,END")
            elif cmd == "ODO":
                self._emit(f"OK ODO {self.odometry_cm:.0f} {self.turn_deg:.0f}")
            else:
                self._emit(f"ERR UNKNOWN {cmd}")
        except (IndexError, ValueError):
            self._emit(f"ERR ARGS {command.strip()}")

    def read_lines(self, seconds: float = 2.0) -> list[str]:
        """Прокручивает модель и отдаёт накопленные строки."""
        self.advance(seconds)
        out, self._outbox = self._outbox, []
        return out

    def read_line(self, timeout: float = 1.0) -> str | None:
        lines = self.read_lines(timeout)
        return lines[0] if lines else None

    def press(self, ms: int = 100) -> list[str]:
        """Нажимает кнопку в модели: два события и переключение светодиода."""
        self.advance(0.01)
        self.led = 0 if self.led else 1
        self._event("BTN", "1")
        self.advance(ms / 1000)
        self._event("BTN", "0")
        return self.read_lines(0)

    def query(self, command: str, seconds: float = 0.5) -> list[str]:
        self.send(command)
        return self.read_lines(seconds)

    def telemetry(self, seconds: float = 5.0):
        """Поток телеметрии из модели (как у настоящей платы).

        События, пришедшие за это время, складываются в ``last_events``.
        """
        self.send(f"T ON {self._telemetry_period}")
        self.last_events = []
        step = 0.05
        done = 0.0
        while done < seconds:
            self.advance(step)
            done += step
            for line in self.read_lines(0):
                obj = parse_line(line)
                if isinstance(obj, Telemetry):
                    yield obj
                elif isinstance(obj, Event):
                    self.last_events.append(obj)
        self.send("T OFF")

    def close(self) -> None:
        pass

    def __enter__(self) -> "SimBoard":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


# ---------------------------------------------------------------------------
# Подключение: плата, если есть, иначе модель
# ---------------------------------------------------------------------------

def connect(prefer_port: str | None = None, baud: int = BAUD,
            seed: int = 1, adc_max: int = 1023,
            board_name: str = "uno-r4-wifi"):
    """Возвращает :class:`Board`, если плата найдена, иначе :class:`SimBoard`.

    Второй элемент результата — строка-объяснение, что именно подключилось.
    В ноутбуке её печатают, чтобы ученик всегда видел режим работы::

        board, note = al.connect()
        print(note)
    """
    port = find_board(prefer_port)
    if port:
        try:
            return Board(port, baud), f"плата на порту {port}"
        except Exception as exc:  # плата занята монитором порта и т.п.
            return (SimBoard(seed=seed, adc_max=adc_max,
                             board_name=board_name),
                    f"порт {port} не открылся ({exc}); включена модель")
    return (SimBoard(seed=seed, adc_max=adc_max, board_name=board_name),
            "плата не найдена — включена модель робота")


# ---------------------------------------------------------------------------
# Данные: сохранение, загрузка, график
# ---------------------------------------------------------------------------

FIELDS = ["ms", "dist_cm", "light", "left", "right", "mode", "state"]


def save_csv(rows, path: str | Path) -> Path:
    """Сохраняет список :class:`Telemetry` в CSV (заголовок + строки)."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(",".join(FIELDS) + "\n")
        for row in rows:
            f.write(",".join(str(getattr(row, name)) for name in FIELDS) + "\n")
    return path


def load_csv(path: str | Path) -> list[Telemetry]:
    """Читает CSV, сохранённый :func:`save_csv`."""
    rows = []
    with Path(path).open(encoding="utf-8") as f:
        header = f.readline().strip().split(",")
        for line in f:
            if not line.strip():
                continue
            values = line.strip().split(",")
            data = dict(zip(header, values))
            rows.append(Telemetry(
                ms=int(data["ms"]),
                dist_cm=int(data["dist_cm"]),
                light=int(data["light"]),
                left=int(data["left"]),
                right=int(data["right"]),
                mode=data.get("mode", ""),
                state=data.get("state", ""),
            ))
    return rows


def plot_telemetry(rows, title: str = "Телеметрия робота",
                   path: str | Path | None = None):
    """Рисует три графика: дистанция, свет, скорости моторов.

    Возвращает объект ``Figure``. Если ``path`` задан — сохраняет картинку.
    Если matplotlib не установлен, печатает простую таблицу-график
    в текстовом виде и возвращает ``None``: урок от этого не падает.
    """
    rows = list(rows)
    if not rows:
        raise ValueError("нет данных для графика")

    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from matplotlib import rcParams
    except ImportError:
        ascii_plot(rows, title)
        return None

    rcParams["font.family"] = ["DejaVu Sans"]
    rcParams["axes.unicode_minus"] = False

    t = [r.ms / 1000 for r in rows]

    fig, axes = plt.subplots(3, 1, figsize=(9, 7), sharex=True)
    axes[0].plot(t, [r.dist_cm for r in rows], color="#1F4E79")
    axes[0].set_ylabel("дистанция, см")
    axes[0].axhline(25, color="#C0392B", linestyle="--", linewidth=1,
                    label="порог 25 см")
    axes[0].legend(loc="upper right", fontsize=8)

    axes[1].plot(t, [r.light for r in rows], color="#C9A227")
    axes[1].set_ylabel("свет, отсчёты")

    axes[2].plot(t, [r.left for r in rows], label="левый мотор")
    axes[2].plot(t, [r.right for r in rows], label="правый мотор")
    axes[2].set_ylabel("скорость, -255..255")
    axes[2].set_xlabel("время, с")
    axes[2].legend(loc="upper right", fontsize=8)

    for ax in axes:
        ax.grid(alpha=0.3)
    axes[0].set_title(title)
    fig.tight_layout()
    if path:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(path, dpi=110)
    return fig


def ascii_plot(rows, title: str = "Телеметрия робота",
               width: int = 46, step: int | None = None) -> None:
    """Текстовый график: работает без matplotlib.

    Печатает дистанцию и скорости моторов «столбиками» — грубо, зато
    видно, где робот тормозил и разворачивался.
    """
    rows = list(rows)
    if not rows:
        print("нет данных")
        return
    if step is None:
        step = max(1, len(rows) // 24)
    sample = rows[::step][:24]

    print(f"\n{title}")
    print(f"{'время':>7} {'дист':>5}  дистанция")
    peak = max((r.dist_cm for r in sample), default=1) or 1
    for row in sample:
        bar = "█" * max(1, int(row.dist_cm / peak * width))
        print(f"{row.ms / 1000:>7.1f} {row.dist_cm:>5}  {bar}")

    print(f"\n{'время':>7} {'Л/П':>9}  моторы (Л — влево, П — вправо)")
    for row in sample:
        left = "◀" * max(0, int(abs(row.left) / 60)) if row.left < 0 else "▶" * int(row.left / 60)
        right = "◀" * max(0, int(abs(row.right) / 60)) if row.right < 0 else "▶" * int(row.right / 60)
        print(f"{row.ms / 1000:>7.1f} {row.left:>4}/{row.right:<4}  {left:<8}|{right}")


# ---------------------------------------------------------------------------
# WiFi: страница робота
# ---------------------------------------------------------------------------

def fetch_page(url: str, timeout: float = 3.0) -> str:
    """Забирает HTML-страницу робота и возвращает текст.

    Пример::

        html = al.fetch_page("http://192.168.1.57/")
    """
    import urllib.request

    with urllib.request.urlopen(url, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def parse_page(html: str) -> dict:
    """Вытаскивает из страницы робота числа.

    На странице есть блоки вида::

        <div class=row>Дистанция: <span class=val>42</span> см</div>
        <div class=row>Свет: <span class=val>61</span> %</div>
        <div class=row>Моторы: 150 / 150</div>

    Возвращает словарь с ключами ``dist_cm``, ``light``, ``left``,
    ``right``. Чего нет на странице — то ``None``.
    """
    import re

    def number_after(label: str):
        match = re.search(label + r"[^0-9\-]*(-?\d+)", html, re.IGNORECASE)
        return int(match.group(1)) if match else None

    motors = re.search(r"Моторы:\s*(-?\d+)\s*/\s*(-?\d+)", html)
    return {
        "dist_cm": number_after("Дистанция"),
        "light": number_after("Свет"),
        "left": int(motors.group(1)) if motors else None,
        "right": int(motors.group(2)) if motors else None,
    }
