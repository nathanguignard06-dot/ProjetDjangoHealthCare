#include "SpeakerController.hpp"

SpeakerController::SpeakerController(int pin) : speakerPin(pin), melody(nullptr), durations(nullptr), melodyLength(0), currentNote(0), playing(false), previousNoteMillis(0), noteInterval(0) {}

void SpeakerController::begin()
{
    pinMode(speakerPin, OUTPUT);
    noTone(speakerPin);
}

void SpeakerController::play(const int melody[], const int durations[], int length)
{
    if(playing || melody == nullptr || durations == nullptr || length <= 0)
    {
        return;
    }

    for(int i = 0; i < length; i++)
    {
        if(durations[i] <= 0)
            return;
    }

    this->melody = melody;
    this->durations = durations;
    this->melodyLength = length;

    currentNote = 0;
    playing = true;

    int noteDuration = 800 / durations[currentNote];

    noteInterval = noteDuration * 1.3;
    previousNoteMillis = millis();

    tone(speakerPin, melody[currentNote], noteDuration);
}

void SpeakerController::update()
{
    if(!playing)
    {
        return;
    }

    unsigned long timer = millis();

    if(timer - previousNoteMillis >= noteInterval)
    {
        noTone(speakerPin);

        currentNote++;

        if(currentNote >= melodyLength)
        {
            stop();
            return;
        }

        int noteDuration = 800 / durations[currentNote];

        noteInterval = noteDuration * 1.3;
        previousNoteMillis = timer;

        tone(speakerPin, melody[currentNote], noteDuration);
    }
}

void SpeakerController::stop()
{
    noTone(speakerPin);

    playing = false;
    currentNote = 0;
}

bool SpeakerController::isPlaying() const
{
    return playing;
}