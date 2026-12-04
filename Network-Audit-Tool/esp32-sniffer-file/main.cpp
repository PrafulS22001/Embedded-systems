#include <Arduino.h>
#include <WiFi.h>
#include "esp_wifi.h"

//
// CLEAN DATA TYPES
//

struct __attribute__((packed)) WifiHeader {
  uint8_t version : 2;
  uint8_t type : 2;
  uint8_t subtype : 4;
  uint8_t flags;
  uint16_t duration;
  uint8_t destination[6];
  uint8_t source[6];
  uint8_t bssid[6];
  uint16_t seq;
};

struct Packet {
  char type[12];
  uint8_t source[6], destination[6], bssid[6];
  char ssid[33];
  int8_t rssi;
  uint8_t channel;
};

QueueHandle_t pktQueue;

//
// HELPERS
//

void macStr(const uint8_t* m, char* out) {
  snprintf(out, 18, "%02x:%02x:%02x:%02x:%02x:%02x",
  m[0], m[1], m[2], m[3], m[4], m[5]);
}

void IRAM_ATTR getSsid(const uint8_t* payload, int len, int offset, char*out) {
  out[0] = '\0';

  for (int i = offset; i +2 <= len; i += 2 + payload[i + 1]) {
    if (payload[i] == 0 && i + 2 + payload[i + 1] <= len) {
      int n = (payload[i + 1] < 32) ? payload[i + 1] : 32;
      memcpy(out, &payload[i + 2], n);
      out[n] = '\0';

      for (int j = 0; j < n; j++) {
        if (out[j] < 32 || out[j] > 126 || out[j] == '"' || out[j] == '\\') out[j] = '_';
      }
      return;
    }
  }
}

//
// PROMISCUOUS CALLBACK
//

void IRAM_ATTR onPacket(void* buf, wifi_promiscuous_pkt_type_t type) {

  auto* raw = (wifi_promiscuous_pkt_t*)buf;

  int len = raw->rx_ctrl.sig_len - 4;
  if (len < (int)sizeof(WifiHeader)) return;

  auto*hdr = (WifiHeader*)raw->payload;
  Packet pkt = {};
  int ssidOffset = -1;

  if (hdr->type == 0) {
    switch (hdr->subtype) {
      case 0x04: strcpy(pkt.type, "PROBE_REQ"); ssidOffset = 24; break;

      case 0x05: strcpy(pkt.type, "PROBE_RESP"); ssidOffset = 36; break;
      case 0x06: strcpy(pkt.type, "BEACON"); ssidOffset = 36; break;

      case 0x0C:
      case 0x0a : strcpy(pkt.type, "DEAUTH"); break;
      default: return;
    }
  } else if (hdr->type == 2) {
    strcpy(pkt.type, "DATA");
  } else {
      return;
  }


  memcpy(pkt.source,  hdr->source,  6);
  memcpy(pkt.destination,  hdr->destination,  6);
  memcpy(pkt.bssid,  hdr->bssid,  6);
  pkt.rssi = raw->rx_ctrl.rssi;
  pkt.channel = raw->rx_ctrl.channel;

  if (ssidOffset > 0 && len > ssidOffset) {
    getSsid(raw->payload, len, ssidOffset, pkt.ssid);
  }

  xQueueSendFromISR(pktQueue, &pkt, nullptr);
}

//
// SETUP & MAINLOOP
//

void setup() {
  Serial.begin(115200);
  Serial1.begin(115200, SERIAL_8N1, 16, 17);

  pktQueue = xQueueCreate(32, sizeof(Packet));

  WiFi.mode(WIFI_STA);
  WiFi.disconnect();

  esp_wifi_set_promiscuous(true);
  esp_wifi_set_promiscuous_rx_cb(onPacket);
}

void loop() {
  static uint8_t ch = 1;
  static uint32_t lastHop = 0;
  Packet p;

  if (xQueueReceive(pktQueue, &p, 0) == pdTRUE) {
    char source[18], destination[18], bssid[18], json[240];
    macStr(p.source, source);
    macStr(p.destination, destination);
    macStr(p.bssid, bssid);

    snprintf(json, sizeof(json),
      "{\"frame_type\":\"%s\",\"src_mac\":\"%s\",\"dst_mac\":\"%s\","
      "\"bssid\":\"%s\",\"ssid\":\"%s\",\"channel\":%d,\"rssi\":%d}",
      p.type, source, destination, bssid, p.ssid, p.channel, p.rssi);

    Serial1.println(json);
    Serial.println(json);
    delay(10);
  }

  if (millis() - lastHop >= 250) {
    ch = (ch % 13) + 1;
    esp_wifi_set_channel(ch, WIFI_SECOND_CHAN_NONE);
    lastHop = millis();
  }
}