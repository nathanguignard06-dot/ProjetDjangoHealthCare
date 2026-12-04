#include "DjangoCommunication.hpp"
#include "speaker_alert.h"

DjangoCommunication::DjangoCommunication(const char* apiGet, const char* apiPost, const char* token, Oled& screen, SpeakerController& buzzer, int actuatorId) : API_GET(apiGet), POST_API(apiPost), TOKEN(token), oled(screen), speaker(buzzer), speakerId(actuatorId) {}

bool DjangoCommunication::sendToDjango(String jsonPayload)
{
    bool success = false;

    Serial.println("[HTTP] Connecting to Django...");
    if(http.begin(client, POST_API))
    {
        http.setConnectTimeout(3000);
        http.setTimeout(5000);
        http.addHeader("Content-Type", "application/json");
        http.addHeader("Authorization", String("Token ") + TOKEN);

        Serial.println("[JSON] Sending:");
        Serial.println(jsonPayload);
        int httpCode = http.POST(jsonPayload);

        Serial.printf("[HTTP] Response code: %d\n", httpCode);
        if(httpCode >= 200 && httpCode < 300)
        {
            Serial.println("[SERVER] Response:");
            Serial.println(http.getString());
            success = true;
        }
        else
        {
            Serial.println("[HTTP] POST request failed!");
            if(httpCode > 0)
            {
                Serial.println(http.getString());
            }
            else
            {
                Serial.println(http.errorToString(httpCode));
            }
        }
        http.end();
    }
    else
    {
        Serial.println("[HTTP] Unable to initialize connection!");
    }
    return success;
}

void DjangoCommunication::GetFromDjango()
{
    monitoringDataValid = false;

    Serial.println("[HTTP] Retrieving monitoring data...");

    if(http.begin(client, API_GET))
    {
        http.setConnectTimeout(3000);
        http.setTimeout(5000);
        http.addHeader("Authorization", String("Token ") + TOKEN);

        int httpCode = http.GET();

        if(httpCode == HTTP_CODE_OK)
        {
        String payload = http.getString();

        DeserializeMonitoringData(payload);
        }
        else
        {
        Serial.printf("[HTTP] Error: %d\n", httpCode);
        }

        http.end();
    }
    else
    {
        Serial.println("[HTTP] Unable to initialize connection!");
    }
}

void DjangoCommunication::DeserializeMonitoringData(const String& payload)
{
    monitoringDataValid = false;
    patientAvailable = false;
    heartRateRecent = false;
    temperatureRecent = false;
    monitoringState = "DATA_UNAVAILABLE";
    error = deserializeJson(doc, payload);

    if(error)
    {
        Serial.print("[JSON] Deserialization failed: ");
        Serial.println(error.c_str());
        return;
    }

    if(!doc.containsKey("monitoring_patient") || !doc.containsKey("critical_alert"))
    {
        Serial.println("[JSON] Invalid monitoring response!");
        return;
    }

    monitoringState = doc["monitoring_state"] | "DATA_UNAVAILABLE";
    criticalAlert = (monitoringState == "CRITICAL");
    JsonObject patient = doc["monitoring_patient"].as<JsonObject>();

    if(patient.isNull())
    {
        Serial.println("[MONITORING] No patient selected!");
        monitoringDataValid = doc["monitoring_patient"].isNull();
        return;
    }

    if(!patient["mesures"].is<JsonArray>())
    {
        Serial.println("[JSON] Invalid measurement data!");
        return;
    }

    patientId = patient["id"] | -1;
    patientName = patient["nom"].as<String>();
    patientAge = patient["age"] | 0;
    JsonArray measurements = patient["mesures"].as<JsonArray>();

    for(JsonObject measurement : measurements)
    {
        String type = measurement["type"].as<String>();
        bool recent = measurement["recent"] | false;

        if(!recent || !measurement["valeur"].is<float>())
        {
        continue;
        }

        if(type == "heart")
        {
        heartRate = measurement["valeur"].as<float>();
        heartRateRecent = true;
        }
        else if(type == "body_temp")
        {
        temperature = measurement["valeur"].as<float>();
        temperatureRecent = true;
        }
    }

    patientAvailable = true;
    monitoringDataValid = true;

    //debug
    Serial.println("\n[MONITORING] Patient information");
    Serial.printf("Patient ID: %d\n", patientId);
    Serial.printf("Patient name: %s\n", patientName.c_str());
    Serial.printf("Patient age: %d\n", patientAge);

    if(heartRateRecent)
        Serial.printf("Heart rate: %.1f BPM\n", heartRate);
    else
        Serial.println("Heart rate: Unavailable or expired");

    if(temperatureRecent)
        Serial.printf("Temperature: %.1f C\n", temperature);
    else
        Serial.println("Temperature: Unavailable or expired");

    Serial.printf("Critical alert: %s\n", criticalAlert ? "YES" : "NO");
    Serial.println("--------------------------------");
    Serial.printf("Monitoring state: %s\n", monitoringState.c_str());
}

