# Signal integrity, EMI and EMC

Most failures in the lab are geometry: a return current that must go around something, a cable that carries noise out, an ESD pulse that reaches the chip first.

## During design
- Stack-up SIG-GND-GND-SIG. On 2 layers: one side ground as whole as possible, fast tracks short.
- `impedance.py find pair 90 --s 0.16` for USB, `find se 50` for antenna and long fast lines. Compare with the factory's calculator for the same stack-up. A pair of a few centimetres at USB full speed forgives a lot, high speed forgives little, HDMI, PCIe and Ethernet nothing.
- `calc.py edge 1.5`: how long a track may be before it matters. It is the rise time that counts, not the clock frequency. `reflect.py len 1.6 --delay 6.04 80 45` judges lengths against a twentieth of the wavelength at 0.35 / rise time.
- Series resistors (22 to 100 Ω) at the source of every fast bus and clock. Decide this before the placement: they need a place in line with the tracks, right at the driver or at the connector the signal comes in by. A zone where the owner forbids parts is a question to the owner, not a reason to leave them out in silence.
- `reflect.py` (`line.json`) calculates what the receiver sees. **The whole path counts**: the track on the other board, the plug, the flex cable of the display. On a Raspberry Pi 5 HAT with an RGB display a "short" 20 mm track was part of 135 mm. The output resistance is voltage drop / current from the V_OL and V_OH lines (Pi 5, 4 mA setting: about 28 Ω low, 42 Ω high). If the maker gives no rise time, calculate a fast and a slow case and say so. The limit is the absolute maximum of the input, often only 0.3 V above its supply. The same resistor at the receiver does much less. A lower drive setting and the slow edge in software help without a part, but the next software update can undo them.
- Common-mode choke or at least a place for it at ports with long cables. Ferrite plus capacitor at the supply of noisy or sensitive blocks.
- ESD diodes at every contact a person can touch: connectors, buttons, card slots, keyboards. Low capacitance on fast pairs. Order: contact, clamp, resistor, chip, **in line**: the track runs through the pad of the clamp, not past it with a branch. The clamp's ground via directly at its pad, one of its own.
- Low-voltage lines (1.8 V, cameras, displays) need clamps for that voltage; a 5 V clamp protects nobody there.
- The flex cable of a display is often the best antenna of the product. Edges as slow as the display allows, series resistors at the source, ground on both sides of the clock, and a place for shielding: a bare strip of ground copper (`b.Mask`) where a conductive tape or gasket can land costs nothing and saves a new board.
- Metal stand-offs: decide on purpose whether they are ground, and connect them near the plugs, not beside a quiet circuit.
- Conducted noise leaves by the charging cable: a ferrite or a small filter at the input, the converter's hot loop away from it.

## The check
`emc_check.py --all` looks for ground under the fast tracks, ground vias beside layer changes, ground areas on the outer layers that lie far from any via (that happens unseen when a track is moved and cuts an area in two: on the trial board three reviewers and the rule check had missed it), the ground fence along the edge, floating copper and the ESD order. Put `"fast_nets"` and `"esd"` into `pcb.json`, otherwise the script guesses. Then look at each reported place.

What the script cannot see, so look for it yourself:
- Loops: input capacitor – high side – low side – back. The area of this loop decides the noise of the regulator.
- Tracks that run in parallel for centimetres with a clock or switch node.
- A crystal, an ADC input or a feedback node within a few millimetres of a coil, on either side of the board.
- The same net drawn twice side by side: a loop or a stub.
- A connector with all its signals and one ground pin at the far end.
- The shield of a connector: one good connection to ground near the connector, no long wire.
- A cable or flex that leaves the board beside a switch node or a coil.
- Slots cut into the ground by a row of vias with overlapping clearances.

## What you may promise
`calc.py emission` gives a first-order number, ±10 dB. Useful for comparing two versions, useless as a certificate. The honest sentence for the owner: "The layout follows the rules that usually lead to a pass. Whether it passes can only be shown in a test lab. A pre-scan of an hour with a prototype is cheap and worth it before a series." Radios (Wi-Fi, BLE) need a certified module with its antenna layout untouched, or their own certification.

If a product shall be sold, name what else it needs: CE/FCC with a declaration, battery transport test UN 38.3, RoHS, and the rules of the country. You are not the test house.

## The way back, solved
Rules (via beside every layer change, no slot below a fast track) find the usual faults. `return_path.py` finds the rest: it solves the currents in tracks, planes and vias at the frequency of the edge and draws them. Do it for every switching loop, every pair and every clock, and keep the pictures with `return_path.py doc`. Read it like this: blue must lie on orange; a red circle is a place where the way back leaves the way there; compare "there" and "back" in mm.
Limits: quasi-static, good while the loop is shorter than about a tenth of the wavelength; no cables, no case, not checked against a measurement. It compares layouts, it does not replace the laboratory. The simulator is a separate project (github.com/d4sync/return_current_sim, Node.js); without it the other checks still work.
