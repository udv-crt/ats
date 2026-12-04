/*
  Урок 3. ШИМ: управляем скоростью одного мотора.

  Проводка (драйвер L298N, левый канал):
    ENA (пин 9)  — скорость (ШИМ);
    IN1 (пин 7)  — направление;
    IN2 (пин 8)  — направление (в противофазе к IN1);
    OUT1/OUT2    — к мотору;
    GND драйвера — к GND платы (обязательно!);
    +12V драйвера — к батарее, +5V драйвера — к 5V платы.

  Что делает:
    - по команде PWM <пин> <0..255> выставляет ШИМ на пине;
    - по команде M <лев> <прав> задаёт скорость левого мотора
      (знак — направление, модуль — скорость 0..255);
    - по команде RAMP прогоняет 0..255 и обратно, печатая шаги:
      так ученик находит мёртвую зону драйвера;
    - STOP останавливает мотор.

  Команды:
    PING                     -> PONG <плата> u03 1.0
    PWM <пин> <0..255>       -> OK PWM 9 128
    M <лев> <прав>           -> OK M 120 0
    RAMP                     -> OK RAMP (дальше идут строки RAMP,<значение>)
    STOP                     -> OK STOP

  Почему 255 — это «полный газ»:
    analogWrite() принимает 0..255 (8 бит). На AVR это аппаратный ШИМ,
    на Uno R4 WiFi — тоже, частота по умолчанию 490 Гц, как у AVR.
    Мотору важен не код, а среднее напряжение: 128 — это примерно
    половина питания, поэтому мотор крутится медленнее.
*/

#if defined(ARDUINO_UNOR4_WIFI)
  const char BOARD_NAME[] = "uno-r4-wifi";
#elif defined(ARDUINO_ARCH_AVR)
  const char BOARD_NAME[] = "mega";
#else
  const char BOARD_NAME[] = "unknown";
#endif

const int PIN_ENA = 9;    // скорость левого мотора (ШИМ)
const int PIN_IN1 = 7;    // направление
const int PIN_IN2 = 8;    // направление

// Мёртвая зона: при малых значениях мотор гудит, но не крутится.
// Подбирается опытом на своём роботе — здесь 40 из 255.
const int MOTOR_MIN_PWM = 40;

int currentSpeed = 0;

// ---------------------------------------------------------------------------

void setMotor(int speed) {
  if (speed > 255)  speed = 255;
  if (speed < -255) speed = -255;

  if (speed > 0) {
    digitalWrite(PIN_IN1, HIGH);
    digitalWrite(PIN_IN2, LOW);
  } else if (speed < 0) {
    digitalWrite(PIN_IN1, LOW);
    digitalWrite(PIN_IN2, HIGH);
    speed = -speed;
  } else {
    digitalWrite(PIN_IN1, LOW);
    digitalWrite(PIN_IN2, LOW);
    analogWrite(PIN_ENA, 0);
    currentSpeed = 0;
    return;
  }

  // Поднимаем малые скорости до мёртвой зоны, чтобы робот
  // не «залипал» на команде 20.
  if (speed > 0 && speed < MOTOR_MIN_PWM) {
    speed = MOTOR_MIN_PWM;
  }

  analogWrite(PIN_ENA, speed);
  currentSpeed = (digitalRead(PIN_IN1) == HIGH) ? speed : -speed;
}

void ramp() {
  Serial.println("OK RAMP");
  for (int v = 0; v <= 255; v += 15) {
    setMotor(v);
    Serial.print("RAMP,");
    Serial.println(v);
    delay(250);
  }
  for (int v = 255; v >= 0; v -= 15) {
    setMotor(v);
    Serial.print("RAMP,");
    Serial.println(v);
    delay(250);
  }
  setMotor(0);
  Serial.println("RAMP,END");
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
    Serial.println(" u03 1.0");
  } else if (word == "PWM") {
    int sp = arg.indexOf(' ');
    int pin = arg.toInt();
    int value = (sp > 0) ? arg.substring(sp + 1).toInt() : 0;
    if (pin >= 0 && pin < 20 && value >= 0 && value <= 255) {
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
    int right = (sp > 0) ? arg.substring(sp + 1).toInt() : 0;
    setMotor(left);
    Serial.print("OK M ");
    Serial.print(left);
    Serial.print(' ');
    Serial.println(right);
  } else if (word == "RAMP") {
    ramp();
  } else if (word == "STOP") {
    setMotor(0);
    Serial.println("OK STOP");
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
  setMotor(0);

  Serial.print("# BOOT ");
  Serial.println(BOARD_NAME);
  Serial.println("# ready");
}

void loop() {
  readSerial();
}
