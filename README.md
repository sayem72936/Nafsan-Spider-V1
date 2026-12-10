# NAFSAN SPIDER V1 – 3D-printed 4-legged walking robot

![NAFSAN SPIDER V1](Images/spider_iso.png)

A four-legged spider that walks, turns, crab-walks, waves, dances and avoids obstacles on its own.
It runs on an **Arduino Nano on a Nano expansion board**, moves on **8 SG90 micro servos** (2 per
leg), sees with an **HC-SR04** ("eyes" in its head) and is driven from an **Android phone over
Bluetooth**.

![The spider trotting (from the animation)](Images/spider_animation_preview.gif)

**▶ Watch the 3D animation:** [Images/spider_animation.mp4](Images/spider_animation.mp4) (46 s). It shows the parts going together, then the trot, spin, crab walk, creep gait, wave, dance, push-ups and auto avoid. The legs are driven by a copy of the Arduino sketch, so it moves exactly as the real robot does.

| Folder | What's inside |
|---|---|
| `STL/` | **The print files: 2 beds for a 200 × 200 mm printer**, already laid out in print orientation, plus previews. `STL/single_parts/` has each part alone, for reprints. |
| `CAD/` | Parametric source (Python). `spider_generator.py` = the parts, `check_fit.py` = fit and collision tests, `bed_layouts.py` = print beds. `check_fit_report.txt` = the latest test result. |
| `Arduino/NafsanSpiderV1/` | Arduino Nano sketch. It compiles cleanly: 11.5 KB flash, 499 B RAM. |
| `PhoneApp/NafsanSpider_Controller.aia` | Android controller app (MIT App Inventor project). `build_aia.py` regenerates it. |
| `Images/` | Rendered views, bed previews, the 2D design sheet (`spider_2D_design_sheet.png` / `.svg`), the wiring diagram (`spider_wiring_diagram.png` / `.svg`) and the step-by-step assembly pictures (`guide/`) and the 3D animation (`spider_animation.mp4`). |
| `NAFSAN Spider V1 - Build Guide.pdf` | **This guide as a printable PDF**, with all the pictures. `CAD/build_guide_pdf.py` rebuilds it after you edit this README. |

---

## 1. How it works

Each leg has two servos:

- **Hip servo** (in the body plate, shaft up): swings the leg forward and back.
- **Knee servo** (on the printed hip part): lifts the leg up and pushes it down.

The 4 legs sit on the diagonals (X layout). All 4 hips are identical and all 4 legs are identical,
so you print 4 of each. Walking uses a **trot** (diagonal legs step together, fast) or a **creep**
gait (one leg at a time, slower but steadier). You switch between them in the app.

| Walking | Inside (shell removed) |
|---|---|
| ![walking](Images/spider_walking.png) | ![inside](Images/spider_inside.png) |

Main sizes: body plate 122 × 110 mm. The whole robot is about 237 × 217 mm with the legs, and 98 mm tall. The body stands 40 mm off the ground,
with 19 mm clearance under the battery. Each foot can lift up to 42 mm.

### 2D design sheet

All views to scale with the main dimensions, and every part numbered (`Images/spider_2D_design_sheet.png`, or the `.svg` to zoom or print sharp):

![2D design sheet](Images/spider_2D_design_sheet.png)

## 2. Parts list

