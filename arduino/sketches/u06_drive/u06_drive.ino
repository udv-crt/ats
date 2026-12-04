/*
  Урок 6. Дифференциальный привод: два мотора, повороты, одометрия.

  Проводка (драйвер L298N):
    левый мотор:  ENA -> 9 (ШИМ), IN1 -> 7, IN2 -> 8
    правый мотор: ENB -> 10 (ШИМ), IN3 -> 12, IN4 -> 13
    GND драйвера -> GND платы, +12V -> батарея, +5V -> 5V платы
    (если у драйвера есть перемычка 5V-EN, питание 5 В можно не подводить).

  Как ездит робот:
    оба мотора вперёд и одинаково  -> едет прямо;
    левый медленнее правого        -> поворот налево;
    моторы в разные стороны        -> разворот на месте.

  Что делает:
    - по команде M <лев> <прав> задаёт скорости от -255 до 255;
    - сам поднимает малые скорости до мёртвой зоны MOTOR_MIN_PWM;
    - считает пройденный путь и поворот по времени работы моторов;
    - по команде ODO печатает пройденное расстояние и суммарный поворот.

  Команды:
    PING             -> PONG <плата> u06 1.0
    M <лев> <прав>   -> OK M 120 120
    STOP             -> OK STOP
    ODO              -> OK ODO <см> <град>
    TRIM <множитель> -> OK TRIM 1.05   (поправка правого мотора)

  Зачем TRIM:
    два одинаковых на вид мотора крутятся по-разному: у одного больше
    трение, у другого шестерни легче. Из-за этого робот уезжает в сторону.
    Поправка TRIM умножает скорость одного мотора, чтобы робот ехал прямо.
*/

#if defined(ARDUINO_UNOR4_WIFI)
  const char BOARD_NAME[] = "uno-r4-wifi";
#elif defined(ARDUINO_ARCH_AVR)
  const char BOARD_NAME[] = "mega";
#else
  const char BOARD_NAME[] = "unknown";
#endif

const int PIN_ENA = 9;
const int PIN_IN1 = 7;
const int PIN_IN2 = 8;
const int PIN_ENB = 10;
const int PIN_IN3 = 12;
const int PIN_IN4 = 13;

const int MOTOR_MIN_PWM = 40;      // мёртвая зона драйвера
const float CM_PER_SECOND_AT_255 = 28.0;   // измеряется опытом
const float DEG_PER_SECOND_AT_255 = 120.0; // поворот на месте

int speedLeft = 0;
int speedRight = 0;
float trim = 1.0;

float odometryCm = 0;
float odometryDeg = 0;
unsigned long lastOdoMs = 0;

// ---------------------------------------------------------------------------

void applyMotor(int pinEn, int pinA, int pinB, int speed, float correction) {
  int s = (int)(speed * correction);
  if (s > 255)  s = 255;
  if (s < -255) s = -255;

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
  applyMotor(PIN_ENA, PIN_IN1, PIN_IN2, speedLeft, 1.0);
  applyMotor(PIN_ENB, PIN_IN3, PIN_IN4, speedRight, trim);
}

void stopMotors() {
  setMotors(0, 0);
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
    Serial.println(" u06 1.0");
  } else if (word == "M") {
    int sp = arg.indexOf(' ');
    int left = arg.toInt();
    int right = (sp > 0) ? arg.substring(sp + 1).toInt() : left;
    setMotors(left, right);
    Serial.print("OK M ");
    Serial.print(speedLeft);
    Serial.print(' ');
    Serial.println(speedRight);
  } else if (word == "STOP") {
    stopMotors();
    Serial.println("OK STOP");
  } else if (word == "ODO") {
    Serial.print("OK ODO ");
    Serial.print((long)odometryCm);
    Serial.print(' ');
    Serial.println((long)odometryDeg);
  } else if (word == "TRIM") {
    float value = arg.toFloat();
    if (value > 0.5 && value < 1.5) {
      trim = value;
      setMotors(speedLeft, speedRight);
    }
    Serial.print("OK TRIM ");
    Serial.println(trim, 3);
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
  stopMotors();
  lastOdoMs = millis();

  Serial.print("# BOOT ");
  Serial.println(BOARD_NAME);
  Serial.println("# ready");
}

void loop() {
  readSerial();
  updateOdometry();
}
