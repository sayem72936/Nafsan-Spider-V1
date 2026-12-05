/*
  ============================================================================
   NAFSAN SPIDER V1  -  4-legged walking robot, Bluetooth controlled
  ============================================================================
   Hardware : Arduino Nano on a Nano expansion (I/O shield) board
              8 x SG90 micro servos (per leg: HIP = swing forward/back,
                                             KNEE = lift the leg up/down)
              HC-05 / HC-06 Bluetooth on the hardware serial port (D0/D1)
              HC-SR04 ultrasonic "eyes", optional passive buzzer,
              optional battery voltage divider (10k / 10k) on A6
              2 x 18650 + 5 V 3 A buck converter powering the servo rail
   Phone app: NafsanSpider_Controller.aia (MIT App Inventor) - or any
              "Bluetooth RC car" / terminal app that sends the characters below.

   Commands (single characters, 9600 baud):
     F forward   B back   L turn left   R turn right   S stop
     G fwd-left  I fwd-right  H back-left  J back-right (curves)
     Y crab left T crab right
     0..9 speed (slow..fast)   q fastest
     U / u  body higher / lower        K trot gait (fast)  k creep gait (steady)
     P stand    O rest (sit down)      C calibrate: every servo to 90 deg
     W wave hello   E dance   Z push-ups
     A auto obstacle-avoid mode        M manual mode
     V / v horn on / off               D stop everything
     #  "smart app" hello: turns on the connection-lost failsafe and the
        distance / battery telemetry (the NAFSAN Spider app sends it)

   UPLOADING: the HC-05 is on D0/D1, the same pins as USB. Unplug the HC-05
   (or just its TXD wire) while uploading, then plug it back in.
  ============================================================================
*/
#include <Servo.h>

// ---------------- pins ----------------
// servo order everywhere in this sketch:  FL hip, FL knee, FR hip, FR knee,
//                                         RL hip, RL knee, RR hip, RR knee
const uint8_t SERVO_PIN[8] = {2, 3, 4, 5, 6, 7, 8, 9};
const uint8_t TRIG = 10;
const uint8_t ECHO = 11;
const uint8_t BUZZER = 12;
const uint8_t STATUS_LED = 13;
const uint8_t BATT_PIN = A6;      // optional: battery+ -> 10k -> A6 -> 10k -> GND

// ---------------- calibration ----------------
// Fine trim in degrees, after the horns are fitted in calibrate pose (see README).
// Raise a value if that joint sits a little "short" of its neutral position.
int8_t TRIM[8] = {0, 0, 0, 0, 0, 0, 0, 0};
// If a servo turns the wrong way, flip its 1 to -1.
// HIP:  +1 = a bigger servo angle turns the leg anticlockwise seen from above.
// KNEE: +1 = a bigger servo angle pushes the foot down (lifts the body).
const int8_t DIR[8] = {1, 1, 1, 1, 1, 1, 1, 1};

// ---------------- geometry (matches the 3D model, do not change) ----------------
// hip joint +  moves the foot BACKWARD on the left legs and FORWARD on the right legs
const int8_t FWD[4]  = {-1, +1, -1, +1};   // FL FR RL RR: sign that moves the foot forward
const int8_t SIDE[4] = {+1, +1, -1, -1};   // sign that moves the foot to the left
const float HIP_MIN = -40, HIP_MAX = 40;   // tested collision-free range (CAD/check_fit.py)
const float KNEE_MIN = -40, KNEE_MAX = 35;

// ---------------- tuning ----------------
const float STRIDE = 18;        // hip swing (deg) either side of neutral when walking straight
const float TURN = 16;          // hip swing (deg) when turning on the spot
const float LIFT = 28;          // how far the knee lifts a stepping leg (deg)
const float HEIGHT_MIN = -15, HEIGHT_MAX = 25;
const float MAX_STEP = 6.0;     // fastest joint movement outside the gait: deg per 20 ms tick
const uint16_t TICK_MS = 20;    // 50 Hz control loop
const uint16_t FAILSAFE_MS = 700;
const uint8_t AVOID_CM = 20;    // auto mode: obstacle closer than this -> back off and turn
const float LOW_BATT_V = 6.4;   // 2 x 18650: warn below this (only with the A6 divider)

