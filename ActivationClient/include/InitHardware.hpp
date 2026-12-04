#ifndef INITHARDWARE
#define INITHARDWARE

#include <Arduino.h>
#include "Oled.hpp"

class InitHardware
{
    public:

        InitHardware(int pinSpeaker, Oled& screen, int baud);

        void begin();
        
        private:
        
        const int SPEAKER_PIN;
        const int SERIAL_BAUD;
        Oled& oled;

        void SerialBegin(int baud);
    };

#endif