#include <SCServo.h>
#include <WiFi.h>
#include <WebSocketsServer.h>
#include <ArduinoJson.h>

// --- Configuration Wi-Fi ---
const char* ssid = "SO-100-Arm";
const char* password = "password123"; // Changez si nécessaire

// --- Hardware Setup ---
SMS_STS st;
#define RX_PIN 7  
#define TX_PIN 6  

// Mapping: Joint 1->ID 1, Joint 2->ID 2, Joint 3->ID 5, Joint 4->ID 3, Joint 5->ID 4, Joint 6->ID 6
const uint8_t MOTOR_IDS[6] = {1, 2, 5, 3, 4, 6};

// Hardware Safety Limits (Widened to prevent clamping jumps)
const uint16_t MOTOR_MIN_STEPS[6] = {0, 0, 0, 0, 0, 0};
const uint16_t MOTOR_MAX_STEPS[6] = {4095, 4095, 4095, 4095, 4095, 4095};

// --- Objets Serveurs ---
WebSocketsServer webSocket = WebSocketsServer(81);
unsigned long last_read_time = 0;
float current_targets[6] = {0, 0, 0, 0, 0, 0};

// --- Utilitaires de conversion (Conservés) ---
uint16_t radToSteps(float rad) {
  float degrees = rad * (180.0 / PI);
  if (degrees < -180.0) degrees = -180.0;
  if (degrees > 180.0) degrees = 180.0;
  return 2048 + (degrees * 4096.0 / 360.0);
}

float stepsToRad(int16_t steps) {
  if(steps < 0) return 0.0; 
  float degrees = ((steps - 2048.0) * 360.0) / 4096.0;
  return degrees * (PI / 180.0);
}

// --- Gestionnaire WebSocket ---
void webSocketEvent(uint8_t num, WStype_t type, uint8_t * payload, size_t length) {
  switch(type) {
    case WStype_DISCONNECTED:
      Serial.printf("[%u] Déconnecté!\n", num);
      break;
    case WStype_CONNECTED:
      {
        IPAddress ip = webSocket.remoteIP(num);
        Serial.printf("[%u] Connecté depuis %d.%d.%d.%d\n", num, ip[0], ip[1], ip[2], ip[3]);
      }
      break;
    case WStype_TEXT:
      {
        StaticJsonDocument<512> doc;
        DeserializationError error = deserializeJson(doc, payload);
        if (error) return;

        const char* type = doc["type"];
        if (strcmp(type, "move") == 0) {
          JsonArray targets = doc["targets"];
          for (int i = 0; i < 6; i++) {
            float rad = targets[i];
            uint16_t steps = radToSteps(rad);
            
            // Sécurité matérielle
            if (steps < MOTOR_MIN_STEPS[i]) steps = MOTOR_MIN_STEPS[i];
            if (steps > MOTOR_MAX_STEPS[i]) steps = MOTOR_MAX_STEPS[i];
            
            st.WritePosEx(MOTOR_IDS[i], steps, 600, 100);
          }
        } else if (strcmp(type, "stop") == 0) {
          for (int i = 0; i < 6; i++) {
            st.EnableTorque(MOTOR_IDS[i], 0); // Release torque for emergency
          }
          Serial.println("EMERGENCY STOP: Torque Disabled");
        }
      }
      break;
  }
}

void setup() {
  Serial.begin(115200);
  
  // Initialisation des servos
  Serial1.begin(1000000, SERIAL_8N1, RX_PIN, TX_PIN);
  st.pSerial = &Serial1;
  
  delay(500);
  Serial.println("\n--- Scan des moteurs ---");
  for (int i = 0; i < 6; i++) {
    int16_t pos = st.ReadPos(MOTOR_IDS[i]);
    if (pos != -1) {
      Serial.printf("Joint %d (ID %d): OK (Pos: %d)\n", i+1, MOTOR_IDS[i], pos);
    } else {
      Serial.printf("Joint %d (ID %d): FAILED\n", i+1, MOTOR_IDS[i]);
    }
  }
  Serial.println("------------------------\n");

  // Torque est OFF par défaut
  for (int i = 0; i < 6; i++) {
    st.EnableTorque(MOTOR_IDS[i], 0);
  }

  // Configuration Wi-Fi Point d'Accès
  Serial.print("Configuration du Point d'Accès...");
  WiFi.softAP(ssid, password);
  IPAddress myIP = WiFi.softAPIP();
  Serial.print("Adresse IP : ");
  Serial.println(myIP);

  // Serveur WebSocket
  webSocket.begin();
  webSocket.onEvent(webSocketEvent);

  Serial.println("Serveur prêt. Port WebSocket : 81");
}

void loop() {
  webSocket.loop();

  // 1. Support commande via Serial (Python)
  if (Serial.available() > 0) {
    String inputString = Serial.readStringUntil('\n');
    inputString.trim();
    if (inputString.length() > 0) {
      // (Logique de parsing identique à votre code original pour compatibilité)
      // ... (implémenté ci-dessous pour être complet)
      parseSerialCommand(inputString);
    }
  }

  // 2. Feedback des états vers Mobile & Python (~50Hz)
  if (millis() - last_read_time >= 20) {
    last_read_time = millis();
    
    StaticJsonDocument<256> doc;
    JsonArray joints = doc.createNestedArray("joints");
    String stateStr = "";

    for (int i = 0; i < 6; i++) {
      int16_t pos = st.ReadPos(MOTOR_IDS[i]);
      float rads = (pos != -1) ? stepsToRad(pos) : -9.99;
      joints.add(rads);
      
      stateStr += String(rads, 4);
      if (i < 5) stateStr += ",";
    }
    
    // Broadcast aux clients WebSocket (Mobile)
    String output;
    serializeJson(doc, output);
    webSocket.broadcastTXT(output);

    // Envoi vers Serial (Python)
    Serial.println(stateStr);
  }
}

void parseSerialCommand(String inputString) {
  float targets[6];
  int count = 0;
  int startIndex = 0;
  int commaIndex = inputString.indexOf(',');
  while (commaIndex != -1 && count < 5) {
    targets[count] = inputString.substring(startIndex, commaIndex).toFloat();
    startIndex = commaIndex + 1;
    commaIndex = inputString.indexOf(',', startIndex);
    count++;
  }
  if (count == 5) {
    targets[5] = inputString.substring(startIndex).toFloat();
    for (int i = 0; i < 6; i++) {
      uint16_t steps = radToSteps(targets[i]);
      if (steps < MOTOR_MIN_STEPS[i]) steps = MOTOR_MIN_STEPS[i];
      if (steps > MOTOR_MAX_STEPS[i]) steps = MOTOR_MAX_STEPS[i];
      st.EnableTorque(MOTOR_IDS[i], 1);
      st.WritePosEx(MOTOR_IDS[i], steps, 600, 100);
    }
  }
}
