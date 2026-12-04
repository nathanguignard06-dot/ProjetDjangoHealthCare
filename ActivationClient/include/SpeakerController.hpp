#ifndef SPEAKER_CONTROLLER_HPP
#define SPEAKER_CONTROLLER_HPP

#include <Arduino.h>

class SpeakerController
{
    public:

        SpeakerController(int pin);
        
        void begin();
        void play(const int melody[], const int durations[], int length);
        void update();
        void stop();
        
        bool isPlaying() const;
        
    private:

        int speakerPin;
        
        const int* melody;
        const int* durations;
        
        int melodyLength;
        int currentNote;
        
        bool playing;
        
        unsigned long previousNoteMillis;
        unsigned long noteInterval;
};

#endif