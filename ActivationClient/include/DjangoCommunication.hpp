#ifndef DJANGOCOMMUNICATION
#define DJANGOCOMMUNICATION

#include <Arduino.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <WiFiClient.h>
#include <WiFi.h>
#include "Oled.hpp"
#include "SpeakerController.hpp"

class DjangoCommunication
{
    public:

        DjangoCommunication(const char* apiGet, const char* apiPost, const char* token, Oled& screen, SpeakerController& buzzer, int actuatorId);

        bool sendToDjango(String jsonPayload);
        void GetFromDjango();
        void DeserializeMonitoringData(const String& payload);

        void DisplayMonitoringData();
        void ManageAlarm();
        void SynchronizeAlarmState();

        void invalidateMonitoringData();

    private:

        HTTPClient http;
        JsonDocument doc;
        DeserializationError error;
        WiFiClient client;
        Oled& oled;
        SpeakerController& speaker;

        int speakerId;

        bool state = false;
        bool previousState = false;
        bool stateSynchronized = false;
        const unsigned long SYNC_INTERVAL = 5000;
        unsigned long previousSyncMillis = 0;

        const unsigned long ALARM_INTERVAL = 5000;
        unsigned long previousAlarmMillis = 0;
        String previousAlarmState = "";

        float heartRate = 0.0;
        float temperature = 0.0;

        int patientId = -1;
        String patientName = "";
        int patientAge = 0;

        bool criticalAlert       = false;
        bool monitoringDataValid = false;
        bool patientAvailable    = false;
        bool heartRateRecent     = false;
        bool temperatureRecent   = false;
        String monitoringState   = "DATA_UNAVAILABLE";

        const char* API_GET;
        const char* POST_API;
        const char* TOKEN;
};

#endif