/*
  Урок 8. Полный протокол: команды, телеметрия и события.

  Это «взрослая» прошивка робота: она собирает всё, что было в уроках 1–7,
  и говорит с компьютером строками. Такая прошивка не меняется, когда вы
  пишете новую программу на Python — меняется только то, что вы отправляете
  и как читаете ответы.

  Проводка:
    моторы:      ENA 9, IN1 7, IN2 8, ENB 10, IN3 12, IN4 13
    дальномер:   TRIG 6, ECHO 5
    биппер:      4
    светодиод:   3
    кнопка:      2
    фоторезистор: A0
    I2C-дисплей: SDA/SCL (A4/A5 на R4, 20/21 на Mega)

  Команды (одна строка — одна команда, аргументы через пробел):
    PING                 -> PONG <плата> u08 1.0
    LED 0|1              -> OK LED 1
    BEEP <мс>            -> OK BEEP 100
    PWM <пин> <0..255>   -> OK PWM 9 128
    M <лев> <прав>       -> OK M 120 120
    STOP                 -> OK STOP
    MODE AUTO|MAN        -> OK MODE AUTO
    TH <см>              -> OK TH 25
    CAL                  -> OK CAL <min> <max>
    ODO                  -> OK ODO <см> <град>
    I2C                  -> I2C 0x27 ... I2C END
    STATUS               -> одна строка телеметрии
    T ON|OFF [мс]        -> OK T ON 200

  Ответы:
    T,<мс>,<дист>,<свет>,<лев>,<прав>,<режим>,<состояние>
    E,<мс>,<имя>,<значение>
    OK ... / PONG ... / ERR ...
    # ...  — служебные строки

  Правило хорошего тона: на каждую команду — ровно один ответ OK/ERR.
  Тогда программа на компьютере может дождаться ответа и точно знать,
  что плата команду приняла.
*/

#include <Wire.h>

#if defined(ARDUINO_UNOR4_WIFI)
  const char BOARD_NAME[] = "uno-r4-wifi";
#elif defined(ARDUINO_ARCH_AVR)
  const char BOARD_NAME[] = "mega";
#else
  const char BOARD_NAME[] = "unknown";
#endif

// --- пины -----------------------------------------------------------------
const int PIN_ENA = 9;
const int PIN_IN1 = 7;
const int PIN_IN2 = 8;
const int PIN_ENB = 10;
const int PIN_IN3 = 12;
const int PIN_IN4 = 13;
const int PIN_TRIG = 6;
const int PIN_ECHO = 5;
const int PIN_BUZZER = 4;
const int PIN_LED_GREEN = 3;
const int PIN_BUTTON = 2;
const int PIN_LIGHT = A0;

// --- настройки ------------------------------------------------------------
const int MOTOR_MIN_PWM = 40;
const int MAX_DISTANCE_CM = 400;
const int DRIVE_SPEED = 150;
const int BACK_SPEED = 120;
const int TURN_SPEED = 130;
const float CM_PER_SECOND_AT_255 = 28.0;
const float DEG_PER_SECOND_AT_255 = 120.0;

// --- состояние ------------------------------------------------------------
enum State { ST_IDLE, ST_DRIVE, ST_STOP, ST_BACK, ST_TURN };

int threshold = 25;
bool autoMode = false;
bool telemetryOn = false;
unsigned long telemetryPeriod = 200;
unsigned long lastTelemetry = 0;

State state = ST_IDLE;
unsigned long stateSince = 0;
int speedLeft = 0;
int speedRight = 0;

float odometryCm = 0;
float odometryDeg = 0;
unsigned long lastOdoMs = 0;

int lightMin = 0;
int lightMax = 1023;
bool ledOn = false;

// ---------------------------------------------------------------------------
// Моторы
// ---------------------------------------------------------------------------

void applyMotor(int pinEn, int pinA, int pinB, int speed) {
  int s = constrain(speed, -255, 255);
  if (s == 0) {
    digitalWrite(pinA, LOW);
    digitalWrite(pinB, LOW);
    analogWrite(pinEn, 0);
    return;
  }
  if (s > 0) {
    digitalWrite(pinA, HIGH);
    digitalWrite(pinB, LOW);
  } else {
    digitalWrite(pinA, LOW);
    digitalWrite(pinB, HIGH);
    s = -s;
  }
  if (s < MOTOR_MIN_PWM) {
    s = MOTOR_MIN_PWM;
  }
  analogWrite(pinEn, s);
}

