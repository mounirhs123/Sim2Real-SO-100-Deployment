#include <SCServo.h>

SMS_STS st;

// Pins for ESP32-C6
#define RX_PIN 7  
#define TX_PIN 6  

void setup() {
  Serial.begin(115200);
  delay(2000);
  Serial.println("--- Feetech Servo Scanner ---");
  
  // Try 1M Baud
  Serial.println("Testing at 1,000,000 Baud...");
  Serial1.begin(1000000, SERIAL_8N1, RX_PIN, TX_PIN);
  st.pSerial = &Serial1;
  scan();
  
  // Try 115,200 Baud
  Serial.println("\nTesting at 115,200 Baud...");
  Serial1.begin(115200, SERIAL_8N1, RX_PIN, TX_PIN);
  st.pSerial = &Serial1;
  scan();

  Serial.println("\nScan complete. If no motors found, try swapping RX/TX pins (6 and 7).");
}

void scan() {
  for (int id = 1; id <= 254; id++) {
    int pos = st.ReadPos(id);
    if (pos != -1) {
      Serial.print("Found Servo ID: ");
      Serial.print(id);
      Serial.print(" | Position: ");
      Serial.println(pos);
    }
  }
}

void loop() {}
