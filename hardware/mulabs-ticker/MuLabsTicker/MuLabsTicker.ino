// MuLabs Ticker v0.1 - firmware for the LilyGO T-Display-S3 (ESP32-S3, 1.9" 170x320 screen).
// Shows what MarketPlayground users are betting on right now: each trending theme, which way
// people lean (bullish/bearish), the idea behind it and the stocks it moves.
// Setup from a phone: on first boot it opens a WiFi network "MuLabs-Ticker"; join it and pick your WiFi.
// Buttons: bottom (GPIO0) = next theme, top (GPIO14) = previous; hold top 5 s = forget WiFi.
// Libraries: TFT_eSPI (select User_Setups/Setup206_LilyGo_T_Display_S3.h), ArduinoJson 7, WiFiManager (tzapu).
// MarketPlayground is practice money only; nothing shown is investment advice.

#include <WiFi.h>
#include <WiFiClientSecure.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>
#include <WiFiManager.h>
#include <TFT_eSPI.h>

static const char* FEED_URL = "https://marketplayground-backend-18mm.onrender.com/v4/trending?days=14&limit=8";
static const uint32_t REFRESH_MS = 15UL * 60UL * 1000UL;  // new data every 15 minutes
static const uint32_t ROTATE_MS = 12UL * 1000UL;          // next theme every 12 seconds
static const int PIN_POWER = 15, PIN_BACKLIGHT = 38, BTN_NEXT = 0, BTN_PREV = 14;

// MuLabs colors (RGB565): ink, blue accent, white, soft gray, bull green, bear red
static const uint16_t C_BG = 0x0841, C_BLUE = 0x2A74, C_WHITE = 0xFFFF, C_GRAY = 0x9CF3,
                      C_BULL = 0x2E8A, C_BEAR = 0xE1C6;

TFT_eSPI tft;
TFT_eSprite frame(&tft);

struct Pick { String ticker; int picked; };
struct Theme { String name, direction, example; int beliefs, people; Pick picks[3]; int nPicks; };
Theme themes[8];
int themeCount = 0, current = 0;
uint32_t lastFetch = 0, lastRotate = 0;
String status = "";

void drawCow(int x, int y) {  // tiny MuLabs cow: white head, black ears, blue muzzle
  frame.fillEllipse(x - 11, y - 6, 6, 3, TFT_BLACK);
  frame.fillEllipse(x + 11, y - 6, 6, 3, TFT_BLACK);
  frame.fillRoundRect(x - 9, y - 12, 18, 20, 8, C_WHITE);
  frame.fillCircle(x - 4, y - 4, 2, TFT_BLACK);
  frame.fillCircle(x + 4, y - 4, 2, TFT_BLACK);
  frame.fillRoundRect(x - 10, y + 2, 20, 10, 5, C_BLUE);
}

// Word-wrap text into the box; returns the y after the last line.
int wrapText(const String& text, int x, int y, int w, int maxLines, int lineH) {
  String line = "", word = "";
  int lines = 0;
  for (int i = 0; i <= (int)text.length(); i++) {
    char c = i < (int)text.length() ? text[i] : ' ';
    if (c == ' ' || c == '\n') {
      String trial = line.length() ? line + " " + word : word;
      if (frame.textWidth(trial) > w && line.length()) {
        if (lines == maxLines - 1) { frame.drawString(line + "...", x, y); return y + lineH; }
        frame.drawString(line, x, y); y += lineH; lines++; line = word;
      } else line = trial;
      word = "";
    } else word += c;
  }
  if (line.length()) { frame.drawString(line, x, y); y += lineH; }
  return y;
}

