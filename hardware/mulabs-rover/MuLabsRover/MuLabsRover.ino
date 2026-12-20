// MuLabs Rover, firmware v0.1
// A small camera robot you drive from a phone or laptop browser on your home WiFi.
// Board: Seeed Studio XIAO ESP32S3 Sense (ESP32-S3, 8 MB PSRAM, OV2640/OV3660 camera).
// Motors: two N20 gear motors on a DRV8833 dual H-bridge.
//
// Wiring (XIAO pin -> DRV8833):
//   D0 (GPIO1) -> AIN1   D1 (GPIO2) -> AIN2   (left motor on AOUT1/AOUT2)
//   D2 (GPIO3) -> BIN1   D3 (GPIO4) -> BIN2   (right motor on BOUT1/BOUT2)
//   BAT+ / 5V  -> VM,   GND -> GND,   3V3 -> nSLEEP (keeps the driver awake)
//
// Pages:
//   http://rover.local/            drive page (camera + joystick + WASD keys)
//   http://rover.local:81/stream   camera (MJPEG)
//   /drive?l=-100..100&r=-100..100&k=KEY   motor command; motors stop if no command for 600 ms
//
// Privacy: everything stays on your home network. Nothing is sent to MuLabs or any cloud.
// A 6-digit drive key is made on first boot and printed on the USB serial monitor and in the setup portal,
// so guests on your WiFi can't drive or watch without it.

#include <WiFi.h>
#include <WiFiManager.h>      // tzapu/WiFiManager
#include <ESPmDNS.h>
#include <Preferences.h>
#include "esp_camera.h"
#include "esp_http_server.h"

// ---------- camera pins: XIAO ESP32S3 Sense ----------
#define PWDN_GPIO_NUM  -1
#define RESET_GPIO_NUM -1
#define XCLK_GPIO_NUM  10
#define SIOD_GPIO_NUM  40
#define SIOC_GPIO_NUM  39
#define Y9_GPIO_NUM    48
#define Y8_GPIO_NUM    11
#define Y7_GPIO_NUM    12
#define Y6_GPIO_NUM    14
#define Y5_GPIO_NUM    16
#define Y4_GPIO_NUM    18
#define Y3_GPIO_NUM    17
#define Y2_GPIO_NUM    15
#define VSYNC_GPIO_NUM 38
#define HREF_GPIO_NUM  47
#define PCLK_GPIO_NUM  13

// ---------- motors ----------
const int L_IN1 = 1, L_IN2 = 2, R_IN1 = 3, R_IN2 = 4;
const int PWM_FREQ = 20000, PWM_BITS = 8;
const uint32_t DEADMAN_MS = 600;
volatile uint32_t lastCmd = 0;
volatile bool moving = false;

Preferences prefs;
String driveKey;
httpd_handle_t webHttpd = NULL, streamHttpd = NULL;

void motor(int in1, int in2, int speed) {          // speed -100..100
  speed = constrain(speed, -100, 100);
  int duty = map(abs(speed), 0, 100, 0, 255);
  if (abs(speed) < 8) { ledcWrite(in1, 0); ledcWrite(in2, 0); return; }  // coast
  if (speed > 0) { ledcWrite(in1, duty); ledcWrite(in2, 0); }
  else           { ledcWrite(in1, 0);    ledcWrite(in2, duty); }
}
void drive(int l, int r) { motor(L_IN1, L_IN2, l); motor(R_IN1, R_IN2, r); moving = (l || r); }

bool keyOk(httpd_req_t *req) {
  char q[96], k[16];
  if (httpd_req_get_url_query_str(req, q, sizeof(q)) != ESP_OK) return false;
  if (httpd_query_key_value(q, "k", k, sizeof(k)) != ESP_OK) return false;
  return driveKey.equals(k);
}
int qInt(const char *q, const char *name) {
  char v[8];
  if (httpd_query_key_value(q, name, v, sizeof(v)) != ESP_OK) return 0;
  return atoi(v);
}

