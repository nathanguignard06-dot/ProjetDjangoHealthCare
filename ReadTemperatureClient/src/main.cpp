#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <OneWire.h>
#include <DallasTemperature.h>
#include "secrets.h"

#define ONE_WIRE_BUS 25

/*--- WIFI CREDENTIALS ---*/
const char* ssid = SSID;
const char* pass = PASS;

/*--- DJANGO API ---*/
const char* apiUrl = API_ENDPOINT;
const char* token = DJANGO_TOKEN;

/*--- GLOBAL VARIABLES ---*/
float temp;

//django transmission interval
const unsigned long interval = 10000;
unsigned long previousMillis = 0;

/*--- DECLARATIONS ---*/
WiFiClient client;
OneWire oneWire(ONE_WIRE_BUS);
DallasTemperature ds18b20(&oneWire);

void sendToDjango(String jsonPayload)
{
    HTTPClient http;

    Serial.println("[HTTP] Connecting to Django...");

    if (http.begin(client, apiUrl))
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

void setup()
{
    Serial.begin(115200);

    WiFi.begin(ssid, pass);

    int timeout = 0;

    while(WiFi.status() != WL_CONNECTED)
    {
        delay(500);
        Serial.print(".");

        timeout++;

        if (timeout > 20)
        {
            Serial.println("\n[ERROR] WiFi timeout!");
            ESP.restart();
        }
    }
    Serial.println("\n[WIFI] Connected!");
    Serial.println(WiFi.localIP());

    ds18b20.begin();
}

void loop()
{
    long unsigned int timer = millis();
    if(timer - previousMillis >= interval)
    {
        previousMillis = timer;
        
        if (WiFi.status() == WL_CONNECTED)
        {
            Serial.print("Requesting temperatures...");
            ds18b20.requestTemperatures(); // Send the command to get temperatures
            Serial.println("DONE");

            temp = ds18b20.getTempCByIndex(0);
            temp = round(temp * 100.0) / 100.0;

            Serial.print(" External body temperature : ");
            Serial.println(temp);
            Serial.println();

            for(int i = 0; i <= 30; i++)
            {
                Serial.print("-");
                if(i > 29)
                {
                    Serial.println("-");
                    Serial.println();
                }
            }
            // JSON creation
            JsonDocument docTemp;
            docTemp["capteur"]  = 9;
            docTemp["valeur"]   = temp;
            String jsonPayloadTemp;
            serializeJson(docTemp, jsonPayloadTemp);
            sendToDjango(jsonPayloadTemp);
        }
        else
        {
            Serial.println("[WIFI] Disconnected!");
            WiFi.reconnect();
        }
    }
}