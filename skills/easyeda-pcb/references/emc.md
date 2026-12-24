# Signal integrity, EMI and EMC

Most failures in the lab are geometry: a return current that must go around something, a cable that carries noise out, an ESD pulse that reaches the chip first.

## During design
- Stack-up SIG-GND-GND-SIG. On 2 layers: one side ground as whole as possible, fast tracks short.
- `impedance.py find pair 90 --s 0.16` for USB, `find se 50` for antenna and long fast lines. Compare with the factory's calculator for the same stack-up. A pair of a few centimetres at USB full speed forgives a lot, high speed forgives little, HDMI, PCIe and Ethernet nothing.
- `calc.py edge 1.5`: how long a track may be before it matters. It is the rise time that counts, not the clock frequency.
- Series resistors (22 to 100 Ω) at the source of every fast bus and clock.
- Common-mode choke or at least a place for it at ports with long cables. Ferrite plus capacitor at the supply of noisy or sensitive blocks.
- ESD diodes at every contact a person can touch: connectors, buttons, card slots. Low capacitance on fast pairs. Order: contact, clamp, resistor, chip. The clamp's ground via directly at its pad.

## The check
`emc_check.py --all` looks for ground under the fast tracks, ground vias beside layer changes, the ground fence along the edge, floating copper and the ESD order. Put `"fast_nets"` and `"esd"` into `pcb.json`, otherwise the script guesses. Then look at each reported place.

What the script cannot see, so look for it yourself:
- Loops: input capacitor – high side – low side – back. The area of this loop decides the noise of the regulator.
- Tracks that run in parallel for centimetres with a clock or switch node.
- A connector with all its signals and one ground pin at the far end.
- The shield of a connector: one good connection to ground near the connector, no long wire.
- A cable or flex that leaves the board beside a switch node or a coil.
- Slots cut into the ground by a row of vias with overlapping clearances.

## What you may promise
`calc.py emission` gives a first-order number, ±10 dB. Useful for comparing two versions, useless as a certificate. The honest sentence for the owner: "The layout follows the rules that usually lead to a pass. Whether it passes can only be shown in a test lab. A pre-scan of an hour with a prototype is cheap and worth it before a series." Radios (Wi-Fi, BLE) need a certified module with its antenna layout untouched, or their own certification.

If a product shall be sold, name what else it needs: CE/FCC with a declaration, battery transport test UN 38.3, RoHS, and the rules of the country. You are not the test house.