void DjangoCommunication::DisplayMonitoringData()
{
    oled.clearScreen();

    if(!monitoringDataValid)
    {
        oled.screenSettings(1, 0, 0);
        oled.print("!! DATA UNAVAILABLE !!");
        oled.screenSettings(1, 0, 20);
        oled.print("Check connection");
        oled.print("to Django server");
        oled.displayScreen();
        return;
    }

    if(!patientAvailable)
    {
        oled.screenSettings(1, 0, 0);
        oled.print("PATIENT MONITORING");
        oled.screenSettings(1, 0, 20);
        oled.print("No patient selected");
        oled.print("Select a patient");
        oled.print("on the dashboard");
        oled.displayScreen();
        return;
    }

    //monitoring header
    oled.screenSettings(1, 0, 0);
    if(monitoringState == "CRITICAL")
    {
        oled.print("!! CRITICAL ALERT !!");
    }
    else if(monitoringState == "STALE_CRITICAL")
    {
        oled.print("!! EXPIRED ALERT !!");
    }
    else if(monitoringState == "WARNING")
    {
        oled.print("!! WARNING !!");
    }
    else if(monitoringState == "DATA_UNAVAILABLE")
    {
        oled.print("!! INCOMPLETE DATA !!");
    }
    else
    {
        oled.print("PATIENT MONITORING");
    }

    //patient information
    oled.screenSettings(1, 0, 16);
    oled.print("Patient: " + patientName.substring(0, 12));
    //heart rate information
    oled.screenSettings(1, 0, 26);
    if(heartRateRecent)
    {
        oled.print("HR: " + String(heartRate, 1) + " BPM");
    }
    else
    {
        oled.print("HR: N/A");
    }

    //temperature information
    oled.screenSettings(1, 0, 38);
    if(temperatureRecent)
    {
        oled.print("TEMP: " + String(temperature, 1) + " C");
    }
    else
    {
        oled.print("TEMP: N/A");
    }

    //monitoring status
    oled.screenSettings(1, 0, 54);
    if(monitoringState == "CRITICAL")
    {
        oled.print("CHECK PATIENT");
    }
    else if(monitoringState == "STALE_CRITICAL")
    {
        oled.print("CHECK SENSOR");
    }
    else if(monitoringState == "WARNING")
    {
        oled.print("Threshold exceeded");
    }
    else if(monitoringState == "DATA_UNAVAILABLE")
    {
        oled.print("Incomplete data");
    }
    else if(monitoringState == "NORMAL")
    {
        oled.print("Status: Monitoring");
    }
    else
    {
        oled.print("Unknown status");
    }

    oled.displayScreen();
}

void DjangoCommunication::ManageAlarm()
{
    String alarmState;
    if(!monitoringDataValid)
    {
        alarmState = "CONNECTION_LOST";
    }
    else
    {
        alarmState = monitoringState;
    }

    unsigned long timer = millis();
    bool alarmStateChanged = (alarmState != previousAlarmState);
    
    if(alarmStateChanged)
    {
        speaker.stop();
        previousAlarmState = alarmState;
        Serial.printf("[ALARM] State: %s\n", alarmState.c_str());
    }

    state = (alarmState != "NORMAL" && alarmState != "WARNING" && alarmState != "NO_PATIENT");
    if(!state)
    {
        return;
    }

    if(speaker.isPlaying())
    {
        return;
    }

    if(alarmStateChanged || timer - previousAlarmMillis >= ALARM_INTERVAL)
    {
        previousAlarmMillis = timer;

        if(alarmState == "CRITICAL")
        {
            speaker.play(criticalAlarm, criticalDurations, sizeof(criticalAlarm) / sizeof(criticalAlarm[0]));
        }
        else if(alarmState == "STALE_CRITICAL")
        {
            speaker.play(staleCriticalAlarm, staleCriticalDurations, sizeof(staleCriticalAlarm) / sizeof(staleCriticalAlarm[0]));
        }
        else
        {
            speaker.play(faultAlarm, faultDurations, sizeof(faultAlarm) / sizeof(faultAlarm[0]));
        }
    }
}

void DjangoCommunication::invalidateMonitoringData()
{
    monitoringDataValid = false;
}

void DjangoCommunication::SynchronizeAlarmState()
{
    if(WiFi.status() != WL_CONNECTED || !monitoringDataValid)
    {
        stateSynchronized = false;
        return;
    }

    if(stateSynchronized && state == previousState)
    {
        return;
    }

    if(speaker.isPlaying())
    {
        return;
    }

    unsigned long timer = millis();
    if(timer - previousSyncMillis < SYNC_INTERVAL)
    {
        return;
    }

    previousSyncMillis = timer;

    //create JSON payload
    JsonDocument payload;
    payload["actionneur"] = speakerId;
    payload["etat_demande"] = state;
    String json;
    serializeJson(payload, json);

    //send current alarm state
    if(sendToDjango(json))
    {
        previousState = state;
        stateSynchronized = true;
        Serial.printf("[SYNC] Speaker state: %s\n", state ? "ACTIVE" : "INACTIVE");
    }
    else
    {
        stateSynchronized = false;
        Serial.println("[SYNC] Failed! Retrying later...");
    }
}