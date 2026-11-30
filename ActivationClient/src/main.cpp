#include "include_all.h"

/*--- DEFINITIONS ---*/
#define PIN_SPEAKER 25
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define SERIAL_BAUD 115200

/*--- DJANGO API ---*/
const char* apiUrlGETValues  = API_GET_VALUES;
const char* apiUrlGETPatient = API_GET_PATIENT;
const char* apiUrlPOST       = API_POST;
const char* token            = DJANGO_TOKEN;

/*--- DECLARATIONS ---*/
WiFiClient client;
Adafruit_SSD1306 screen(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);
Oled oled(screen);
InitHardware esp32(PIN_SPEAKER, screen, SERIAL_BAUD);
WiFiConnect wifi(SSID, oled);

/*--- GLOBAL VARIABLES ---*/
bool applicationStarted      = false;
const unsigned long interval = 10000;
unsigned long previousMillis = 0;

float heartRate   = 0;
float temperature = 0;

bool state         = false;
bool previousState = false;

/*--- FUNCTIONS ---*/

//application initializer
void startApplication()
{
  Serial.println("[SYSTEM] Starting application...");

  esp32.begin();

  applicationStarted = true;

  Serial.println("[SYSTEM] Application started!");
}

//alarm playing function
void playMelody(int melody[], int durations[], int length)
{
  for (int i = 0; i < length; i++)
  {
    int noteDuration = 800 / durations[i];

    tone(PIN_SPEAKER, melody[i], noteDuration);

    delay(noteDuration * 1.3);

    noTone(PIN_SPEAKER);
  }
}

//sending to django server
void sendToDjango(String jsonPayload)
{
  HTTPClient http;

  Serial.println("[HTTP] Connecting to Django...");

  if(http.begin(client, apiUrlPOST))
  {
    http.addHeader("Content-Type", "application/json");
    http.addHeader("Authorization", String("Token ") + token);

    Serial.println("[JSON] Sending:");
    Serial.println(jsonPayload);

    int httpCode = http.POST(jsonPayload);

    Serial.printf("[HTTP] Response code: %d\n", httpCode);

    if (httpCode > 0)
    {
      Serial.println("[SERVER] Response:");
      Serial.println(http.getString());
    }
    else
    {
      Serial.printf(
        "[HTTP] Connection failed: %s\n",
        http.errorToString(httpCode).c_str()
      );
    }

    http.end();
  }
  else
  {
    Serial.println("[HTTP] Unable to initialize connection!");
  }
}

//get info from django server
void GetFromDjango()
{
  HTTPClient http;

  if(http.begin(client, apiUrlGET))
  {
    http.addHeader("Authorization", String("Token ") + token);

    int httpCode = http.GET();

    if(httpCode == HTTP_CODE_OK)
    {
      String payload = http.getString();

      Serial.println("[DJANGO] Received:");
      Serial.println(payload);

      JsonDocument doc;

      DeserializationError error = deserializeJson(doc, payload);

      if(!error)
      {
        JsonArray results = doc["results"].as<JsonArray>();

        bool heartFound = false;
        bool temperatureFound = false;

        for(JsonObject mesure : results)
        {
          int capteur = mesure["capteur"];
          float valeur = mesure["valeur"].as<float>();

          if(capteur == 1 && !heartFound)
          {
            heartRate = valeur;
            heartFound = true;
          }

          if(capteur == 2 && !temperatureFound)
          {
            temperature = valeur;
            temperatureFound = true;
          }

          if(heartFound && temperatureFound)
          {
            break;
          }
        }

        Serial.printf("[DATA] Heart Rate: %.2f BPM\n", heartRate);
        Serial.printf("[DATA] Temperature: %.2f °C\n", temperature);
      }
      else
      {
        Serial.println("[JSON] Parsing failed!");
      }
    }
    else
    {
      Serial.printf("[HTTP] Error: %d\n", httpCode);
    }

    http.end();
  }
}

void setup()
{
  if(wifi.begin())
  {
    Serial.println("[SYSTEM] WiFi ready!");

    //starting application
    startApplication();
  }
}

void loop()
{
  if(!applicationStarted)
  {
    wifi.handleClient();

    //check if the user successfully configured WiFi
    if (wifi.isConnected())
    {
      oled.clearScreen();
      oled.screenSettings(1, 0, 10);
      Serial.println("[SYSTEM] WiFi configured!");
      oled.print("[SYSTEM] WiFi configured!");

      //starting application
      startApplication();
    }
  }
  if(applicationStarted)
  {
    oled.clearScreen();
    long unsigned timer = millis();
  
    if(timer - previousMillis >= interval)
    {
      previousMillis = timer;
  
      if (WiFi.status() == WL_CONNECTED)
      {
        GetFromDjango();
        JsonDocument docPOST;
  
        docPOST["actionneur"] = 1;
  
        if(heartRate > 100 && temperature > 26.0 || heartRate < 60 && temperature > 38.0)
        {
          playMelody(criticalAlarm, criticalDurations, 4);
  
          state = true;
        }
        else if(temperature > 26.0)
        {
          playMelody(temperatureAlarm, temperatureDurations, 3);
  
          state = true;
        }
        else if(heartRate > 110 || heartRate < 60)
        {
          playMelody(heartAlarm, heartDurations, 2);
  
          state = true;
        }
        else
        {
          state = false;
        }
  
        docPOST["etat_demande"] = state;
        String jsonPayload;
  
        if(state != previousState)
        {
          serializeJson(docPOST, jsonPayload);
          sendToDjango(jsonPayload);
  
          previousState = state;
        }
      }
    }
  }
}