// ---------- drive page ----------
static const char PAGE[] PROGMEM = R"HTML(<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no"><title>MuLabs Rover</title>
<style>
body{margin:0;font-family:system-ui,sans-serif;background:#fff;color:#141414;display:flex;flex-direction:column;align-items:center;gap:14px;padding:14px}
h1{font-size:20px;margin:0}h1 b{color:#1F4FA3}
#cam{width:100%;max-width:640px;aspect-ratio:4/3;background:#141414;border:3px solid #141414;border-radius:16px;object-fit:cover}
#pad{width:220px;height:220px;border:3px solid #141414;border-radius:50%;position:relative;touch-action:none;background:#f4f6fb}
#knob{width:80px;height:80px;border-radius:50%;background:#1F4FA3;position:absolute;left:70px;top:70px}
p{margin:0;font-size:14px;color:#555;text-align:center}
#key{display:none;gap:8px}#key input{font-size:18px;padding:8px;width:110px;border:2px solid #141414;border-radius:8px}
#key button{font-size:16px;padding:8px 14px;border:0;border-radius:8px;background:#141414;color:#fff}
</style></head><body>
<h1>MuLabs <b>Rover</b></h1>
<div id="key"><input id="k" inputmode="numeric" maxlength="6" placeholder="drive key"><button id="go">Start</button></div>
<img id="cam" alt="Rover camera">
<div id="pad"><div id="knob"></div></div>
<p>Drag the circle, or use W A S D / arrow keys. Let go to stop.</p>
<script>
let key=localStorage.getItem('roverKey')||'';const box=document.getElementById('key');
function start(){document.getElementById('cam').src=location.protocol+'//'+location.hostname+':81/stream?k='+key;}
if(!key){box.style.display='flex'}else start();
document.getElementById('go').onclick=()=>{key=document.getElementById('k').value.trim();localStorage.setItem('roverKey',key);box.style.display='none';start();};
let L=0,R=0,last='';
function send(){const s=L+','+R;if(s==='0,0'&&last==='0,0')return;last=s;
 fetch('/drive?l='+L+'&r='+R+'&k='+key).then(r=>{if(r.status===401){localStorage.removeItem('roverKey');box.style.display='flex';}}).catch(()=>{});}
setInterval(send,150);
function mix(x,y){L=Math.round(Math.max(-100,Math.min(100,y+x)));R=Math.round(Math.max(-100,Math.min(100,y-x)));}
const pad=document.getElementById('pad'),knob=document.getElementById('knob');
function move(e){const b=pad.getBoundingClientRect();let x=e.clientX-b.left-110,y=e.clientY-b.top-110;const d=Math.hypot(x,y);
 if(d>80){x*=80/d;y*=80/d}knob.style.left=(70+x)+'px';knob.style.top=(70+y)+'px';mix(x/80*70,-y/80*100);}
function stop(){knob.style.left='70px';knob.style.top='70px';L=R=0;send();}
pad.addEventListener('pointerdown',e=>{pad.setPointerCapture(e.pointerId);move(e)});
pad.addEventListener('pointermove',e=>{if(e.buttons)move(e)});
pad.addEventListener('pointerup',stop);pad.addEventListener('pointercancel',stop);
const keys={};function fromKeys(){const y=(keys.w||keys.arrowup?100:0)-(keys.s||keys.arrowdown?100:0);
 const x=(keys.d||keys.arrowright?60:0)-(keys.a||keys.arrowleft?60:0);mix(x,y);}
addEventListener('keydown',e=>{const k=e.key.toLowerCase();if(['w','a','s','d','arrowup','arrowdown','arrowleft','arrowright'].includes(k)){keys[k]=1;fromKeys();e.preventDefault();}});
addEventListener('keyup',e=>{keys[e.key.toLowerCase()]=0;fromKeys();});
addEventListener('blur',()=>{for(const k in keys)keys[k]=0;stop();});
</script></body></html>)HTML";

static esp_err_t pageHandler(httpd_req_t *req) {
  httpd_resp_set_type(req, "text/html");
  return httpd_resp_send(req, PAGE, HTTPD_RESP_USE_STRLEN);
}

static esp_err_t driveHandler(httpd_req_t *req) {
  if (!keyOk(req)) { httpd_resp_set_status(req, "401 Unauthorized"); return httpd_resp_send(req, "key", 3); }
  char q[96];
  httpd_req_get_url_query_str(req, q, sizeof(q));
  drive(qInt(q, "l"), qInt(q, "r"));
  lastCmd = millis();
  httpd_resp_set_hdr(req, "Cache-Control", "no-store");
  return httpd_resp_send(req, "ok", 2);
}

#define BOUNDARY "mulabsroverframe"
static esp_err_t streamHandler(httpd_req_t *req) {
  if (!keyOk(req)) { httpd_resp_set_status(req, "401 Unauthorized"); return httpd_resp_send(req, "key", 3); }
  httpd_resp_set_type(req, "multipart/x-mixed-replace;boundary=" BOUNDARY);
  char part[96];
  while (true) {
    camera_fb_t *fb = esp_camera_fb_get();
    if (!fb) { delay(10); continue; }
    int n = snprintf(part, sizeof(part), "\r\n--" BOUNDARY "\r\nContent-Type: image/jpeg\r\nContent-Length: %u\r\n\r\n", fb->len);
    esp_err_t res = httpd_resp_send_chunk(req, part, n);
    if (res == ESP_OK) res = httpd_resp_send_chunk(req, (const char *)fb->buf, fb->len);
    esp_camera_fb_return(fb);
    if (res != ESP_OK) break;   // viewer left
  }
  return ESP_OK;
}

void startServers() {
  httpd_config_t cfg = HTTPD_DEFAULT_CONFIG();
  cfg.server_port = 80; cfg.ctrl_port = 32768;
  httpd_uri_t page  = { .uri = "/",      .method = HTTP_GET, .handler = pageHandler,  .user_ctx = NULL };
  httpd_uri_t drv   = { .uri = "/drive", .method = HTTP_GET, .handler = driveHandler, .user_ctx = NULL };
  if (httpd_start(&webHttpd, &cfg) == ESP_OK) { httpd_register_uri_handler(webHttpd, &page); httpd_register_uri_handler(webHttpd, &drv); }
  cfg.server_port = 81; cfg.ctrl_port = 32769;
  httpd_uri_t strm  = { .uri = "/stream", .method = HTTP_GET, .handler = streamHandler, .user_ctx = NULL };
  if (httpd_start(&streamHttpd, &cfg) == ESP_OK) httpd_register_uri_handler(streamHttpd, &strm);
}

bool startCamera() {
  camera_config_t c = {};
  c.ledc_channel = LEDC_CHANNEL_0; c.ledc_timer = LEDC_TIMER_0;
  c.pin_d0 = Y2_GPIO_NUM; c.pin_d1 = Y3_GPIO_NUM; c.pin_d2 = Y4_GPIO_NUM; c.pin_d3 = Y5_GPIO_NUM;
  c.pin_d4 = Y6_GPIO_NUM; c.pin_d5 = Y7_GPIO_NUM; c.pin_d6 = Y8_GPIO_NUM; c.pin_d7 = Y9_GPIO_NUM;
  c.pin_xclk = XCLK_GPIO_NUM; c.pin_pclk = PCLK_GPIO_NUM; c.pin_vsync = VSYNC_GPIO_NUM; c.pin_href = HREF_GPIO_NUM;
  c.pin_sccb_sda = SIOD_GPIO_NUM; c.pin_sccb_scl = SIOC_GPIO_NUM; c.pin_pwdn = PWDN_GPIO_NUM; c.pin_reset = RESET_GPIO_NUM;
  c.xclk_freq_hz = 20000000; c.pixel_format = PIXFORMAT_JPEG;
  c.frame_size = FRAMESIZE_VGA; c.jpeg_quality = 12; c.fb_count = 2;
  c.fb_location = CAMERA_FB_IN_PSRAM; c.grab_mode = CAMERA_GRAB_LATEST;
  return esp_camera_init(&c) == ESP_OK;
}

void setup() {
  Serial.begin(115200);
  pinMode(0, INPUT_PULLUP);   // BOOT button
  // motors first, so the rover never twitches at power-up
  ledcAttach(L_IN1, PWM_FREQ, PWM_BITS); ledcAttach(L_IN2, PWM_FREQ, PWM_BITS);
  ledcAttach(R_IN1, PWM_FREQ, PWM_BITS); ledcAttach(R_IN2, PWM_FREQ, PWM_BITS);
  drive(0, 0);

  prefs.begin("rover", false);
  driveKey = prefs.getString("key", "");
  if (driveKey.length() != 6) {
    char k[7]; snprintf(k, sizeof(k), "%06lu", (unsigned long)(esp_random() % 1000000UL));
    driveKey = k; prefs.putString("key", driveKey);
  }
  Serial.printf("\nMuLabs Rover v0.1  drive key: %s\n", driveKey.c_str());

  if (!startCamera()) Serial.println("Camera failed to start: check the Sense camera board is seated.");

  WiFiManager wm;
  String note = "<p>Your Rover drive key is <b>" + driveKey + "</b>. Write it down: you'll type it once on the drive page.</p>";
  WiFiManagerParameter keyNote(note.c_str());
  wm.addParameter(&keyNote);
  wm.setConfigPortalTimeout(300);
  if (!wm.autoConnect("MuLabs-Rover")) { Serial.println("No WiFi; restarting."); delay(2000); ESP.restart(); }
  WiFi.setSleep(false);

  if (MDNS.begin("rover")) MDNS.addService("http", "tcp", 80);
  startServers();
  Serial.printf("Drive at http://rover.local or http://%s\n", WiFi.localIP().toString().c_str());
}

void loop() {
  if (moving && millis() - lastCmd > DEADMAN_MS) drive(0, 0);   // lost connection: stop
  // Hold the BOOT button 5 s to forget WiFi and make a new drive key.
  static uint32_t held = 0;
  if (digitalRead(0) == LOW) {
    if (!held) held = millis();
    if (millis() - held > 5000) { WiFiManager wm; wm.resetSettings(); prefs.remove("key"); delay(300); ESP.restart(); }
  } else held = 0;
  delay(20);
}
