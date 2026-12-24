# First power-up of the watch board

Do it in this order. Each step has to pass before the next one. Nothing here has been measured yet: values marked (*) are calculated. Coordinates are mm from the upper left corner of the parts side, x to the right, y down, USB plug on the right.

## 0. What can destroy the board
1. A display or battery plugged in before the voltages are checked.
2. A bare lithium cell without its own protection board: nothing on this board stops it from being emptied too far.
3. A cell with the wires the other way round. Plus is the LEFT pin of J2 (seen on the parts side, plug opening down). Ready-made cells with this plug come in both versions: measure every cell before it goes in.
4. The metal back of the display touching the solder joints of the USB plug: 0.5 mm foam tape first.

## 1. Tools
Supply with current limit, multimeter, magnifier, USB-C cable, resistors 33 ohm 1 W and 100 ohm.

## 2. Before any power
Under the magnifier: pin 1 of U2, U4 and U5, bridges at J3 (0.5 mm) and J1. Resistance to GND at (16.0, 35.8):

| Rail | Point (x, y) | Expected |
|---|---|---|
| VBUS | (32.4, 22.02) | over 10 kohm (*) |
| VBAT | (24.45, 31.35) | over 100 kohm (*) |
| VSYS | (31.85, 31.2) | over 10 kohm (*) |
| 3V3 | (34.3, 31.2) | over 1 kohm, rises while the capacitors fill (*) |

## 3. First power: no battery, no display, supply 5.0 V, limit 100 mA, on VBUS (32.4, 22.02) and GND (16.0, 35.8)
| Step | Do | Measure at (x, y) | Good | Stop if |
|---|---|---|---|---|
| 1 | supply on | VSYS (31.85, 31.2) | 4.3 to 4.5 V | over 4.6 V, or the limit is reached for more than a second |
| 2 | | 3V3 (34.3, 31.2) | 3.23 to 3.37 V | over 3.4 V |
| 3 | | J3 pins 1, 4 and 11: (9.44, 28.03), (10.94, 28.03), (14.44, 28.03) | 3.3 V | anything else: do not plug the display in |
| 4 | | J3 pin 3 (10.44, 28.03) | 0 V | |
| 5 | supply off; 3.8 V, limit 100 mA on J2 pin 1 (28.63, 33.17), minus on pin 2 (29.88, 33.17) | VBAT (24.45, 31.35), then 3V3 (34.3, 31.2) | 3.75 to 3.8 V, 3.3 V | VBAT stays at 3.0 V: Q1 does not switch on |
| 6 | the same supply turned round | VBAT (24.45, 31.35) | 0 V, no current | any current over 1 mA |

## 4. Load, step by step
On battery supply 3.8 V, limit 0.8 A: 33 ohm between 3V3 (34.3, 31.2) and GND (16.0, 35.8) = 0.1 A for ten minutes, then the radio test of step 5. Note the temperature of U3 and U2. Then 3.5 V: 3V3 has to stay above 3.0 V with 33 ohm.

## 5. Functions
1. USB-C cable to a computer: a "USB JTAG/serial" device appears. If not: hold SW2, tap SW3 (reset), let SW2 go.
2. If USB stays silent: serial messages on TX (26.6, 8.9) and RX (28.8, 8.9), 115200 baud, 3.3 V.
3. I2C on SDA (2.3, 20.25) and SCL (3.3, 22.4): the sensor answers at 0x6A.
4. Power off, display in J3 (contacts away from the board, pin 1 left), power on: back light, then a test picture.
5. Motor on M+ (6.0, 35.6) and M- (3.2, 35.6): 3 V coin motor, not more than 100 mA.
6. Cell in, USB in: LED D1 lights while charging. Charge current 0.14 to 0.17 A. Warm TH1 with a hair dryer: charging has to stop near 51 C.
7. Radio on at 3.6 V: oscilloscope on 3V3 (34.3, 31.2), lowest value above 3.0 V (*).

## 6. Limits
- Input 5 V USB only. Cell 3.7 V nominal, 250 to 400 mAh, with protection board.
- Radio not without pause while charging in a closed case; average system current below 90 mA then.
- Motor and radio peak never together; radio off below 3.5 V at the cell.