// ---------------- state ----------------
Servo servo[8];
float cur[8];                   // joint angles sent to the servos (deg, 0 = neutral)
float tgt[8];                   // where the joints are heading when not walking
float height = 0;               // knee offset of the standing pose
uint8_t speedLevel = 6;         // 1..10
bool trot = true;               // gait: trot (diagonal pairs) or creep (one leg at a time)
float vx = 0, vy = 0, wz = 0;   // walking command: forward, left, turn-left (-1..1)
float phase = 0;                // gait phase 0..1
bool walking = false;

enum Mode { MANUAL, AVOID };
Mode mode = MANUAL;
bool smartApp = false;
unsigned long lastCmd = 0, lastTick = 0, lastPing = 0, lastTele = 0, avoidUntil = 0;
uint8_t avoidStep = 0;
int distCm = -1;
bool calibrating = false;

// ---------------- scripted actions (key frames) ----------------
// each frame: 8 joint angles (deg, same order as the servos) + time to get there (x10 ms)
struct Frame { int8_t j[8]; uint8_t t; };
const Frame WAVE[] PROGMEM = {           // tilt the body away from the front-left leg, then wave it
  {{  0, 15,  0,  0,  0,  0,  0,-15}, 40},
  {{ 25,-40,  0,  0,  0,  0,  0,-15}, 40},
  {{-15,-40,  0,  0,  0,  0,  0,-15}, 30},
  {{ 25,-40,  0,  0,  0,  0,  0,-15}, 30},
  {{-15,-40,  0,  0,  0,  0,  0,-15}, 30},
  {{ 25,-40,  0,  0,  0,  0,  0,-15}, 30},
  {{  0, 15,  0,  0,  0,  0,  0,-15}, 40},
  {{  0,  0,  0,  0,  0,  0,  0,  0}, 40},
};
const Frame DANCE[] PROGMEM = {
  {{ 20, 15, 20,-15, 20,-15, 20, 15}, 30},
  {{-20,-15,-20, 15,-20, 15,-20,-15}, 30},
  {{ 20, 15, 20,-15, 20,-15, 20, 15}, 30},
  {{-20,-15,-20, 15,-20, 15,-20,-15}, 30},
  {{  0, 25,  0, 25,  0,-20,  0,-20}, 30},
  {{  0,-20,  0,-20,  0, 25,  0, 25}, 30},
  {{  0, 25,  0, 25,  0,-20,  0,-20}, 30},
  {{  0,-20,  0,-20,  0, 25,  0, 25}, 30},
  {{ 30,  0,-30,  0,-30,  0, 30,  0}, 35},
  {{-30,  0, 30,  0, 30,  0,-30,  0}, 35},
  {{  0,  0,  0,  0,  0,  0,  0,  0}, 40},
};
const Frame PUSHUPS[] PROGMEM = {
  {{  0, 30,  0, 30,  0, 30,  0, 30}, 40},
  {{  0,-25,  0,-25,  0,-25,  0,-25}, 50},
  {{  0, 30,  0, 30,  0, 30,  0, 30}, 50},
  {{  0,-25,  0,-25,  0,-25,  0,-25}, 50},
  {{  0, 30,  0, 30,  0, 30,  0, 30}, 50},
  {{  0,  0,  0,  0,  0,  0,  0,  0}, 40},
};
const Frame* action = nullptr;
uint8_t actionLen = 0, actionIdx = 0;
unsigned long frameStart = 0;
float frameFrom[8];

// ============================================================================
float clampJoint(uint8_t i, float a) {
  if (i % 2 == 0) return constrain(a, HIP_MIN, HIP_MAX);
  return constrain(a, KNEE_MIN, KNEE_MAX);
}

void writeServos() {
  for (uint8_t i = 0; i < 8; i++) {
    float a = 90.0 + DIR[i] * clampJoint(i, cur[i]) + TRIM[i];
    a = constrain(a, 0, 180);
    servo[i].writeMicroseconds(544 + (int)(a * (2400.0 - 544.0) / 180.0 + 0.5));
  }
}

void standPose(float* p) {
  for (uint8_t l = 0; l < 4; l++) { p[2 * l] = 0; p[2 * l + 1] = height; }
}

void beep(uint16_t ms, uint16_t hz = 2200) { tone(BUZZER, hz, ms); }

void startAction(const Frame* a, uint8_t len) {
  walking = false; vx = vy = wz = 0;
  action = a; actionLen = len; actionIdx = 0; frameStart = millis();
  for (uint8_t i = 0; i < 8; i++) frameFrom[i] = cur[i];
}