void setMotors(int left, int right) {
  speedLeft = constrain(left, -255, 255);
  speedRight = constrain(right, -255, 255);
  applyMotor(PIN_ENA, PIN_IN1, PIN_IN2, speedLeft);
  applyMotor(PIN_ENB, PIN_IN3, PIN_IN4, speedRight);
}

void updateOdometry() {
  unsigned long now = millis();
  if (lastOdoMs == 0) {
    lastOdoMs = now;
    return;
  }
  float dt = (now - lastOdoMs) / 1000.0;
  lastOdoMs = now;
  float avg = (speedLeft + speedRight) / 2.0 / 255.0;
  float diff = (speedRight - speedLeft) / 2.0 / 255.0;
  odometryCm += avg * CM_PER_SECOND_AT_255 * dt;
  odometryDeg += diff * DEG_PER_SECOND_AT_255 * dt;
}

// ---------------------------------------------------------------------------
// Датчики
// ---------------------------------------------------------------------------

int measureCm() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  unsigned long us = pulseIn(PIN_ECHO, HIGH, 30000UL);
  if (us == 0) {
    return MAX_DISTANCE_CM;
  }
  long cm = (long)us / 58;
  return (int)constrain(cm, 0, (long)MAX_DISTANCE_CM);
}

int measureCmMedian() {
  int a = measureCm();
  delay(3);
  int b = measureCm();
  delay(3);
  int c = measureCm();
  int lo = min(a, min(b, c));
  int hi = max(a, max(b, c));
  return a + b + c - lo - hi;
}

int readLightRaw() {
  long sum = 0;
  for (int i = 0; i < 8; i++) {
    sum += analogRead(PIN_LIGHT);
    delay(2);
  }
  return (int)(sum / 8);
}

int lightPercent(int raw) {
  if (lightMax <= lightMin) {
    return 0;
  }
  long pct = (long)(raw - lightMin) * 100 / (lightMax - lightMin);
  return (int)constrain(pct, 0L, 100L);
}

// ---------------------------------------------------------------------------
// Автомат объезда
// ---------------------------------------------------------------------------

const char *stateName(State s) {
  switch (s) {
    case ST_IDLE:  return "IDLE";
    case ST_DRIVE: return "DRIVE";
    case ST_STOP:  return "STOP";
    case ST_BACK:  return "BACK";
    case ST_TURN:  return "TURN";
  }
  return "?";
}

void setState(State next) {
  state = next;
  stateSince = millis();
}

void driveStep(int dist) {
  unsigned long elapsed = millis() - stateSince;

  switch (state) {
    case ST_IDLE:
      setMotors(0, 0);
      break;

    case ST_DRIVE:
      if (dist < threshold) {
        setMotors(0, 0);
        tone(PIN_BUZZER, 1200, 60);
        Serial.print("E,");
        Serial.print(millis());
        Serial.print(",OBSTACLE,");
        Serial.println(dist);
        setState(ST_STOP);
      }
      break;

    case ST_STOP:
      if (elapsed > 200) {
        setMotors(-BACK_SPEED, -BACK_SPEED);
        setState(ST_BACK);
      }
      break;

    case ST_BACK:
      if (elapsed > 500 || dist > threshold + 10) {
        setMotors(-TURN_SPEED, TURN_SPEED);
        setState(ST_TURN);
      }
      break;

    case ST_TURN:
      if (elapsed > 800) {
        setMotors(DRIVE_SPEED, DRIVE_SPEED);
        Serial.print("E,");
        Serial.print(millis());
        Serial.println(",CLEAR");
        setState(ST_DRIVE);
      }
      break;
  }
}

// ---------------------------------------------------------------------------
// Телеметрия
// ---------------------------------------------------------------------------

