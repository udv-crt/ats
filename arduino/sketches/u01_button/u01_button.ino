/*
  Урок 1. Кнопка, светодиод и биппер.

  Проводка:
    пин 2 — кнопка: один вывод на пин 2, второй на GND (вход с подтяжкой);
    пин 3 — светодиод через резистор 220 Ом на GND;
    пин 4 — пьезо-биппер (плюс на пин 4, минус на GND).

  Что делает:
    - кнопка включает и выключает светодиод (нажал — переключилось);
    - каждое нажатие и отпускание печатается строкой-событием;
    - по команде BEEP <мс> пищит;
    - по команде LED 0|1 включает светодиод;
    - PING отвечает PONG.

  Протокол (одна команда — одна строка):
    PING              -> PONG <плата> u01 1.0
    LED 0|1           -> OK LED 1
    BEEP <мс>         -> OK BEEP 100
    BTN               -> BTN 1   (текущее состояние кнопки)

  События:
    E,<мс>,BTN,1      нажали
    E,<мс>,BTN,0      отпустили
*/

#if defined(ARDUINO_UNOR4_WIFI)
  const char BOARD_NAME[] = "uno-r4-wifi";
#elif defined(ARDUINO_ARCH_AVR)
  const char BOARD_NAME[] = "mega";
#else
  const char BOARD_NAME[] = "unknown";
#endif

const int PIN_BUTTON = 2;
const int PIN_LED_GREEN    = 3;
const int PIN_BUZZER = 4;

// Дребезг: механический контакт «звенит» 5–20 мс. Считаем нажатие
// настоящим, только если сигнал продержался дольше DEBOUNCE_MS.
const unsigned long DEBOUNCE_MS = 30;

bool ledOn = false;
int  buttonStable = HIGH;       // состояние после подавления дребезга
int  buttonLastRead = HIGH;     // последнее «сырое» чтение
unsigned long lastChangeMs = 0;

// ---------------------------------------------------------------------------
// Разбор команд из порта
// ---------------------------------------------------------------------------

void handleCommand(const String &line) {
  String cmd = line;
  cmd.trim();
  if (cmd.length() == 0) {
    return;
  }

  String word = cmd;
  int space = cmd.indexOf(' ');
  String arg = "";
  if (space > 0) {
    word = cmd.substring(0, space);
    arg = cmd.substring(space + 1);
    arg.trim();
  }
  word.toUpperCase();

  if (word == "PING") {
    Serial.print("PONG ");
    Serial.print(BOARD_NAME);
    Serial.println(" u01 1.0");
  } else if (word == "LED") {
    ledOn = (arg.toInt() != 0);
    digitalWrite(PIN_LED_GREEN, ledOn ? HIGH : LOW);
    Serial.print("OK LED ");
    Serial.println(ledOn ? 1 : 0);
  } else if (word == "BEEP") {
    int ms = arg.toInt();
    if (ms <= 0) {
      ms = 50;
    }
    tone(PIN_BUZZER, 1000, ms);
    Serial.print("OK BEEP ");
    Serial.println(ms);
  } else if (word == "BTN") {
    Serial.print("BTN ");
    Serial.println(buttonStable == LOW ? 1 : 0);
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
      if (buffer.length() > 60) {   // защита от мусора в порту
        buffer = "";
      }
    }
  }
}

// ---------------------------------------------------------------------------
// Кнопка: дребезг + реакция на изменение
// ---------------------------------------------------------------------------

void pollButton() {
  int reading = digitalRead(PIN_BUTTON);

  if (reading != buttonLastRead) {
    lastChangeMs = millis();
    buttonLastRead = reading;
  }

  if ((millis() - lastChangeMs) > DEBOUNCE_MS && reading != buttonStable) {
    buttonStable = reading;

    Serial.print("E,");
    Serial.print(millis());
    Serial.print(",BTN,");
    Serial.println(buttonStable == LOW ? 1 : 0);

    // Реагируем на нажатие: LOW = кнопка нажата (вход с подтяжкой).
    if (buttonStable == LOW) {
      ledOn = !ledOn;
      digitalWrite(PIN_LED_GREEN, ledOn ? HIGH : LOW);
      tone(PIN_BUZZER, 1500, 40);
    }
  }
}

// ---------------------------------------------------------------------------

void setup() {
  Serial.begin(9600);
  unsigned long t0 = millis();
  while (!Serial && (millis() - t0) < 3000) { }

  pinMode(PIN_BUTTON, INPUT_PULLUP);   // подтяжка внутри платы: не нужен резистор
  pinMode(PIN_LED_GREEN, OUTPUT);
  pinMode(PIN_BUZZER, OUTPUT);
  digitalWrite(PIN_LED_GREEN, LOW);

  Serial.print("# BOOT ");
  Serial.println(BOARD_NAME);
  Serial.println("# ready");
}

void loop() {
  pollButton();
  readSerial();
}