void stopAll() {
  action = nullptr; walking = false; vx = vy = wz = 0; calibrating = false;
  standPose(tgt);
}

// ---------------- gait ----------------
float smooth(float s) { return 0.5 - 0.5 * cos(PI * s); }   // 0..1 eased

void gaitPose(float dt) {
  float period = 1500 - 100 * speedLevel;                  // ms per full cycle: 1400 .. 500
  if (!trot) period *= 1.6;                                 // creep is slower but steadier
  phase += dt / period;
  if (phase >= 1) phase -= 1;
  // trot: diagonal pairs (FL+RR, FR+RL);  creep: FL, RR, FR, RL one after the other
  const float offT[4] = {0.0, 0.5, 0.5, 0.0};
  const float offC[4] = {0.0, 0.5, 0.75, 0.25};
  const float duty = trot ? 0.5 : 0.75;                     // fraction of the cycle on the ground
  for (uint8_t l = 0; l < 4; l++) {
    float a = STRIDE * (vx * FWD[l] + vy * SIDE[l]) + TURN * wz;
    if (a > HIP_MAX * 0.95) a = HIP_MAX * 0.95;          // stay inside the tested range
    if (a < HIP_MIN * 0.95) a = HIP_MIN * 0.95;
    float p = phase - (trot ? offT[l] : offC[l]);
    if (p < 0) p += 1;
    float hip, knee = height;
    if (p < 1 - duty) {                                     // swing: lift and move forward
      float s = p / (1 - duty);
      hip = -a + 2 * a * smooth(s);
      knee = height - LIFT * sin(PI * s);
    } else {                                                // stance: push back at constant speed
      float s = (p - (1 - duty)) / duty;
      hip = a - 2 * a * s;
    }
    cur[2 * l] = hip;
    cur[2 * l + 1] = knee;
  }
}

void drive(float x, float y, float w) {
  action = nullptr; calibrating = false;
  vx = x; vy = y; wz = w;
  if (!walking) { walking = true; phase = 0; }
}

// ---------------- sensors ----------------
int readDistance() {
  digitalWrite(TRIG, LOW); delayMicroseconds(2);
  digitalWrite(TRIG, HIGH); delayMicroseconds(10);
  digitalWrite(TRIG, LOW);
  unsigned long us = pulseIn(ECHO, HIGH, 20000UL);          // max ~3.4 m
  if (us == 0) return 400;
  return us / 58;
}

float readBattery() {
  int raw = analogRead(BATT_PIN);
  if (raw < 100) return 0;                                  // no divider fitted
  return raw * (5.0 / 1023.0) * 2.0;
}

// ---------------- commands ----------------
void handle(char c) {
  lastCmd = millis();
  if (c >= '0' && c <= '9') { speedLevel = c - '0' + 1; return; }
  switch (c) {
    case 'F': drive( 1, 0, 0); break;
    case 'B': drive(-1, 0, 0); break;
    case 'L': drive( 0, 0, 1); break;
    case 'R': drive( 0, 0,-1); break;
    case 'G': drive( 1, 0, 0.6); break;
    case 'I': drive( 1, 0,-0.6); break;
    case 'H': drive(-1, 0,-0.6); break;
    case 'J': drive(-1, 0, 0.6); break;
    case 'Y': drive( 0, 1, 0); break;
    case 'T': drive( 0,-1, 0); break;
    case 'S': if (mode == MANUAL) { walking = false; vx = vy = wz = 0; standPose(tgt); } break;
    case 'q': speedLevel = 10; break;
    case 'U': height = min(height + 5, HEIGHT_MAX); if (!walking && !action) standPose(tgt); break;
    case 'u': height = max(height - 5, HEIGHT_MIN); if (!walking && !action) standPose(tgt); break;
    case 'K': trot = true; break;
    case 'k': trot = false; break;
    case 'P': stopAll(); break;
    case 'O': stopAll(); for (uint8_t l = 0; l < 4; l++) tgt[2 * l + 1] = KNEE_MIN + 10; break;
    case 'C': stopAll(); height = 0; standPose(tgt); calibrating = true; break;
    case 'W': startAction(WAVE, sizeof(WAVE) / sizeof(Frame)); break;
    case 'E': startAction(DANCE, sizeof(DANCE) / sizeof(Frame)); break;
    case 'Z': startAction(PUSHUPS, sizeof(PUSHUPS) / sizeof(Frame)); break;
    case 'A': mode = AVOID; avoidStep = 0; beep(80); break;
    case 'M': mode = MANUAL; stopAll(); break;
    case 'V': tone(BUZZER, 1800); break;
    case 'v': noTone(BUZZER); break;
    case 'D': mode = MANUAL; stopAll(); noTone(BUZZER); break;
    case '#': smartApp = true; beep(60, 2600); break;
    default: break;
  }
}