void printTelemetry(int dist) {
  Serial.print("T,");
  Serial.print(millis());
  Serial.print(',');
  Serial.print(dist);
  Serial.print(',');
  Serial.print(lightPercent(readLightRaw()));
  Serial.print(',');
  Serial.print(speedLeft);
  Serial.print(',');
  Serial.print(speedRight);
  Serial.print(',');
  Serial.print(autoMode ? "AUTO" : "MAN");
  Serial.print(',');
  Serial.println(stateName(state));
}

// ---------------------------------------------------------------------------
// Команды
// ---------------------------------------------------------------------------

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
    Serial.println(" u08 1.0");

  } else if (word == "LED") {
    ledOn = (arg.toInt() != 0);
    digitalWrite(PIN_LED_GREEN, ledOn ? HIGH : LOW);
    Serial.print("OK LED ");
    Serial.println(ledOn ? 1 : 0);

  } else if (word == "BEEP") {
    int ms = arg.toInt();
    if (ms <= 0) ms = 50;
    tone(PIN_BUZZER, 1000, ms);
    Serial.print("OK BEEP ");
    Serial.println(ms);

  } else if (word == "PWM") {
    int sp = arg.indexOf(' ');
    int pin = arg.toInt();
    int value = (sp > 0) ? arg.substring(sp + 1).toInt() : 0;
    if (value >= 0 && value <= 255) {
      analogWrite(pin, value);
      Serial.print("OK PWM ");
      Serial.print(pin);
      Serial.print(' ');
      Serial.println(value);
    } else {
      Serial.println("ERR ARGS PWM");
    }

  } else if (word == "M") {
    int sp = arg.indexOf(' ');
    int left = arg.toInt();
    int right = (sp > 0) ? arg.substring(sp + 1).toInt() : left;
    if (autoMode) {
      Serial.println("ERR AUTO");
    } else {
      setMotors(left, right);
      Serial.print("OK M ");
      Serial.print(speedLeft);
      Serial.print(' ');
      Serial.println(speedRight);
    }

  } else if (word == "STOP") {
    setMotors(0, 0);
    setState(ST_IDLE);
    Serial.println("OK STOP");

  } else if (word == "MODE") {
    String m = arg;
    m.trim();
    m.toUpperCase();
    autoMode = (m == "AUTO");
    if (autoMode) {
      setMotors(DRIVE_SPEED, DRIVE_SPEED);
      setState(ST_DRIVE);
    } else {
      setMotors(0, 0);
      setState(ST_IDLE);
    }
    Serial.print("OK MODE ");
    Serial.println(autoMode ? "AUTO" : "MAN");

  } else if (word == "TH") {
    threshold = arg.toInt();
    Serial.print("OK TH ");
    Serial.println(threshold);

  } else if (word == "CAL") {
    int raw = readLightRaw();
    lightMin = raw;
    lightMax = raw;
    Serial.print("OK CAL ");
    Serial.print(lightMin);
    Serial.print(' ');
    Serial.println(lightMax);

  } else if (word == "ODO") {
    Serial.print("OK ODO ");
    Serial.print((long)odometryCm);
    Serial.print(' ');
    Serial.println((long)odometryDeg);

  } else if (word == "I2C") {
    for (uint8_t addr = 1; addr < 127; addr++) {
      Wire.beginTransmission(addr);
      if (Wire.endTransmission() == 0) {
        Serial.print("I2C 0x");
        Serial.println(addr, HEX);
      }
    }
    Serial.println("I2C END");

  } else if (word == "STATUS") {
    printTelemetry(measureCmMedian());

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

  pinMode(PIN_ENA, OUTPUT);
  pinMode(PIN_IN1, OUTPUT);
  pinMode(PIN_IN2, OUTPUT);
  pinMode(PIN_ENB, OUTPUT);
  pinMode(PIN_IN3, OUTPUT);
  pinMode(PIN_IN4, OUTPUT);
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  setMotors(0, 0);
  lastOdoMs = millis();

  Serial.print("# BOOT ");
  Serial.println(BOARD_NAME);
  Serial.println("# ready");
}

void loop() {
  readSerial();
  updateOdometry();

  int dist = measureCmMedian();
  if (autoMode) {
    driveStep(dist);
  }

  if (telemetryOn && millis() - lastTelemetry >= telemetryPeriod) {
    lastTelemetry = millis();
    printTelemetry(dist);
  }
}
