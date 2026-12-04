/*
  Урок 4. Ультразвуковой дальномер HC-SR04 и сервопривод-«голова».

  Проводка:
    HC-SR04: VCC -> 5V, GND -> GND, TRIG -> пин 6, ECHO -> пин 5;
    сервопривод: + (красный) -> 5V, - (коричневый) -> GND,
                 сигнал (оранжевый) -> пин 11.

  Что делает:
    - измеряет расстояние импульсом 10 мкс на TRIG и замером длины
      ответа на ECHO (pulseIn);
    - по команде SCAN поворачивает сервопривод на 0/45/90/135/180°
      и печатает расстояния — получается «веер» препятствий;
    - по команде T ON шлёт телеметрию с дистанцией.

  Команды:
    PING            -> PONG <плата> u04 1.0
    SCAN            -> OK SCAN + 5 строк SCAN,<угол>,<см>
    TH <см>         -> OK TH 25
    STATUS          -> одна строка телеметрии
    T ON|OFF [мс]   -> поток телеметрии

  Как считается расстояние:
    звук идёт до препятствия и обратно, поэтому
    см = мкс / 58   (скорость звука 343 м/с => 29 мкс на 1 см в одну сторону).
    Предел HC-SR04 — примерно 400 см, точнее всего до 200 см.
*/

#include <Servo.h>

#if defined(ARDUINO_UNOR4_WIFI)
  const char BOARD_NAME[] = "uno-r4-wifi";
#elif defined(ARDUINO_ARCH_AVR)
  const char BOARD_NAME[] = "mega";
#else
  const char BOARD_NAME[] = "unknown";
#endif

const int PIN_TRIG = 6;
const int PIN_ECHO = 5;
const int PIN_SERVO = 11;

const int MAX_DISTANCE_CM = 400;

Servo head;
int headAngle = 90;
int threshold = 25;
bool telemetryOn = false;
unsigned long telemetryPeriod = 200;
unsigned long lastTelemetry = 0;

// ---------------------------------------------------------------------------

int measureCm() {
  // Импульс запуска: 10 мкс высокого уровня.
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);

  // Ждём ответ: pulseIn вернёт длительность HIGH в микросекундах
  // или 0, если ответа не было за timeout.
  unsigned long us = pulseIn(PIN_ECHO, HIGH, 30000UL);
  if (us == 0) {
    return MAX_DISTANCE_CM;
  }
  long cm = (long)us / 58;
  if (cm > MAX_DISTANCE_CM) {
    cm = MAX_DISTANCE_CM;
  }
  return (int)cm;
}

int measureCmMedian() {
  // Три замера и медиана: одиночный замер часто врёт из-за помех.
  int a = measureCm();
  delay(5);
  int b = measureCm();
  delay(5);
  int c = measureCm();
  int lo = min(a, min(b, c));
  int hi = max(a, max(b, c));
  return a + b + c - lo - hi;   // средний из трёх
}

void lookAt(int angle) {
  headAngle = constrain(angle, 0, 180);
  head.write(headAngle);
  delay(350);          // сервоприводу нужно время доехать
}

void scan() {
  Serial.println("OK SCAN");
  for (int angle = 0; angle <= 180; angle += 45) {
    lookAt(angle);
    int cm = measureCmMedian();
    Serial.print("SCAN,");
    Serial.print(angle);
    Serial.print(',');
    Serial.println(cm);
  }
  lookAt(90);
}

void printTelemetry() {
  Serial.print("T,");
  Serial.print(millis());
  Serial.print(',');
  Serial.print(measureCmMedian());
  Serial.print(",0,0,0,MAN,");
  Serial.println(headAngle);
}

void handleCommand(const String &line) {
  String cmd = line;
  cmd.trim();
  if (cmd.length() == 0) {
    return;
  }

  String word = cmd;
  String arg = "";
  int space = cmd.indexOf(' ');
  if (space > 0) {
    word = cmd.substring(0, space);
    arg = cmd.substring(space + 1);
    arg.trim();
  }
  word.toUpperCase();

  if (word == "PING") {
    Serial.print("PONG ");
    Serial.print(BOARD_NAME);
    Serial.println(" u04 1.0");
  } else if (word == "SCAN") {
    scan();
  } else if (word == "TH") {
    threshold = arg.toInt();
    Serial.print("OK TH ");
    Serial.println(threshold);
  } else if (word == "STATUS") {
    printTelemetry();
  } else if (word == "T") {
    String mode = arg;
    mode.trim();
    mode.toUpperCase();
    int sp = arg.indexOf(' ');
    if (sp > 0) {
      long period = arg.substring(sp + 1).toInt();
      if (period >= 50) {
        telemetryPeriod = period;
      }
    }
    telemetryOn = mode.startsWith("ON");
    Serial.print("OK T ");
    Serial.print(telemetryOn ? "ON" : "OFF");
    Serial.print(' ');
    Serial.println(telemetryPeriod);
  } else {
    Serial.print("ERR UNKNOWN ");
    Serial.println(word);
  }
}

void readSerial() {
  static String buffer = "";
  while (Serial.available() > 0) {
    char c = (char)Serial.read();
    if (c == '\n' || c == '\r') {
      if (buffer.length() > 0) {
        handleCommand(buffer);
        buffer = "";
      }
    } else {
      buffer += c;
      if (buffer.length() > 60) {
        buffer = "";
      }
    }
  }
}

// ---------------------------------------------------------------------------

void setup() {
  Serial.begin(9600);
  unsigned long t0 = millis();
  while (!Serial && (millis() - t0) < 3000) { }

  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  digitalWrite(PIN_TRIG, LOW);

  head.attach(PIN_SERVO);
  lookAt(90);

  Serial.print("# BOOT ");
  Serial.println(BOARD_NAME);
  Serial.println("# ready");
}

void loop() {
  readSerial();

  if (telemetryOn && millis() - lastTelemetry >= telemetryPeriod) {
    lastTelemetry = millis();
    printTelemetry();
  }
}