| Qty | Part | Notes |
|---|---|---|
| 1 | Arduino Nano (ATmega328P) | Clone is fine |
| 1 | Nano expansion board / Nano I/O shield with 3-pin S-V-G servo headers | Tested sizes: 53 × 36, 60 × 56 and 69 × 54 mm |
| 8 | SG90 micro servo (9 g), each with its single-arm horn and screws | MG90S (metal gears) is a drop-in upgrade, recommended for the 4 hips |
| 1 | HC-05 or HC-06 Bluetooth module | |
| 1 | HC-SR04 ultrasonic sensor | The eyes |
| 1 | 2 × 18650 battery holder + 2 × 18650 cells | 7.4 V |
| 1 | 5 V buck converter, **3 A or more** (MP1584EN 3 A mini, a 5 V 3 A RC UBEC, or an XL4015) | Powers the servos. The Nano board's own regulator is too weak for 8 servos. |
| 1 | KCD1 mini rocker switch (cut-out 19 × 13 mm) | In the roof |
| 1 | 470–1000 µF / 10 V capacitor | Across the servo power rail, stops resets |
| 1 + 1 | 1 kΩ + 2 kΩ resistor | HC-05 RX divider (**needed**) |
| 2 | 10 kΩ resistor | Battery voltage sensing (optional) |
| 1 | Passive buzzer | Optional: beeps and horn |
| 4 | M3 × 10 screws | Shell to plate (from below, they cut their own thread) |
| 16 + 8 | M2 self-tapping ear screws + horn screws | Included with the servos |
| 2 | Velcro straps, 16 mm wide, ~20 cm | Battery holder |
| — | Double-sided foam tape, Dupont jumper wires (F-F), thin hook-up wire | |
| 4 | Optional: rubber feet (heat-shrink tube or silicone tips) | Better grip on smooth floors |

## 3. Printing

Two jobs. Both files are in `STL/`, laid out for a **200 × 200 mm bed** (each layout fits inside 190 × 190 mm), every part in its print orientation:

| File | On the bed | Layout | Supports |
|---|---|---|---|
| `NAFSAN_SPIDER_BED_1_plate_2legs.stl` | Body plate + 2 legs | 181 × 177 × 11 mm | none |
| `NAFSAN_SPIDER_BED_2_shell_4hips_2legs.stl` | Body shell (roof down) + 4 hips + 2 legs | 163 × 177 × 54 mm | none |

| Bed 1 | Bed 2 |
|---|---|
| ![bed 1](Images/bed_1_layout.png) | ![bed 2](Images/bed_2_layout.png) |

**Settings:** PLA or PETG, 0.2 mm layers, 3 walls, 25 % infill (use 40 % for the legs and hips if
your slicer allows per-object settings). No supports, no brim needed.

- The horn pockets are on the bed side of the hips and legs. Turn on elephant-foot compensation (or
  use a light first-layer squish) so the pockets keep their size.
- The roof lettering is on the first layer of bed 2. Level the bed well.

## 4. Measure first (2 minutes with calipers)

SG90 servos and horns differ slightly between makers. The defaults are typical. If yours differ, change
the number at the top of `CAD/spider_generator.py`, then run the 3 scripts again (section 10).

| Parameter | Default | What it is |
|---|---|---|
| `SV_L`, `SV_W` | 22.8, 12.2 | Servo case length and width |
| `FL_Z` | 15.9 | Case bottom to the underside of the mounting ears |
| `FL_HOLE` | 27.8 | Distance between the 2 ear screw holes |
| `HORN_ARM` | 15.0 | Horn centre to the centre of the rounded arm tip |
| `HORN_ROOT_W`, `HORN_TIP_W`, `HORN_T` | 5.8, 4.0, 1.6 | Horn arm width at the hub, at the tip, and thickness |
| `HORN_FIT`, `SV_FIT` | 0.2, 0.3 | Clearances. Raise them if the horn or the servo is too tight. |

Quick test: print one hip first (5 g). Press a horn into its pocket and drop a servo into it. If both
fit, print everything.

## 5. Wiring

![Wiring diagram](Images/spider_wiring_diagram.png)

For a sharp version you can zoom or print, open `Images/spider_wiring_diagram.svg` (regenerated by
`CAD/spider_wiring.py`). The HC-SR04, buzzer and HC-05 take their 5 V and GND from the V / G pins of
the headers they plug into, so every connection is a plug on the expansion board.

**Power**

```
 BATTERY + ──► roof SWITCH ──► BUCK IN+        BUCK OUT+ (5.0–5.2 V) ──► expansion board servo "V" rail
 BATTERY – ─────────────────► BUCK IN–        BUCK OUT– ─────────────► expansion board GND
                                              + 470–1000 µF capacitor across V and GND
```

- **Set the buck to 5.0–5.2 V with a multimeter BEFORE you connect it.**
- Feed the 5 V into a free S-V-G header's **V** and **G** pins (for example the D13 header), or into the
  board's servo-power terminal if it has one. That also powers the Nano. Do not use the board's DC jack
  at the same time.
