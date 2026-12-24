# esp32_watch_test, a simple smartwatch board

24 December 2026 · V1 · all decisions made by the agent, because the owner asked not to be waited for

## 1. What it is
A wrist watch with colour display, motion sensor, two side buttons and vibration, charged by USB-C. The ESP32-C6 module brings Wi-Fi 6, Bluetooth LE and native USB, so programming and charging use the same plug. Firmware is not part of this job.

## 2. Mechanics
- Board 36 x 38 mm, 1.6 mm, upper corners R 8, lower corners R 3. All 50 parts on one side (L1, towards the wrist); the other side (L4) is flat and carries the display.
- Display: EastRising ER-TFT013-1, 1.3 inch, 240 x 240, ST7789, 26.2 x 29.2 x 1.5 mm. Its cable folds round the lower board edge into J3 (contacts on the upper side, display pin k = J3 pin k).
- USB-C on the right edge of the parts side, buttons SW1 and SW2 on the opposite edge (0.5 mm over the edge), reset SW3 inside, reachable beside the battery through a pin hole.
- Battery 502030 (5 x 20 x 30 mm, 250 mAh, with its own protection board), long side across the board, in front of the lower half (y 18 to 38).

**Seen in the fit pictures** (`docs/pictures/fit_back_parts.png`, `fit_front_parts.png`, `fit_back_cut_x30.4.png`):
- The battery connector J2 is the tallest part (3.6 mm) and stands under the battery, 0.50 mm clear. J1 follows with 0.85 mm. These two alone make the watch about 15 to 16 mm thick. J2 has no 3D model; it is a box from its data sheet.
- Considered: battery upright (y 8 to 38) beside J1 and J2, about 1 mm thinner. Rejected: it would lie 3 mm from the antenna, now it is 12.5 mm away.
- The two inner shell joints of J1 come through under the edge of the metal display back. The shell legs end inside the board, but solder may stand out 0.1 to 0.3 mm. Decision: 0.5 mm foam tape between board and display (0.2 mm left in the picture), with a warning on the silkscreen. My first plan of 0.15 mm tape would have pressed the metal frame onto the joints.
- The case is only a plausible box (inside 37.6 x 41.7 mm). Below the lower edge 3 mm are kept for the battery plug, its wires and the bend of the display cable; the length of the real plug is unknown.

## 3. Rails
| Rail | From | V min / typ / max | A typ / max | Loads | On when |
|---|---|---|---|---|---|
| VBUS | J1 | 4.5 / 5.0 / 5.5 | 0.2 / 0.47 | charger U2 | cable in |
| VBAT | cell through Q1 | 3.0 / 3.8 / 4.2 | 0.03 / 0.54 | U2 | cell in |
| VSYS | U2 power path | 3.1 / 3.8 / 4.5 | 0.04 / 0.54 | U3 | cell or cable |
| 3V3 | U3 RT9080-33, 600 mA | see section 7 / 3.3 / 3.37 | 0.04 / 0.54 | module, display, sensor, motor | always |

Charge current 890 / 5.6k = 0.16 A (0.14 to 0.17 A). Input limit 500 mA by hardware (EN1 pulled up from VBUS). Deep sleep about 30 uA (calculated).

## 4. Parts
| Ref | Function | Part, LCSC | Stock 24 Dec 2026 | Why |
|---|---|---|---|---|
| U1 | radio module | ESP32-C6-MINI-1-N4, C5736265 | 4103 | certified, antenna on it; every C3-MINI-1 had stock 0 |
| U2 | charger, power path | BQ24074, C54313 | 3445 | watch runs while it charges, 500 mA limit in hardware |
| U3 | 3.3 V | RT9080-33, C841192 | 4405 | 600 mA for the radio peak, 2 uA of its own |
| U4 | motion | LSM6DS3TR-C, C967633 | 7499 | wrist gesture and steps in the sensor, I2C 0x6A |
| U5 | USB protection | USBLC6-2SC6, C2827654 | 196830 | |
| J1, J3, J2 | USB-C, display, battery | C165948, C262643, C53454634 | 168360, 60730, 5450 | |
| SW1, SW2 | side buttons | EVQP7C01P, C388883 | 8860 | the first choice (SKRTLAE010) has a library footprint with pads 0.075 mm from its own holes |
| TH1 | temperature sensor | NCP18XH103F03RB, C13564 | 620180 | charging pauses at about 51 C, goes on at 48 C |

