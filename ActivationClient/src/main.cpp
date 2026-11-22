#include <Arduino.h>
#include <WiFi.h>         //not used for speaker test
#include <HTTPClient.h>   //not used for speaker test
#include <ArduinoJson.h>  //not used for speaker test
#include "speaker_alert.h"
#include "secrets.h"      //not used for speaker test

void setup()
{
  for (int thisNote = 0; thisNote < 98; thisNote++  ) 
  {
    int noteDuration = 800/noteDurations[thisNote];
    
    tone(8, melody[thisNote],noteDuration);
    
    int pauseBetweenNotes = noteDuration * 1.30;
    delay(pauseBetweenNotes);
    
    // stop the tone playing:
    noTone(8);
  }
}

void loop()
{
  //not needed for this test (no repeating)
}