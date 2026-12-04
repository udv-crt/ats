/*
  Урок 2. Аналоговый вход: фоторезистор на A0.

  Проводка (делитель напряжения):
    +5V --- фоторезистор ---+--- A0
                            |
                         10 кОм
                            |
                           GND
    Чем светлее — тем меньше сопротивление фоторезистора, тем БОЛЬШЕ
    напряжение на A0 и тем больше число в analogRead().

  Что делает:
    - 10 раз в секунду читает A0 (усредняет 8 замеров — меньше шума);
    - переводит отсчёты в проценты «освещённости» по калибровке;
    - сравнивает с порогом и печатает телеметрию;
    - при переходе через порог печатает событие LIGHT.

  Команды:
    PING              -> PONG <плата> u02 1.0
    CAL               -> OK CAL <min> <max>   (запомнить текущий свет как границы)
    TH <0..100>       -> OK TH <порог>        (порог в процентах)
    STATUS            -> одна строка телеметрии
    T ON|OFF [мс]     -> поток телеметрии

  Телеметрия:
    T,<мс>,<дист>,<свет>,<лев>,<прав>,<режим>,<состояние>
    Здесь дистанция всегда 0 (датчика ещё нет), моторы стоят.
    «Свет» — это проценты 0..100, а не сырые отсчёты.

  Важно про разрядность АЦП:
    Mega 2560 — 10 бит, значения 0..1023;
    Uno R4 WiFi — по умолчанию тоже 10 бит (analogReadResolution(10)),
    но умеет 8, 10, 12, 14, 16 бит.
*/

#if defined(ARDUINO_UNOR4_WIFI)
  const char BOARD_NAME[] = "uno-r4-wifi";
#elif defined(ARDUINO_ARCH_AVR)
  const char BOARD_NAME[] = "mega";
#else
  const char BOARD_NAME[] = "unknown";
#endif

const int PIN_LIGHT = A0;

int  lightMin = 0;          // отсчёты при «темно»
int  lightMax = 1023;       // отсчёты при «светло»
int  threshold = 50;        // порог в процентах
bool aboveThreshold = false;
bool telemetryOn = false;
unsigned long telemetryPeriod = 200;
unsigned long lastTelemetry = 0;

// ---------------------------------------------------------------------------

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
  if (pct < 0) {
    pct = 0;
  }
  if (pct > 100) {
    pct = 100;
  }
  return (int)pct;
}

void printTelemetry() {
  Serial.print("T,");
  Serial.print(millis());
  Serial.print(",0,");                 // дистанции пока нет
  Serial.print(lightPercent(readLightRaw()));
  Serial.print(",0,0,MAN,");
  Serial.println(aboveThreshold ? "LIGHT" : "DARK");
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
    Serial.println(" u02 1.0");
  } else if (word == "CAL") {
    int raw = readLightRaw();
    lightMin = raw;
    lightMax = raw;
    Serial.print("OK CAL ");
    Serial.print(lightMin);
    Serial.print(' ');
    Serial.println(lightMax);
  } else if (word == "TH") {
    threshold = arg.toInt();
    if (threshold < 0) threshold = 0;
    if (threshold > 100) threshold = 100;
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

  Serial.print("# BOOT ");
  Serial.println(BOARD_NAME);

  // На Uno R4 WiFi разрядность АЦП настраивается, на Mega — нет (всегда 10 бит).
  // Для совместимости с Mega держим 10 бит: 0..1023 на обеих платах.
#if defined(ARDUINO_UNOR4_WIFI)
  analogReadResolution(10);
  Serial.print("# analogReadResolution: ");
  Serial.println(analogReadResolution());
#else
  Serial.println("# analogReadResolution: 10 (фиксировано)");
#endif

  Serial.println("# ready");
}

void loop() {
  readSerial();

  if (millis() - lastTelemetry >= telemetryPeriod) {
    lastTelemetry = millis();

    int pct = lightPercent(readLightRaw());
    bool nowAbove = pct >= threshold;

    if (nowAbove != aboveThreshold) {
      aboveThreshold = nowAbove;
      Serial.print("E,");
      Serial.print(millis());
      Serial.print(",LIGHT,");
      Serial.println(pct);
    }

    if (telemetryOn) {
      printTelemetry();
    }
  }
}