// ---------------- auto obstacle avoid ----------------
void autoAvoid() {
  unsigned long now = millis();
  switch (avoidStep) {
    case 0:                                                  // walk forward until something is close
      if (distCm > 0 && distCm < AVOID_CM) {
        beep(120, 1500); drive(-1, 0, 0); avoidStep = 1; avoidUntil = now + 1500;
      } else drive(1, 0, 0);
      break;
    case 1:                                                  // back off
      if (now > avoidUntil) { drive(0, 0, random(2) ? 1 : -1); avoidStep = 2; avoidUntil = now + 2200; }
      break;
    case 2:                                                  // turn away
      if (now > avoidUntil) avoidStep = 0;
      break;
  }
}

// ============================================================================
void setup() {
  Serial.begin(9600);                                        // HC-05 default baud
  pinMode(TRIG, OUTPUT);
  pinMode(ECHO, INPUT);
  pinMode(BUZZER, OUTPUT);
  pinMode(STATUS_LED, OUTPUT);
  randomSeed(analogRead(A7));
  standPose(cur);
  standPose(tgt);
  for (uint8_t i = 0; i < 8; i++) {                          // one servo at a time: gentle on the battery
    float a = 90.0 + DIR[i] * cur[i] + TRIM[i];
    servo[i].writeMicroseconds(544 + (int)(a * (2400.0 - 544.0) / 180.0 + 0.5));
    servo[i].attach(SERVO_PIN[i]);
    delay(120);
  }
  beep(70); delay(120); beep(70, 2800);
}

void loop() {
  unsigned long now = millis();
  while (Serial.available()) {
    char c = Serial.read();
    if (c != '\r' && c != '\n' && c != ' ') handle(c);
  }

  // connection-lost failsafe (only with the smart app, which repeats held buttons)
  if (smartApp && mode == MANUAL && walking && now - lastCmd > FAILSAFE_MS) {
    walking = false; vx = vy = wz = 0; standPose(tgt);
  }

  if (now - lastPing >= 100) {                               // ultrasonic 10 x per second
    lastPing = now;
    distCm = readDistance();
  }
  if (mode == AVOID && !action) autoAvoid();

  if (now - lastTick >= TICK_MS) {
    float dt = now - lastTick;
    if (dt > 100) dt = TICK_MS;
    lastTick = now;
    if (action) {                                            // key-framed action
      Frame f;
      memcpy_P(&f, &action[actionIdx], sizeof(Frame));
      float s = (now - frameStart) / (f.t * 10.0);
      if (s >= 1) s = 1;
      for (uint8_t i = 0; i < 8; i++) {
        float goal = f.j[i] + ((i % 2) ? height : 0);
        cur[i] = frameFrom[i] + (goal - frameFrom[i]) * smooth(s);
      }
      if (s >= 1) {
        for (uint8_t i = 0; i < 8; i++) frameFrom[i] = cur[i];
        frameStart = now;
        if (++actionIdx >= actionLen) { action = nullptr; standPose(tgt); }
      }
    } else if (walking) {
      gaitPose(dt);
    } else {                                                 // move smoothly to the target pose
      for (uint8_t i = 0; i < 8; i++) {
        float d = tgt[i] - cur[i];
        cur[i] += constrain(d, -MAX_STEP, MAX_STEP);
      }
    }
    if (calibrating) for (uint8_t i = 0; i < 8; i++) cur[i] = 0;
    writeServos();
    digitalWrite(STATUS_LED, (walking || action) ? (now / 150) % 2 : HIGH);
  }

  if (smartApp && now - lastTele >= 500) {                   // telemetry line for the app
    lastTele = now;
    float v = readBattery();
    Serial.print(F("Eyes "));
    if (distCm >= 400) Serial.print(F("--")); else Serial.print(distCm);
    Serial.print(F(" cm   Battery "));
    if (v > 0) { Serial.print(v, 1); Serial.print(F(" V")); } else Serial.print(F("--"));
    if (v > 0 && v < LOW_BATT_V) Serial.print(F("  LOW!"));
    Serial.print('\n');
  }
}