- If your board has a jumper that selects where the servo V rail gets power, set it to the external/5 V input.

**Signals**

| From | To | Note |
|---|---|---|
| Front-left **hip** servo | D2 | Servo plugs: brown = G, red = V, orange = S |
| Front-left **knee** servo | D3 | |
| Front-right hip / knee | D4 / D5 | |
| Rear-left hip / knee | D6 / D7 | |
| Rear-right hip / knee | D8 / D9 | |
| HC-SR04 VCC / TRIG / ECHO / GND | D10 V / D10 S / D11 S / D11 G | |
| HC-05 VCC / GND | D0 V / D0 G | |
| HC-05 **TXD** | **D0 S (RX)** | |
| HC-05 **RXD** | **D1 S (TX) through a divider** | D1 S → 1 kΩ → RXD, and RXD → 2 kΩ → D1 G (5 V → 3.3 V) |
| Buzzer + / – | D12 S / D12 G | Optional |
| Battery + (after the switch) | 10 kΩ → **A6** → 10 kΩ → GND | Optional: battery voltage in the app |

Label each servo cable (FL-H, FL-K …) before you build the legs. It saves a lot of guessing.

## 6. Assembly

**Tools:** small Phillips screwdriver, 2.5 mm Allen key, soldering iron, side cutters, multimeter.

### Which part goes where

| Part | Where it goes | Fixed with |
|---|---|---|
| Body plate (printed) | The base. Hip servos, board and shell sit on top, battery and buck underneath. | — |
| 4 × SG90 hip servo | In the 4 corner windows of the plate, shaft up and at the outer end | 2 ear screws each (come with the servo) |
| 2 × 18650 holder | Under the middle of the plate, cells facing down | 2 velcro straps through the 4 slots |
| Buck converter | Under the plate, right-hand side next to the battery | Foam tape |
| Nano + expansion board | On the 4 raised pads, Nano USB to the rear | Foam tape |
| 4 hip parts (printed) | On the hip servo shafts, pointing out along the diagonals | The horn screw |
| 4 × SG90 knee servo | In the hip parts, shaft at the outer end | 2 ear screws each |
| 4 legs (printed) | On the knee servo shafts, from the outside | The horn screw |
| HC-SR04 | Slides into the head of the shell, eyes forward | Held by the grooves and the plate |
| Body shell (printed) | Over everything, head at the front | 4 × M3 × 10 from below |

![Which part goes where](Images/guide/guide_00_parts_map.png)

### Step 1: Hip servos into the plate

![Step 1: hip servos](Images/guide/guide_01_hip_servos.png)

Push each hip servo into its window from the top, shaft up and at the **outer** end (towards the
corner). The ears rest on the plate. Fix with the 2 ear screws. Push the cable down and back up
through the oval hole just inside it.

### Step 2: Battery and buck converter

![Step 2: battery and buck converter](Images/guide/guide_02_battery_buck.png)

Underneath the plate: the battery holder in the middle (cells facing down so you can change them),
held by 2 velcro straps through the 4 slots. **Set the buck converter to 5.0 V before you connect
anything to it**, then stick it with foam tape on the right-hand side (next to the battery). Battery
and power wires go up through the rear oval hole.

### Step 3: Nano expansion board

![Step 3: board](Images/guide/guide_03_board.png)

Stick the expansion board on the 4 raised pads with foam tape, Nano USB towards the rear. The pads
lift it clear of the hip servo tops. Stick the HC-05 beside it, or on the inside of the shell.

### Step 4: Knee servos into the hip parts

![Step 4: knee servos](Images/guide/guide_04_knee_servos.png)

Lower each knee servo into a hip part from above: ears on the two uprights, shaft at the outer end
and on the flat (ear) side of the uprights. Fix with the 2 ear screws. Make all 4 the same.

### Step 5: Wire, upload, centre the servos

![Step 5: wiring](Images/guide/guide_05_wiring.png)

1. **Wire everything** as in section 5. Plug in the 8 servos (S-V-G: orange signal wire on **S**,
   brown on **G**): front-left hip D2, knee D3 · front-right hip D4, knee D5 · rear-left hip D6,
   knee D7 · rear-right hip D8, knee D9. Do not fit the hips and legs yet.
