#include "include_all.h"

/*--- DEFINITIONS ---*/
#define PIN_SPEAKER 25
#define SCREEN_WIDTH 128
#define SCREEN_HEIGHT 64
#define SERIAL_BAUD 115200

/*--- DJANGO API ---*/
const char* apiUrlGETPatient = API_GET_PATIENT;
const char* apiUrlPOST       = API_POST;
const char* token            = DJANGO_TOKEN;

/*--- DECLARATIONS ---*/
Adafruit_SSD1306 screen(SCREEN_WIDTH, SCREEN_HEIGHT, &Wire, -1);
Oled oled(screen);
SpeakerController speaker(PIN_SPEAKER);
InitHardware esp32(PIN_SPEAKER, oled, SERIAL_BAUD);
WiFiConnect wifi(SSID, oled);
DjangoCommunication django(apiUrlGETPatient, apiUrlPOST, token, oled, speaker, SPEAKER_ID);

/*--- GLOBAL VARIABLES ---*/
bool applicationStarted      = false;
const unsigned long interval = 5000;
unsigned long previousMillis = 0;

/*--- FUNCTIONS ---*/

//application initializer
void startApplication()
{
  Serial.println("[SYSTEM] Starting application...");

  applicationStarted = true;

  Serial.println("[SYSTEM] Application started!");
}

void setup()
{
  esp32.begin();
  speaker.begin();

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

    if(wifi.isConnected())
    {
      oled.clearScreen();
      oled.screenSettings(1, 0, 10);
      Serial.println("[SYSTEM] WiFi configured!");
      oled.print("[SYSTEM] WiFi configured!");

      startApplication();
    }
  }

  if(applicationStarted)
  {
    unsigned long timer = millis();

    if(timer - previousMillis >= interval)
    {
      previousMillis = timer;

      if(WiFi.status() == WL_CONNECTED)
      {
        django.GetFromDjango();
      }
      else
      {
        django.invalidateMonitoringData();
        Serial.println("[WIFI] Connection lost!");
      }

      django.DisplayMonitoringData();
    }

    django.ManageAlarm();
    speaker.update();
    django.SynchronizeAlarmState();
  }
}