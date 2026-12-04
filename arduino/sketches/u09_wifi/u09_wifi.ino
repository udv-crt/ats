/*
  Урок 9. Пульт в браузере: WiFi на Uno R4 WiFi.

  Итог модуля: робот подключён к WiFi и отдаёт страницу с кнопками.
  Нажимаете кнопку в браузере телефона — робот едет. Обновляете страницу —
  видите свежие числа с датчиков.

  На Arduino Mega 2560 WiFi нет. Этот скетч для Mega собирается и работает
  в «проводном» режиме: он просто повторяет протокол урока 8 по Serial,
  а в начале печатает подсказку. Так один и тот же файл можно заливать
  в обе платы — удобно, когда в классе платы разные.

  Как подключиться (Uno R4 WiFi):
    1. Впишите ниже имя и пароль своей сети (только 2,4 ГГц!).
    2. Залейте скетч, откройте монитор порта на 9600.
    3. Плата напечатает адрес вида 192.168.1.57 — откройте его в браузере.

  Если сети нет: раскомментируйте USE_ACCESS_POINT — плата поднимет
  собственную сеть ROBOT-<номер>, пароль robot1234, адрес http://192.168.4.1.

  Проводка — как в уроке 8.
*/

#if defined(ARDUINO_UNOR4_WIFI)
  #include <WiFiS3.h>
  #define HAS_WIFI 1
#else
  #define HAS_WIFI 0
#endif

#if defined(ARDUINO_UNOR4_WIFI)
  const char BOARD_NAME[] = "uno-r4-wifi";
#elif defined(ARDUINO_ARCH_AVR)
  const char BOARD_NAME[] = "mega";
#else
  const char BOARD_NAME[] = "unknown";
#endif

// --- настройки сети -------------------------------------------------------
const char WIFI_SSID[] = "CLASSROOM";
const char WIFI_PASS[] = "12345678";
// #define USE_ACCESS_POINT   // включите, если хотите свою точку доступа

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
const int PIN_LIGHT = A0;

const int MOTOR_MIN_PWM = 40;
const int MAX_DISTANCE_CM = 400;
const int DRIVE_SPEED = 150;

int speedLeft = 0;
int speedRight = 0;
bool autoMode = false;
int threshold = 25;
bool ledOn = false;

#if HAS_WIFI
WiFiServer server(80);
#endif

// ---------------------------------------------------------------------------
// Железо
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
  return (int)constrain((long)us / 58, 0, (long)MAX_DISTANCE_CM);
}

int lightPercent() {
  long raw = analogRead(PIN_LIGHT);
  return (int)constrain(raw * 100 / 1023, 0L, 100L);
}

// ---------------------------------------------------------------------------
// Страница
// ---------------------------------------------------------------------------

const char PAGE_HEAD[] PROGMEM =
  "<!doctype html><meta charset=utf-8>"
  "<meta name=viewport content='width=device-width,initial-scale=1'>"
  "<title>Robot</title><style>"
  "body{font-family:sans-serif;margin:0;padding:16px;background:#101418;color:#eee}"
  "h1{font-size:20px;margin:0 0 12px}"
  "a.btn{display:inline-block;padding:18px 22px;margin:4px;border-radius:12px;"
  "background:#1F4E79;color:#fff;text-decoration:none;font-size:18px}"
  "a.stop{background:#C0392B}"
  ".row{margin:8px 0}.val{font-size:28px;font-weight:bold}"
  "</style><h1>Робот ";

void sendPage() {
  Serial.println("# страница отправлена");
}

#if HAS_WIFI