2. **Upload the sketch** (section 7). Switch on. All 8 servos go to their neutral position (90°) and
   the spider chirps twice. Leave it switched on for steps 6 and 7.

### Step 6: Fit the hips

![Step 6: hips](Images/guide/guide_06_hips.png)

Press a horn into the pocket under each hip part. Push it onto the hip servo's shaft so the hip
points **straight out along the diagonal**, away from the body centre (see the top view). Turn the
horn one spline tooth at a time until it is as close as possible. Fix with the horn screw through
the hole on top.

### Step 7: Fit the legs

![Step 7: legs](Images/guide/guide_07_legs.png)

Press a horn into each leg's pocket. Push it onto the knee servo's shaft so the first section of the
leg points **outward and a little up**, with the foot straight down. Fix with the horn screw from
the outside. Check that all 4 feet are at the same height.

### Step 8: HC-SR04 into the head

![Step 8: head](Images/guide/guide_08_head.png)

Press the switch into the roof first. Then turn the shell upside down and slide the HC-SR04 into the
head: pins up (towards the roof), eyes forward, board edges in the two grooves, until it stops. The
plate holds it in place once the shell is on.

### Step 9: Shell on

![Step 9: shell](Images/guide/guide_09_shell.png)

Wire the switch (section 5). Put the shell on the plate, with the head at the front and the servo
cables through the 4 corner notches. Fix it with 4 × M3 × 10 from below.

![Finished robot](Images/guide/guide_10_finished.png)

**Finally, trim the servos** (section 8) so it stands level.

## 7. Arduino code

1. Open `Arduino/NafsanSpiderV1/NafsanSpiderV1.ino` in the Arduino IDE (`Servo` library is built in).
2. Board: **Arduino Nano**. Processor: **ATmega328P (Old Bootloader)** for most clones. If the
   upload fails, try **ATmega328P**.
3. **Unplug the HC-05 (or its TXD wire) while uploading.** It shares D0/D1 with USB. Plug it back in after.
4. Upload. You can test without the phone: open the Serial Monitor at 9600 baud and type `F`, `S`, `W`.

**Behaviour**

- **Manual:** hold a direction in the app. The spider walks while you hold and stops when you let go.
- **Auto avoid:** it walks forward. If something is closer than 20 cm, it backs off, turns a random way
  and carries on.
- **Failsafe:** the app repeats the held button every 200 ms. If the phone disconnects, the spider stops within 0.7 s.
- **Telemetry:** the app shows the distance the eyes see and the battery voltage (if the A6 divider is fitted).
- **Joint limits:** hips ±40°, knees –40° … +35°. `check_fit.py` tests this whole range for collisions.

**Commands** (single characters, 9600 baud). Generic "Bluetooth RC car" apps work for F/B/L/R/S and the curves.

| Key | Action | Key | Action |
|---|---|---|---|
| F B L R S | forward, back, turn left, turn right, stop | G I H J | curves: fwd-left, fwd-right, back-left, back-right |
| Y T | crab walk left / right | 0–9, q | speed slow … fast |
| U u | body higher / lower | K k | trot gait / creep gait |
| P O | stand / sit down | W E Z | wave hello / dance / push-ups |
| A M | auto-avoid / manual | V v | horn on / off |
| C | calibrate: every servo to 90° | D | stop everything |

## 8. Trimming (after assembly)

Send `C` (or tap **CALIBRATE**). Every servo goes to 90°. Look at the robot:

- Each hip should point straight out along its diagonal.
- Each leg should have its foot straight down, all 4 feet on the floor, body level.

A spline tooth is about 17°, so some joints will be a few degrees off. Correct them in the sketch:
`TRIM[8]` (degrees, order FL-hip, FL-knee, FR-hip, FR-knee, RL-hip, RL-knee, RR-hip, RR-knee). Upload again.

If a joint moves the wrong way (a leg lifts when it should push), flip its `DIR` value from `1` to `-1`.
With SG90s mounted as described, all 8 are normally `1`.

