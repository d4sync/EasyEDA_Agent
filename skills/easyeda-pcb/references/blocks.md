# Circuit blocks: what to look out for

Checklists for blocks that come back on almost every board. They tell you what to check, not what values to use: values come from the datasheet of the part you chose.

Contents: USB-C input · battery and charger · switching regulator · linear regulator · load switch and eFuse · microcontroller · USB data · display · audio · I2C sensors · buttons and connectors · test points

## USB-C input (device)
- 5.1 kΩ from **each** CC pin to ground, two separate resistors. One shared resistor fails with some cables.
- Configuration pins of a PD trigger chip: read what an **open** pin asks for. One common chip has internal pull-ups and asks for 28 V when its pins are left open.
- Without a PD controller expect 5 V only, and 0.5 A until the CC level says more. With PD: everything on VBUS must survive the highest voltage the controller can ask for, plus the overshoot at plug-in. TVS chosen by its clamp voltage, not by its stand-off voltage.
- Input capacitance on VBUS before a switch: 1 to 10 µF. More breaks the inrush rule.
- Both D+ pads and both D− pads joined right at the connector. ESD part next, then the chip.
- Shield to ground at the connector, all shell pads soldered.
- The current starts at the pads: two or more pads, short, straight into an area. Vias right behind them for the full current, one spare.

## Battery and charger
- Charge current at most what the cell's sheet allows (often 0.5 C for small pouch cells), end voltage right for the chemistry, NTC input used or tied the way the sheet says.
- Can the board run while it charges? Without a power path the load disturbs the end-of-charge detection.
- Protection against over-charge, over-discharge, short circuit: in the cell pack or on the board, never "probably in the pack". Trip values with tolerance against the cell's limits.
- Reverse polarity: plugs of LiPo cells are not standardised. Print + and − beside the connector and protect with a FET if the owner uses loose cells.
- Two cells in series need balancing and protection for each cell. The minus of the pack is not ground when the protection sits in the minus line; keep these nets apart in name and copper.
- A battery supplies tens of amperes into a short: battery copper is fused or protected as near to the connector as possible, no signal vias in between, nothing under screw heads.
- **Look for faults that nobody would notice.** The fab minimum says what can be etched, not what a solder bead does. Copper of the two ends of a fuse nearly meeting below its body, or system ground close to the cell's minus in front of the protection transistors: a bridge there removes the protection and the device goes on working. Such gaps get 0.4 mm or more, below a fuse body no copper at all.
- **No ceramic capacitor directly across a cell before the first fuse or cut-off.** A cracked one is a short that nothing switches off: 2 to 8 A, hot enough to burn. Behind the fuse, or two in series, or a soft-termination type, or leave it out and check the ripple.
- Think of the cracked capacitor on every rail: does something limit the current and does anybody notice? A fuse that holds 10 A does not see a fault of 3 A.
- Charging stops outside the temperature window of the **cell** (often 0 to 45 °C) by hardware: the divider at the NTC input decides it, not the firmware. Many chargers go on to 60 °C by default, and return to defaults after their watchdog.
- Deep discharge: follow the voltage by which the protection cuts off and the one at which charging is allowed again. If nobody charges below the cut-off voltage, a cell that was left in a drawer never comes back. Allow the charger's pre-charge with a time limit.
- Protection FETs in the minus line: while they are off the ground of the board floats, so no measurement of the battery voltage is valid then.
- Shelf current: add up every part that stays connected, dividers too. "Off" for three months should not kill the cell. Use the ship mode of the charger; sleep of the controller is not enough.
- Loose cells: same plug as the cells the owner already has, three pins or another shape where two cells could be exchanged, plug them in one after the other in any order without damage, wires short and twisted, plug and wire rated for the current. For more current solder pads beside the plug.
- Balancing by a part that works alone, not by firmware.
- Lowest battery voltage × dropout decides whether 3.3 V holds at the peak current.

