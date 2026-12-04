#ifndef SPEAKER_ALERT
#define SPEAKER_ALERT

// Note definitions
#define NOTE_B0  31
#define NOTE_C1  33
#define NOTE_CS1 35
#define NOTE_D1  37
#define NOTE_DS1 39
#define NOTE_E1  41
#define NOTE_F1  44
#define NOTE_FS1 46
#define NOTE_G1  49
#define NOTE_GS1 52
#define NOTE_A1  55
#define NOTE_AS1 58
#define NOTE_B1  62
#define NOTE_C2  65
#define NOTE_CS2 69
#define NOTE_D2  73
#define NOTE_DS2 78
#define NOTE_E2  82
#define NOTE_F2  87
#define NOTE_FS2 93
#define NOTE_G2  98
#define NOTE_GS2 104
#define NOTE_A2  110
#define NOTE_AS2 117
#define NOTE_B2  123
#define NOTE_C3  131
#define NOTE_G3  196
#define NOTE_C4  262
#define NOTE_E4  330
#define NOTE_G4  392
#define NOTE_C5  523
#define NOTE_E5  659
#define NOTE_G5  784
#define NOTE_C6  1047
#define NOTE_E6  1319
#define NOTE_G6  1568

// Heart rate alarm
int heartAlarm[] = {
    NOTE_C5, NOTE_G5
};

int heartDurations[] = {
    4, 4
};

// Temperature alarm
int temperatureAlarm[] = {
    NOTE_G5, NOTE_G5, NOTE_G5
};

int temperatureDurations[] = {
    8, 8, 8
};

// Critical alarm
int criticalAlarm[] = {
    NOTE_C6, NOTE_G5, NOTE_C6, NOTE_G5
};

int criticalDurations[] = {
    8, 8, 8, 8
};

// Expired critical measurement alarm
int staleCriticalAlarm[] = {
    NOTE_C6, NOTE_C5, NOTE_C6
};

int staleCriticalDurations[] = {
    4, 4, 4
};

// Connection or measurement fault alarm
int faultAlarm[] = {
    NOTE_C4, NOTE_C4
};

int faultDurations[] = {
    4, 4
};

#endif