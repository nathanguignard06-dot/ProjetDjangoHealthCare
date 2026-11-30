#include "InitHardware.hpp"

InitHardware::InitHardware(int pinSpeaker, Oled screen, int baud) : SPEAKER_PIN(pinSpeaker), oled(screen), SERIAL_BAUD(baud) {}

void InitHardware::begin()
{
    SerialBegin(SERIAL_BAUD);
    if(!oled.begin())
    {
        Serial.println("[OLED] Restarting allocation");
        oled.begin();
    }
    
    oled.startScreen();
    pinMode(SPEAKER_PIN, OUTPUT);
}

void InitHardware::SerialBegin(int baud)
{
    Serial.begin(baud);
    while(!Serial) {}

    Serial.println("[SERIAL] Serial monitor for debug ready\n");
}