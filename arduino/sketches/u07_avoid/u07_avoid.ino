/*
  Урок 7. Конечный автомат: робот объезжает препятствия сам.

  Проводка — как в уроках 4 и 6, вместе:
    моторы:      ENA 9, IN1 7, IN2 8, ENB 10, IN3 12, IN4 13
    дальномер:   TRIG 6, ECHO 5
    биппер:      4
    кнопка:      2

  Что делает:
    - в режиме AUTO едет вперёд, пока впереди больше порога;
    - увидел препятствие ближе порога -> STOP -> BACK -> TURN -> DRIVE;
    - в режиме MAN слушается команд M;
    - каждое решение печатает событием E,<мс>,<имя>,<значение>.

  Автомат — это четыре состояния и правила перехода между ними:

      DRIVE --(близко)--> STOP --(0,2 с)--> BACK --(0,5 с)--> TURN --(0,8 с)--> DRIVE

  Смысл: вместо «если близко, то дёрнуться» робот проходит понятную
  последовательность и не застревает между двумя решениями.

  Команды:
    PING             -> PONG <плата> u07 1.0
    MODE AUTO|MAN    -> OK MODE AUTO
    M <лев> <прав>   -> OK M 150 150   (только в режиме MAN)
    TH <см>          -> OK TH 25
    STOP             -> OK STOP
    STATUS           -> одна строка телеметрии
    T ON|OFF [мс]    -> поток телеметрии

  События:
    E,<мс>,OBSTACLE,<см>   увидели препятствие
    E,<мс>,CLEAR            путь свободен, снова едем
    E,<мс>,STATE,<имя>      смена состояния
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
const int PIN_TRIG = 6;
const int PIN_ECHO = 5;
const int PIN_BUZZER = 4;
const int PIN_BUTTON = 2;

const int MOTOR_MIN_PWM = 40;
const int MAX_DISTANCE_CM = 400;

// Скорости подобранны для учебного робота: если ваш едет слишком
// резво, уменьшите DRIVE_SPEED до 120.
const int DRIVE_SPEED = 150;
const int BACK_SPEED = 120;
const int TURN_SPEED = 130;

int threshold = 25;
bool autoMode = true;
bool telemetryOn = false;
unsigned long telemetryPeriod = 200;
unsigned long lastTelemetry = 0;

enum State { ST_IDLE, ST_DRIVE, ST_STOP, ST_BACK, ST_TURN };
State state = ST_IDLE;
unsigned long stateSince = 0;
int speedLeft = 0;
int speedRight = 0;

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
  Serial.print("E,");
  Serial.print(millis());
  Serial.print(",STATE,");
  Serial.println(stateName(next));
}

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
  delay(5);
  int b = measureCm();
  delay(5);
  int c = measureCm();
  int lo = min(a, min(b, c));
  int hi = max(a, max(b, c));
  return a + b + c - lo - hi;
}

// ---------------------------------------------------------------------------

void driveStep(int dist) {
  unsigned long elapsed = millis() - stateSince;

  switch (state) {
    case ST_IDLE:
      if (autoMode) {
        setMotors(DRIVE_SPEED, DRIVE_SPEED);
        setState(ST_DRIVE);
      }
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
        setMotors(-TURN_SPEED, TURN_SPEED);   // разворот на месте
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

void printTelemetry(int dist) {
  Serial.print("T,");
  Serial.print(millis());
  Serial.print(',');
  Serial.print(dist);
  Serial.print(',');
  Serial.print(0);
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
    Serial.println(" u07 1.0");
  } else if (word == "MODE") {
    String m = arg;
    m.trim();
    m.toUpperCase();
    autoMode = (m == "AUTO");
    if (!autoMode) {
      setMotors(0, 0);
      setState(ST_IDLE);
    } else {
      setState(ST_DRIVE);
      setMotors(DRIVE_SPEED, DRIVE_SPEED);
    }
    Serial.print("OK MODE ");
    Serial.println(autoMode ? "AUTO" : "MAN");
  } else if (word == "M") {
    if (autoMode) {
      Serial.println("ERR AUTO");
    } else {
      int sp = arg.indexOf(' ');
      int left = arg.toInt();
      int right = (sp > 0) ? arg.substring(sp + 1).toInt() : left;
      setMotors(left, right);
      Serial.print("OK M ");
      Serial.print(speedLeft);
      Serial.print(' ');
      Serial.println(speedRight);
    }
  } else if (word == "TH") {
    threshold = arg.toInt();
    Serial.print("OK TH ");
    Serial.println(threshold);
  } else if (word == "STOP") {
    setMotors(0, 0);
    setState(ST_IDLE);
    Serial.println("OK STOP");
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
  pinMode(PIN_BUTTON, INPUT_PULLUP);
  setMotors(0, 0);

  Serial.print("# BOOT ");
  Serial.println(BOARD_NAME);
  Serial.println("# ready");

  setState(ST_IDLE);
}

void loop() {
  readSerial();

  int dist = measureCmMedian();
  if (autoMode) {
    driveStep(dist);
  }

  if (telemetryOn && millis() - lastTelemetry >= telemetryPeriod) {
    lastTelemetry = millis();
    printTelemetry(dist);
  }
}