All codes: `build/fab/bom.csv`.

## 5. Interfaces
- USB full speed: 0.15 mm tracks, 0.16 mm apart, 86.5 ohm calculated, 16.8 mm on L1, clamp before the chip.
- Display SPI with 33 ohm at the module. I2C 4.7k. Motor: 3 V coin motor up to 100 mA, wires on M+ and M-.
- Pins: BTN1 IO2, battery voltage IO3 (half), sensor interrupt IO4, back light IO5, LCD CS IO0, SCK IO1, DC IO6, SDA IO7, RST IO18, TE IO14, USB IO12/13, BTN2 and BOOT IO9, SCL IO19, SDA IO20, motor IO21, PGOOD_N IO22, CHG_N IO23 (the last two need the pull-up inside the chip).

## 6. Board
4 layers SIG-GND-GND-SIG, JLC04161H-3313, holes 0.20 and 0.30 mm, track 0.15 mm or more, spacing 0.15 mm. No option that costs extra: no filled or half holes, no controlled impedance ordered. No copper on any layer under the antenna (y below 5.45).

## 7. Safety, current and heat (all calculated, nothing measured)
- **Current pictures** (`flow_*.png`): the densest place is the VBAT copper between Q1 and U2 at (25.6, 28.5), 1.9 A per mm at the radio peak of 0.54 A. Worst via 0.25 A of 1.0 A allowed, worst drop 5 mV in 3V3. Nothing had to be widened.
- **Radio peaks** (`time_radio_bursts.png`): with a weak cell the regulator runs out of voltage. 3V3 stays above the 3.0 V of the module down to a resting cell of 3.48 V (typical) or 3.66 V (worst regulator); with the motor on 3.58 V or 3.80 V. Firmware rule: never motor and radio together, lower radio power below 3.7 V, radio off below 3.5 V.
- **Heat pictures** (`heat_*.png`): hottest is always the corner of charger and regulator, lower right. First version: 0.19 A charge current and a fixed resistor instead of a sensor, 1.7 W in the closed case with the radio on. Changed to 0.16 A and TH1: charger 75 -> 70 C, board on average 61 -> 58 C in the same still air case (`before/heat_closed_normal_before_0.19A_top.png` against `heat_closed_normal_top.png`), and above 51 C charging now stops by itself.
- Charging while the radio rests: board 41 to 59 C on average, depending on how well it touches the housing (two limits, 25 and 64 K/W). Charging takes about 100 minutes and the sensor may pause it once or twice (up to 110 minutes).
- Charging while the radio sends all the time does NOT work in a closed watch: chips at 121 to 140 C in still air, housing about 58 C. Firmware rule: while the cable is in, keep the average system current below about 90 mA (housing below 43 C at 30 C room).
- Battery plugged in the wrong way: Q1 stays off. If USB is in as well, the charger pushes only its small test current; do not leave it like that.
- No undervoltage switch on the board: the cell needs its own protection board. Cell limit for charging is usually 45 C; TH1 sits on the warmer board, so it stops early enough only if the cell is not hotter than the board.

## 8. Decisions
| Question | Decision | Reason |
|---|---|---|
| Module | ESP32-C6 instead of C3 | stock |
| Charge current | 0.16 A instead of 0.19 A | heat picture of the closed case |
| TS pin of the charger | sensor TH1 under the middle of the battery | same picture; it pauses charging without firmware |
| 3V3 supply | linear, not switching | simple and quiet; costs 0.32 W only when the radio sends without pause |
| Battery place | across the lower half | antenna before 1 mm of thickness |
| Gap to the display | 0.5 mm foam | fit picture, solder joints of J1 |
| Antenna | at the board edge, copper kept away | the maker wants 15 mm free all round; here the USB shell is 4 mm to the side and the display 3.3 mm below. Range will be lower than on a development board |

## 9. Open
- Range of the antenna in the case, temperature of the closed watch, length of the battery plug: measure on the first board.
- Better in V2: a pin that lets the firmware switch charging off; a flatter battery connector (saves up to 0.35 mm before J1 becomes the tallest).
