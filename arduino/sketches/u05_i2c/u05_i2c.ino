/*
  Урок 5. Шина I2C: сканер адресов и дисплей 1602.

  Проводка:
    дисплей 1602 с платой-переходником PCF8574:
      GND -> GND, VCC -> 5V,
      SDA -> A4 (Uno R4 WiFi) / 20 (Mega),
      SCL -> A5 (Uno R4 WiFi) / 21 (Mega).

  Что делает:
    - по команде I2C перебирает адреса 1..126 и печатает найденные;
    - если найден дисплей 0x27 или 0x3F, выводит на него строки;
    - по команде LCD <текст> пишет текст в первую строку дисплея;
    - по команде LCD2 <текст> — во вторую.

  Команды:
    PING          -> PONG <плата> u05 1.0
    I2C           -> I2C <адрес> ... I2C END
    LCD <текст>   -> OK LCD <текст>
    LCD2 <текст>  -> OK LCD2 <текст>
    STATUS        -> LCD 1 <текст первой строки>

  Почему дисплей без библиотеки:
    «Дисплей 1602 + переходник I2C» — это обычный HD44780, к которому
    припаяли расширитель PCF8574. Управление сводится к четырём битам
    данных и трём служебным. Разобравшись один раз, вы сможете
    подключить любой такой модуль без сторонних библиотек.
*/

#include <Wire.h>
#include <string.h>

#if defined(ARDUINO_UNOR4_WIFI)
  const char BOARD_NAME[] = "uno-r4-wifi";
#elif defined(ARDUINO_ARCH_AVR)
  const char BOARD_NAME[] = "mega";
#else
  const char BOARD_NAME[] = "unknown";
#endif

// Битовая карта переходника PCF8574 -> HD44780:
//   P0 = RS (0 — команда, 1 — данные)
//   P1 = RW (всегда 0, только запись)
//   P2 = E  (строб: 1 -> 0 записывает полбайта)
//   P3 = подсветка
//   P4..P7 = D4..D7
const uint8_t LCD_RS = 0x01;
const uint8_t LCD_EN = 0x04;
const uint8_t LCD_BL = 0x08;

uint8_t lcdAddr = 0;          // 0 — дисплей не найден
char line1[17] = "robot ready";
char line2[17] = "";

// ---------------------------------------------------------------------------
// Низкий уровень: пишем байт в PCF8574
// ---------------------------------------------------------------------------

void pcfWrite(uint8_t value) {
  if (lcdAddr == 0) {
    return;
  }
  Wire.beginTransmission(lcdAddr);
  Wire.write(value | LCD_BL);
  Wire.endTransmission();
}

void lcdPulse(uint8_t value) {
  pcfWrite(value | LCD_EN);
  delayMicroseconds(1);
  pcfWrite(value & ~LCD_EN);
  delayMicroseconds(50);
}

void lcdWrite4(uint8_t nibble, bool isData) {
  uint8_t value = (uint8_t)(nibble << 4);
  if (isData) {
    value |= LCD_RS;
  }
  lcdPulse(value);
}

void lcdCommand(uint8_t cmd) {
  lcdWrite4(cmd >> 4, false);
  lcdWrite4(cmd & 0x0F, false);
  delay(2);
}

void lcdData(uint8_t data) {
  lcdWrite4(data >> 4, true);
  lcdWrite4(data & 0x0F, true);
  delayMicroseconds(100);
}

void lcdInit() {
  delay(50);
  lcdWrite4(0x03, false);
  delay(5);
  lcdWrite4(0x03, false);
  delay(1);
  lcdWrite4(0x03, false);
  lcdWrite4(0x02, false);      // переходим в 4-битный режим
  lcdCommand(0x28);            // 2 строки, шрифт 5x8
  lcdCommand(0x0C);            // дисплей включён, курсора нет
  lcdCommand(0x06);            // курсор двигается вправо
  lcdCommand(0x01);            // очистить
  delay(2);
}

void lcdSetCursor(uint8_t col, uint8_t row) {
  uint8_t addr = (row == 0) ? 0x00 : 0x40;
  lcdCommand(0x80 | (addr + col));
}

void lcdPrint(const char *text) {
  while (*text) {
    lcdData((uint8_t)*text);
    text++;
  }
}

void lcdShow(uint8_t row, const char *text) {
  if (lcdAddr == 0) {
    return;
  }
  char *target = (row == 0) ? line1 : line2;
  strncpy(target, text, 16);
  target[16] = '\0';
  // Добиваем пробелами, чтобы стереть остатки старой строки.
  for (int i = (int)strlen(target); i < 16; i++) {
    target[i] = ' ';
  }
  target[16] = '\0';

  lcdSetCursor(0, row);
  for (int i = 0; i < 16; i++) {
    lcdData((uint8_t)target[i]);
  }
  // В буфере храним строку без хвостовых пробелов.
  int end = 16;
  while (end > 0 && target[end - 1] == ' ') {
    end--;
  }
  target[end] = '\0';
}

// ---------------------------------------------------------------------------

void i2cScan() {
  int found = 0;
  for (uint8_t addr = 1; addr < 127; addr++) {
    Wire.beginTransmission(addr);
    if (Wire.endTransmission() == 0) {
      Serial.print("I2C ");
      Serial.print("0x");
      Serial.println(addr, HEX);
      found++;
      if ((addr == 0x27 || addr == 0x3F) && lcdAddr == 0) {
        lcdAddr = addr;
        lcdInit();
        lcdShow(0, line1);
      }
    }
  }
  if (found == 0) {
    Serial.println("# I2C: устройств не найдено");
  }
  Serial.println("I2C END");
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
    Serial.println(" u05 1.0");
  } else if (word == "I2C") {
    i2cScan();
  } else if (word == "LCD") {
    lcdShow(0, arg.c_str());
    Serial.print("OK LCD ");
    Serial.println(arg);
  } else if (word == "LCD2") {
    lcdShow(1, arg.c_str());
    Serial.print("OK LCD2 ");
    Serial.println(arg);
  } else if (word == "STATUS") {
    Serial.print("LCD ");
    Serial.print(lcdAddr, HEX);
    Serial.print(' ');
    Serial.println(line1);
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

  Wire.begin();          // на обеих платах берёт стандартные SDA/SCL
  Wire.setClock(100000); // 100 кГц — «медленный, но надёжный» режим

  Serial.print("# BOOT ");
  Serial.println(BOARD_NAME);
  Serial.println("# ready");
}

void loop() {
  readSerial();
}