## Switching regulator
- Input capacitor loop first, everything else later. High-frequency ceramic 100 nF directly at the pins in addition to the large ones.
- **Count a ceramic input capacitor by what is left at the rail voltage, not by its label.** A 10 µF 25 V 0805 X5R can keep only about 3 µF at 8.4 V: open the DC bias curve of the exact part. No curve: say that the number is assumed. Use the same reduced value in every loop and ripple calculation, and include the other capacitors on the same area before calling one too small.
- **SOT-23-6 regulators with GND, SW, VIN side by side**: a capacitor laid across pins 1 and 3 gives the smallest input loop (about 0.3 nH), but the switch node then squeezes between its two pads: an 0805 leaves 0.3 mm of copper, a 1206 leaves more than 1 mm for nearly the same loop. TI measured three layouts of this package in SLVA922 (loop inductance, ringing, temperature); compare with that, not only with the drawing in the data sheet.
- **Look for the maker's application report and evaluation board of the same package**, not only for the layout page of the data sheet: they show real copper and measured results, so "different from the drawing" can be told apart from "worse".
- Capacitance at the working voltage, coil by saturation at the peak current and highest temperature.
- Feedback: divider at the pin, sense track from the output capacitor, not from the coil, away from the switch node.
- Enable pin with a divider, not with a resistor and capacitor straight from the input: when the input collapses, a charged capacitor holds the pin above VIN, which many sheets forbid.
- Capacitance under DC voltage at **each** pin, also the minimum the charger's or converter's sheet asks for at its middle node.
- Bootstrap, soft start, mode pin, enable threshold: read each one. Can it start into a charged output? What does it do below its minimum input?
- Switch node small, on one layer, no vias if possible.
- A regulator that fails short puts its input on the output. If something expensive hangs there, an eFuse with over-voltage cut-off between them.

## Linear regulator
- Heat = (Vin − Vout) × I, `calc.py ldo`. Output capacitor with the ESR range the sheet asks for.
- Dropout at the peak current, with the battery nearly empty.
- Reverse current when the output is held up and the input falls.

## Load switch and eFuse
- An input capacitor right at the pin, even if the sheet hides it in the text. Without it the supply line's inductance kills the part at switch-off.
- Current limit with tolerance: the lowest value must be above the real peak, the highest below what the copper and connector stand.
- Slow start fast enough for the load, slow enough for the source.
- What does it do after a fault: retry or stay off?
- Over-voltage cut-off: calculate the level at which it comes back, with tolerance. If the lowest return level is below the normal voltage, some boards of a batch stay off for ever. 0.1 % resistors are cheap here.

## Microcontroller and radio module
- All supply pins, all with capacitors; the exposed pad to ground with vias.
- Boot and strap pins: levels at reset are defined by resistors and not disturbed by what is connected there. Get the list from the datasheet for the exact chip.
- Reset with the resistor and capacitor the maker asks for. A way to program it when the firmware is broken: buttons or test pads for boot and reset, and the serial or USB lines.
- Radio peaks: an ESP32 draws several hundred mA for a moment. Regulator, capacitors and battery path must supply it without a dip.
- Module antenna over the board edge or with the free area of the datasheet, no copper on any layer, no battery, display, screw or USB shell nearby.
- Pins that only exist as inputs, or are used by the flash inside the module: check before the schematic, not after.
- External flash: its place belongs in the first placement plan, not into the space left over. Compare its pin order round the package with the order of the flash pins of the controller; in the right rotation all six lines run on one layer without a via. If the wide SOIC-8 does not fit beside the pins, look for the same chip as USON-8 2 x 3 mm before you accept long lines with vias. Its capacitor sits at the supply pin; the decoupling of the controller's neighbouring supply pins must still have room.
- Default pins of the framework: many cores open a serial port on fixed pins before your code runs. Whatever hangs there sees traffic at each start; do not put a power switch on them.
- What does the board do when this chip is empty or hangs? Charging, switching off and all protections must work without it.
- What does every output do before the firmware runs? Motors, backlights, amplifiers and power switches get a resistor that keeps them off.

