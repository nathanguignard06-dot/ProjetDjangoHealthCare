#include <Arduino.h>
#include <WiFi.h>         //not used for speaker test
#include <HTTPClient.h>   //not used for speaker test
#include <ArduinoJson.h>  //not used for speaker test
#include "speaker_alert.h"
#include "secrets.h"      //not used for speaker test

#define PIN_SPEAKER 25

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

void setup()
{
  
}

void loop()
{
  playMelody(heartAlarm, heartDurations, 2);

  delay(2000);

  playMelody(temperatureAlarm, temperatureDurations, 3);

  delay(2000);

  playMelody(criticalAlarm, criticalDurations, 4);

  delay(2000);
}