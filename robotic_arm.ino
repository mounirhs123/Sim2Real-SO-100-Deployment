#include <SCServo.h>

SMS_STS st;

// Pins mte3 el ESP32-C6
#define RX_PIN 7  
#define TX_PIN 6  

// Fonction moveDegree b-angles négatifs w positifs
void moveDegree(uint8_t id, float angle, uint16_t speed, uint8_t accel) {
  // N-thabtou el range bin -180 w +180
  if (angle < -180.0) angle = -180.0;
  if (angle > 180.0) angle = 180.0;

  // 2048 hiya el zero position jdid (Offset fil wast)
  uint16_t steps = 2048 + (angle * 4096.0 / 360.0);
  
  st.WritePosEx(id, steps, speed, accel);
}

void setup() {
  // Console debug lel PC
  Serial.begin(115200); 
  
  // Serial1 configuration lel ESP32-C6 (Baudrate 1M lel servo)
  Serial1.begin(1000000, SERIAL_8N1, RX_PIN, TX_PIN);
  st.pSerial = &Serial1;
  
  delay(1000);
  Serial.println("--- System Ready (Mapping -180 to +180) ---");
  Serial.println("Dakhel ay angle t7eb (-180 lel +180) w enzel Enter:");
}

void loop() {
  // Thabbet ken famma ktaba jaya mel Serial Monitor
  if (Serial.available() > 0) {
    
    // Na9raw el klem el kol 7atta lel Entrée
    String inputString = Serial.readStringUntil('\n');
    inputString.trim(); 

    if (inputString.length() > 0) {
      float angleInput = inputString.toFloat();
      
      // Thabbet elli el ra9em bin -180 w +180
      if (angleInput >= -180.0 && angleInput <= 180.0) {
        Serial.print("Envoi de l'angle: ");
        Serial.print(angleInput);
        Serial.println(" degres lel Moteur ID 2");
        
        // N-ba3thou el angle lel Moteur ID 2
        moveDegree(3, angleInput, 500, 50);
      } else {
        Serial.println("Erreur: Dakhel angle bin -180 w +180 darja!");
      }
    }
  }
}