void render() {
  frame.fillSprite(C_BG);
  frame.setTextDatum(TL_DATUM);
  // header
  frame.fillRect(0, 0, 320, 26, C_BLUE);
  frame.setTextColor(C_WHITE, C_BLUE);
  frame.drawString("MuLabs Ticker", 8, 5, 2);
  frame.setTextDatum(TR_DATUM);
  frame.drawString(themeCount ? String(current + 1) + "/" + String(themeCount) : "", 312, 5, 2);
  frame.setTextDatum(TL_DATUM);
  if (!themeCount) {
    drawCow(160, 80);
    frame.setTextColor(C_GRAY, C_BG);
    frame.setTextDatum(MC_DATUM);
    frame.drawString(status.length() ? status : "Chewing on the market...", 160, 125, 2);
    frame.pushSprite(0, 0);
    return;
  }
  const Theme& t = themes[current];
  bool bull = t.direction == "bullish", bear = t.direction == "bearish";
  uint16_t tone = bull ? C_BULL : bear ? C_BEAR : C_GRAY;
  // theme + lean
  frame.setTextColor(C_WHITE, C_BG);
  String name = t.name; name.toUpperCase();
  frame.drawString(name, 8, 34, 4);
  frame.fillRoundRect(8, 62, 112, 20, 10, tone);
  frame.setTextColor(TFT_BLACK, tone);
  frame.setTextDatum(MC_DATUM);
  frame.drawString(bull ? "people: UP" : bear ? "people: DOWN" : "mixed", 64, 72, 2);
  frame.setTextDatum(TL_DATUM);
  frame.setTextColor(C_GRAY, C_BG);
  frame.drawString(String(t.beliefs) + " ideas, " + String(t.people) + " people", 128, 66, 2);
  // the idea
  frame.setTextColor(C_WHITE, C_BG);
  frame.setTextFont(2);
  wrapText("\"" + t.example + "\"", 8, 88, 304, 3, 16);
  // tickers
  int x = 8;
  for (int i = 0; i < t.nPicks; i++) {
    int w = frame.textWidth(t.picks[i].ticker, 2) + 14;
    frame.drawRoundRect(x, 144, w, 20, 6, C_BLUE);
    frame.setTextColor(C_WHITE, C_BG);
    frame.drawString(t.picks[i].ticker, x + 7, 146, 2);
    x += w + 6;
  }
  drawCow(296, 152);
  frame.pushSprite(0, 0);
}

bool fetchFeed() {
  WiFiClientSecure client;
  client.setInsecure();  // public, read-only data; v0.2 should pin the server's root certificate
  HTTPClient http;
  http.setTimeout(20000);  // the free server can take a while to wake up
  if (!http.begin(client, FEED_URL)) return false;
  int code = http.GET();
  if (code != 200) { http.end(); status = "Feed busy (" + String(code) + "), retrying"; return false; }
  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, http.getStream());
  http.end();
  if (err) { status = "Couldn't read the feed"; return false; }
  int n = 0;
  for (JsonObject th : doc["themes"].as<JsonArray>()) {
    if (n >= 8) break;
    Theme& t = themes[n];
    t.name = th["theme"] | "";
    t.direction = th["direction"] | "neutral";
    t.example = th["example"] | "";
    t.beliefs = th["beliefs"] | 0;
    t.people = th["people"] | 0;
    t.nPicks = 0;
    for (JsonObject p : th["tickers"].as<JsonArray>()) {
      if (t.nPicks >= 3) break;
      t.picks[t.nPicks].ticker = p["ticker"] | "";
      t.picks[t.nPicks].picked = p["picked"] | 0;
      t.nPicks++;
    }
    if (t.name.length()) n++;
  }
  themeCount = n;
  if (current >= themeCount) current = 0;
  status = n ? "" : "No trending ideas yet";
  return n > 0;
}

void setup() {
  pinMode(PIN_POWER, OUTPUT); digitalWrite(PIN_POWER, HIGH);  // keeps the board on when running on battery
  pinMode(BTN_NEXT, INPUT_PULLUP); pinMode(BTN_PREV, INPUT_PULLUP);
  tft.init(); tft.setRotation(1);
  pinMode(PIN_BACKLIGHT, OUTPUT); digitalWrite(PIN_BACKLIGHT, HIGH);
  frame.createSprite(320, 170);
  status = "Join WiFi 'MuLabs-Ticker' to set up";
  render();
  WiFiManager wm;
  wm.setConfigPortalTimeout(300);
  wm.setTitle("MuLabs Ticker");
  if (!wm.autoConnect("MuLabs-Ticker")) { status = "No WiFi. Restarting..."; render(); delay(3000); ESP.restart(); }
  status = "Chewing on the market...";
  render();
  fetchFeed();
  lastFetch = lastRotate = millis();
  render();
}

void loop() {
  uint32_t now = millis();
  static uint32_t prevDown = 0;
  if (digitalRead(BTN_NEXT) == LOW && themeCount) { current = (current + 1) % themeCount; lastRotate = now; render(); delay(250); }
  if (digitalRead(BTN_PREV) == LOW) {
    if (!prevDown) prevDown = now;
    if (now - prevDown > 5000) {  // hold 5 s: forget WiFi and restart setup
      WiFiManager wm; wm.resetSettings(); status = "WiFi forgotten. Restarting..."; themeCount = 0; render(); delay(1500); ESP.restart();
    }
  } else if (prevDown) {
    if (now - prevDown < 5000 && themeCount) { current = (current + themeCount - 1) % themeCount; lastRotate = now; render(); }
    prevDown = 0;
  }
  if (themeCount && now - lastRotate > ROTATE_MS) { current = (current + 1) % themeCount; lastRotate = now; render(); }
  if (now - lastFetch > REFRESH_MS || (!themeCount && now - lastFetch > 60000)) {
    if (WiFi.status() != WL_CONNECTED) WiFi.reconnect();
    fetchFeed(); lastFetch = now; render();
  }
  delay(20);
}