## 9. Phone app (Android)

1. Go to **https://ai2.appinventor.mit.edu** (free, sign in with a Google account).
2. **Projects → Import project (.aia) from my computer** → `PhoneApp/NafsanSpider_Controller.aia`.
3. **Build → Android App (.apk)**, scan the QR code with your phone and install it.
   (Or install **MIT AI2 Companion** to try it live without building.)
4. Pair the HC-05 in the phone's **Settings → Bluetooth** (PIN **1234** or 0000).
5. Open **NAFSAN Spider**, tap **CONNECT**, pick the HC-05. On Android 12+, allow "Nearby devices".

The screen has:

- **D-pad:** forward, back, turn left/right and 4 curves. Hold to walk.
- **Crab buttons:** walk sideways.
- **Speed slider** (1–10).
- **Action buttons:** STAND, SIT, WAVE, DANCE, PUSH-UPS, HORN.
- **Mode buttons:** MANUAL, AUTO AVOID, and GAIT (trot or creep).
- **BODY ▼ / ▲ and CALIBRATE.**
- **Live readout:** the distance the eyes see and the battery voltage.

## 10. Changing the design

```
cd CAD
pip install manifold3d numpy pillow
python spider_generator.py     # parts + pictures (CAD/build, Images)
python check_fit.py            # must end with "ALL CHECKS PASSED"
python bed_layouts.py          # print beds -> STL/
python design_sheet.py         # 2D design sheet -> Images/
python animate.py              # 3D animation -> Images/spider_animation.mp4 (about 10 minutes, needs ffmpeg)
python spider_wiring.py        # wiring diagram -> Images/
python assembly_guide.py       # step-by-step pictures -> Images/guide/ (a few minutes)
python build_guide_pdf.py      # this README -> "NAFSAN Spider V1 - Build Guide.pdf" (needs Chrome or Edge)
```

**What `check_fit.py` tests (53 checks, all passing, see `CAD/check_fit_report.txt`):**

- **Parts:** every printed part is one solid piece.
- **Servos:** every servo fits its pocket with 0.3 mm clearance, and every ear screw lines up with its pilot hole.
- **Horns:** each horn fits its pocket and is locked against turning. Both horn screws can be reached with a screwdriver.
- **Shell and head:** the shell's 4 screw posts line up with the plate holes. The HC-SR04 slides into the head and is held there.
- **Assembly:** nothing clashes in the assembled robot (servos, battery, buck, board, plugs, switch, screws).
- **Motion:** each leg moves through its whole firmware range without hitting the body, the shell or its neighbour leg.
- **Standing:** all 4 feet touch the ground, the body clears the ground, and each foot lifts high enough to step.

The electronics in the test use typical sizes. The assembly test is run with 3 expansion-board sizes: 60 × 56, 69 × 54 and 53 × 36 mm.

## 11. Troubleshooting

| Problem | Fix |
|---|---|
| Upload fails | Unplug the HC-05 TXD wire. Try the other Nano processor option. |
| Nano resets when the legs move, servos twitch | The servos need the buck's 5 V (3 A+) and the capacitor. Check that all grounds are joined. Charge the cells. |
| No response from the app | HC-05 TXD → D0, RXD → D1 through the divider. Baud 9600. Its LED blinks slowly once connected. |
| Walks in circles / a leg drags | Check the trims (section 8). Make sure all 4 feet touch the floor in calibrate pose. |
| Slips on smooth floors | Add rubber tips to the feet. Use the creep gait, and slower speed. |
| Hips feel sloppy | SG90 shafts flex under load. Use MG90S for the hips, and check the horn screws are tight. |

## Licence

© 2026 NAFSAN ROBOTICS. Everything here (3D designs, pictures, video, this guide and all the code) is
licensed **CC BY-NC-SA 4.0: non-commercial use only**. You may build, change and share it for personal,
school and club use if you credit NAFSAN ROBOTICS and share your changes the same way. Selling parts, kits,
robots or files, or using the code or designs commercially, needs written permission. See [LICENSE](LICENSE).

Arduino is a trademark of Arduino SA. NAFSAN ROBOTICS is not connected with or endorsed by Arduino.
