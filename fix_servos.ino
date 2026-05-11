#include <SCServo.h>

SMS_STS st;

// IDs des moteurs du SO-100
uint8_t MOTOR_IDS[6] = {1, 2, 5, 3, 4, 6};

void setup() {
  Serial.begin(115200);
  Serial1.begin(1000000, SERIAL_8N1, 7, 6); // RX=7, TX=6 (Correction des broches !)
  st.pSerial = &Serial1;
  
  delay(1000);
  Serial.println("\n--- DEBUT DE LA REPARATION DES MOTEURS ---");

  for (int i = 0; i < 6; i++) {
    uint8_t id = MOTOR_IDS[i];
    Serial.print("Reparation du moteur ID ");
    Serial.print(id);
    Serial.print("... ");
    
    // Déverrouiller l'EEPROM pour autoriser l'écriture
    st.unLockEprom(id);
    delay(10);
    
    // Adresse 33 = Mode de fonctionnement
    // 0 = Mode Servo (Position)
    // 1 = Mode Roue (Vitesse / Ventilateur)
    // 3 = Mode Multi-tours
    st.writeByte(id, 33, 0); // Forcer le mode 0 (Position)
    delay(10);
    
    // Verrouiller l'EEPROM
    st.LockEprom(id);
    delay(10);

    // Arrêter le moteur au cas où il tourne encore
    st.EnableTorque(id, 0);
    delay(10);
    
    Serial.println("OK ! (Mode Position applique)");
  }

  Serial.println("--- REPARATION TERMINEE ---");
  Serial.println("Vous pouvez maintenant remettre sim2real_firmware.ino !");
}

void loop() {
  // Rien à faire ici
}