## USB data
- 90 Ω pair, equal length, ground below, no stubs, at most one layer change with ground vias beside it.
- Hub: crystal and its capacitors, over-current inputs, VBUS switch per port, unused ports as the sheet says.
- A cable leaves here: a common-mode choke, or its place, close to the connector. Match the length on each side of it by itself.
- A device must not feed VBUS back to the host.

## Display on a flex cable
- Pin 1, contact side, cable type (contacts on the same side or on opposite sides) and the folding of the cable decide the pin order. This is the most common fatal mistake, so work it out in writing:
  1. From the display's drawing: is pin 1 left or right when you look at the picture side with the cable pointing down? On which side of the cable are the bare contacts there?
  2. Fold the cable the way it will lie in the product. A fold to the back mirrors it: seen from the back of the board, left and right change places, and contacts that faced the back of the display now face away from the board.
  3. From the connector's drawing: pin 1, and whether its contacts touch the cable from below (bottom contact) or above (top contact).
  4. Write the table display pin → connector pin. With n pins it is either `k` or `n + 1 − k`. Then check the length, because it decides where the connector goes: a fold round the edge of the board uses about 1.6 × the distance between the two layers of cable (board, display back and air between them), plus the insertion depth of the connector, plus 1 mm to spare. Example: 3 mm between the layers use 4.7 mm of cable.
  5. Say in the bring-up document how to test it before the display is plugged in: supply and ground at the named connector pins.
  In doubt take a connector with contacts on both sides, but the order of the pins is still yours.
- Backlight: LED current and voltage from the display's sheet, driver or resistor for it, PWM pin low at reset.
- Order of supplies and reset timing.
- Parallel RGB buses: series resistors at the source, clock with extra distance, all lines above ground, length only roughly equal (a few cm do not matter below 50 MHz).

## Audio
- Class-D outputs: short, together, ferrite plus capacitor if the speaker wire is longer than a few cm; speaker minus is not ground.
- Quiet supply for the codec, ground in one piece (no split), no switch node near the inputs.
- Mute or shutdown held during power-up, or the owner hears a bang at each start.
- Headphone jack: which contact is the switch, and is it open or closed without a plug?

## I2C sensors
- One set of pull-ups per bus, to the rail that is alive when the bus is used. Addresses do not collide.
- Motion sensor near the middle of a stiff area, away from screws, motors and heat, axes noted on the silkscreen or in the documents.
- Interrupt lines to pins that can wake the controller.

## Keyboard matrix
- One diode per key where several keys are pressed together. Series resistors of about 1 kΩ and pull-ups of about 47 kΩ keep ESD and noise out; give the lines time to settle after each row change (calculate R · C with the capacitance of the flex).
- Every line that leaves the board gets the same protection order as any other contact.

## Buttons and connectors
- Everything a finger can reach gets an ESD path. Button lines: resistor plus 100 nF, or debouncing in firmware plus an ESD part.
- The metal tabs of a connector go to ground, and its keep-out from the drawing (often also on copper under switches) is kept.
- Distance of a connector from the board edge comes from its drawing: a plug that touches the case first does not reach its contacts.
- Connector retention: more than the signal pads must be soldered. Hand force on side buttons goes into the board: anchor pads, enough edge.
- Same connector type for two different voltages: do not. If you must, a clear print, **and a pin order that survives the wrong plug**: same position for ground and data on both, and the pin that is the supply on one left open on the other.

## Test points
- Every rail, ground (several, spread), every bus, reset, boot, enable lines and power-good. 1.0 to 1.5 mm, on one side, reachable when the board is mounted.
- Pads for a probe get no solder paste (`rt.py` test pads do that by themselves).
- Print the net name next to each. Check after every change that the text still matches the net.
