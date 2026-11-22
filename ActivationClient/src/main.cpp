#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include "speaker_alert.h"
#include "secrets.h"

#define PIN_SPEAKER 25

/*--- WIFI CREDENTIALS ---*/
const char* ssid = SSID;
const char* pass = PASS;

/*--- DJANGO API ---*/
const char* apiUrlGET = API_GET;
const char* apiUrlPOST = API_POST;
const char* token = DJANGO_TOKEN;

/*--- GLOBAL VARIABLES ---*/
const unsigned long interval = 10000;
unsigned long previousMillis = 0;

float heartRate = 0;
float temperature = 0;

bool state = false;
bool previousState = false;

/*--- DECLARATIONS ---*/
WiFiClient client;

/*--- FUNCTIONS ---*/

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
  Serial.begin(115200);
  while(!Serial) {}

  WiFi.begin(ssid, pass);

  int timeout = 0;

  while(WiFi.status() != WL_CONNECTED)
  {
    delay(500);
    Serial.print(".");

    timeout++;

    if(timeout > 20)
    {
      Serial.println("\n[ERROR] WiFi timeout!");
      ESP.restart();
    }
  }

  Serial.println("\n[WIFI] Connected!");
  Serial.println(WiFi.localIP());
}

void loop()
{
  long unsigned timer = millis();

  if(timer - previousMillis >= interval)
  {
    previousMillis = timer;

    if (WiFi.status() == WL_CONNECTED)
    {
      GetFromDjango();
      JsonDocument docPOST;

      docPOST["actionneur"] = 1;
      docPOST["utilisateur"]   = 2;

      if(heartRate > 100 && temperature > 38.0 || heartRate < 60 && temperature > 38.0)
      {
        playMelody(criticalAlarm, criticalDurations, 4);
        
        state = true;
      }
      else if(temperature > 38.0)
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