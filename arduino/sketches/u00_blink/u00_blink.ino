/*
  Урок 0. Первый скетч: знакомство с платой.

  Что делает:
    - ждёт открытия монитора порта (на Uno R4 WiFi порт — это USB);
    - печатает сведения о плате: имя, частоту ядра, размер int;
    - трижды мигает встроенным светодиодом;
    - раз в секунду печатает строку "# alive <мс>".

  Проводка: не нужна, светодиод уже распаян на плате (пин 13).

  Платы: Arduino Uno R4 WiFi, Arduino Mega 2560.
  Скорость порта: 9600.
*/

// ---------------------------------------------------------------------------
// Определяем, на какой плате мы работаем.
// ARDUINO_UNOR4_WIFI — макрос ядра renesas для Uno R4 WiFi.
// ARDUINO_ARCH_AVR   — любая плата на AVR, у нас это Mega 2560.
// ---------------------------------------------------------------------------
#if defined(ARDUINO_UNOR4_WIFI)
  const char BOARD_NAME[] = "uno-r4-wifi";
#elif defined(ARDUINO_ARCH_AVR)
  const char BOARD_NAME[] = "mega";
#else
  const char BOARD_NAME[] = "unknown";
#endif

void setup() {
  Serial.begin(9600);

  // На Uno R4 WiFi Serial — это USB. Пока монитор порта не открыт,
  // плата может «не видеть» получателя. Ждём не дольше 3 секунд:
  // если порт так и не открыли, скетч продолжает работу.
  unsigned long t0 = millis();
  while (!Serial && (millis() - t0) < 3000) {
    // пусто: просто ждём
  }

  pinMode(LED_BUILTIN, OUTPUT);

  Serial.println("# BOOT");
  Serial.print("# board: ");
  Serial.println(BOARD_NAME);
  Serial.print("# F_CPU: ");
  Serial.println((unsigned long)F_CPU);
  Serial.print("# sizeof(int): ");
  Serial.println((int)sizeof(int));
  Serial.println("# ready");
}

void loop() {
  // Три коротких вспышки — «я живой».
  for (int i = 0; i < 3; i++) {
    digitalWrite(LED_BUILTIN, HIGH);
    delay(120);
    digitalWrite(LED_BUILTIN, LOW);
    delay(120);
  }

  Serial.print("# alive ");
  Serial.println(millis());

  delay(1000);
}