void handleHttp(WiFiClient &client) {
  String request = "";
  unsigned long started = millis();
  while (client.connected() && millis() - started < 2000) {
    if (client.available()) {
      char c = (char)client.read();
      request += c;
      if (request.endsWith("\r\n\r\n")) {
        break;
      }
    }
  }

  // Разбираем /cmd?go=forward
  if (request.indexOf("GET /cmd?") >= 0) {
    if (request.indexOf("go=forward") > 0) {
      setMotors(DRIVE_SPEED, DRIVE_SPEED);
    } else if (request.indexOf("go=back") > 0) {
      setMotors(-DRIVE_SPEED, -DRIVE_SPEED);
    } else if (request.indexOf("go=left") > 0) {
      setMotors(-120, 120);
    } else if (request.indexOf("go=right") > 0) {
      setMotors(120, -120);
    } else if (request.indexOf("go=stop") > 0) {
      setMotors(0, 0);
    } else if (request.indexOf("go=beep") > 0) {
      tone(PIN_BUZZER, 1000, 120);
    }
    client.println("HTTP/1.1 303 See Other");
    client.println("Location: /");
    client.println("Connection: close");
    client.println();
    client.stop();
    return;
  }

  int dist = measureCm();
  int light = lightPercent();

  client.println("HTTP/1.1 200 OK");
  client.println("Content-Type: text/html; charset=utf-8");
  client.println("Connection: close");
  client.println();
  client.print(PAGE_HEAD);
  client.print(BOARD_NAME);
  client.println("</h1>");
  client.print("<div class=row>Дистанция: <span class=val>");
  client.print(dist);
  client.println("</span> см</div>");
  client.print("<div class=row>Свет: <span class=val>");
  client.print(light);
  client.println("</span> %</div>");
  client.print("<div class=row>Моторы: ");
  client.print(speedLeft);
  client.print(" / ");
  client.print(speedRight);
  client.println("</div>");
  client.println("<div class=row>"
                 "<a class=btn href='/cmd?go=forward'>вперёд</a>"
                 "<a class=btn href='/cmd?go=back'>назад</a></div>");
  client.println("<div class=row>"
                 "<a class=btn href='/cmd?go=left'>влево</a>"
                 "<a class=btn href='/cmd?go=right'>вправо</a></div>");
  client.println("<div class=row>"
                 "<a class='btn stop' href='/cmd?go=stop'>стоп</a>"
                 "<a class=btn href='/cmd?go=beep'>бип</a></div>");
  client.println("</html>");
  client.stop();
  sendPage();
}

#endif  // HAS_WIFI

// ---------------------------------------------------------------------------
// Команды по Serial — те же, что в уроке 8 (чтобы работал пульт с ноутбука)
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
    Serial.println(" u09 1.0");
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
    setMotors(0, 0);
    Serial.println("OK STOP");
  } else if (word == "STATUS") {
    Serial.print("T,");
    Serial.print(millis());
    Serial.print(',');
    Serial.print(measureCm());
    Serial.print(',');
    Serial.print(lightPercent());
    Serial.print(',');
    Serial.print(speedLeft);
    Serial.print(',');
    Serial.print(speedRight);
    Serial.print(',');
    Serial.print(autoMode ? "AUTO" : "MAN");
    Serial.println(",IDLE");
  } else if (word == "LED") {
    ledOn = (arg.toInt() != 0);
    digitalWrite(PIN_LED_GREEN, ledOn ? HIGH : LOW);
    Serial.print("OK LED ");
    Serial.println(ledOn ? 1 : 0);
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
  setMotors(0, 0);

  Serial.print("# BOOT ");
  Serial.println(BOARD_NAME);

#if HAS_WIFI
  Serial.println("# подключаюсь к WiFi...");
  #ifdef USE_ACCESS_POINT
    WiFi.beginAP("ROBOT-01", "robot1234");
  #else
    WiFi.begin(WIFI_SSID, WIFI_PASS);
  #endif

  unsigned long waitStart = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - waitStart < 20000) {
    delay(500);
    Serial.print('.');
  }
  Serial.println();

  if (WiFi.status() == WL_CONNECTED) {
    server.begin();
    IPAddress ip = WiFi.localIP();
    Serial.print("# WiFi OK, откройте http://");
    Serial.print(ip[0]); Serial.print('.');
    Serial.print(ip[1]); Serial.print('.');
    Serial.print(ip[2]); Serial.print('.');
    Serial.println(ip[3]);
  } else {
    Serial.println("# WiFi не подключился — работает только Serial");
  }
#else
  Serial.println("# у этой платы нет WiFi: управление по Serial");
  Serial.println("# подсказка: к Mega можно добавить модуль ESP-01 и слать ему AT-команды");
#endif

  Serial.println("# ready");
}

void loop() {
  readSerial();

#if HAS_WIFI
  WiFiClient client = server.available();
  if (client) {
    handleHttp(client);
  }
#endif
}
