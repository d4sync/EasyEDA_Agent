# Schematic pages as code

`pages/<name>.py` contains one page. Example:

```python
from sch_build import part, res, cap
PAGE = {'page': '01_Power', 'texts': [{'x': 60, 'y': 780, 'text': 'USB-C in, 3.3 V'}], 'parts': [
    part('U1', 'C5446', 500, 600, {'GND': 'GND', 'Vin': 'VBUS', 'Vout': '3V3'}),       # pins by name ...
    part('J2', 'C2691448', 900, 600, {'#1': '3V3', '#2': 'SDA', '#3': 'NC', '#4': 'GND'}),   # ... or by number
    cap('C1', '10u', 420, 500, 'VBUS'), res('R1', '5.1k', 300, 400, 'CC1', 'GND')]}
```

- `epcb.py pins C5446` first: pin numbers and names exactly as the symbol has them, and the pad numbers of the footprint.
- `sch_build.py 01_power` builds or rebuilds the page and draws `build/sch/<page>.png`. Open the picture. Any pin you did not mention is an error, so nothing is forgotten silently. `NC` puts a no-connect mark.
- The page is A4: 1170 wide, 825 high, y points **up**. The title block covers x > 460, y < 200: keep parts and texts out of it.
- Units are 0.01 inch, keep x and y on multiples of 10. Leave 100 units around small parts, more around chips, so that net names do not overlap.
- Values not in the built-in table go into `parts.json`: `{"R": {"4.99k": "C…"}, "C": {…}}`.
- Net names: `3V3`, `VBUS`, `USB_DP`/`USB_DM`, clocks with `CLK` or `SCK`. The EMC check guesses fast nets from the names. List power rails in `pcb.json` under `power_nets` to get power flags.
- After a page is rebuilt its parts are new parts: `epcb.py import` puts them outside the board on the top side, so run `epcb.py place placement.json` and `epcb.py netcheck` again. For another part number, or a part that is not fitted, `sch_build.py update` (or `auto.py go`) exchanges it in place, and nothing moves.
- Another footprint on a finished board (a socket lying down against one standing up): do not rebuild the page. `sch_SourcePrimitiveComponent.replace` refuses a symbol of another size, so remove that one symbol with its own wires and flags, add the new one, look at the page (longer stubs may lie on a neighbour's wire, and the net list does not always show it), compare `build/netlist.txt` before and after, then `epcb.py import`: only this part becomes new on the board, all copper stays. Then place it, and delete or move by hand only the tracks and vias at its old pads.
- Connectors of the same family from other makers often carry the library's pin numbers from the opposite end. Assign nets by where the contact stands relative to the solder tails and the key of the plug, not by the number, or a shared cable swaps supply and ground.

## Check before you go on

`epcb.py netlist` writes `build/netlist.txt`. Read it with the datasheets open:
- Every supply pin has its capacitor, with the value and voltage rating the datasheet asks for **at the working voltage** (a 10 µF 0603 X5R at its rated voltage keeps a third).
- Every enable, mute, reset, boot and strap pin: what level does it have while the controller is off, in reset, or not programmed yet? This is where boards do strange things on the first day.
- Every pull-up goes to a rail that is alive whenever the signal is needed, and does not feed an unpowered chip through its protection diodes.
- Pin tables were compared with the maker's drawing and with any picture the owner sent. The owner's picture outranks your notes.
- Connectors: pin 1 on the drawing side, mirrored or not, cable type A or B, which side the contacts are on.
- I2C addresses do not collide. Boot pins of a microcontroller are not loaded by something that pulls them the wrong way.

`sch_review.py` runs EasyEDA's own rules over the net list in a second: lone pins, missing pull-ups and decoupling, boot and enable pins, CC resistors. It is a step of `auto.py go`. Repair each finding or accept it with a reason. It knows neither values nor datasheets, so it never replaces the reading.

## Mistakes that were really made

- An IC was added without its input capacitor because it "was only a load switch".
- An over-voltage cut-off was set with nominal values. With tolerances it tripped at 6.4 V while the thing it protected survives 6.0 V. Calculate lowest, nominal, highest (`calc.py divider`) for the trip level **and** for the level at which it switches on again.
- A protection FET without reverse-polarity thinking: ask what happens when the battery is plugged in backwards, when it is plugged in while USB is connected, when one of two cells is missing.
- Everything depended on one microcontroller. If its firmware is missing, can the owner still charge, switch on, switch off? A board must be safe with an empty controller.
- A crystal with load capacitors taken from another board. `calc.py xtal`.
- Series resistors were left out of a wide fast bus. They cost nothing in the layout phase and save an EMC redesign.
- Two parts placed so close that the wires of two nets touched. No DRC reported it, two red dots in the picture did. The page builder now names such places; open every page picture all the same.
- A part was changed in the page, but its value stayed in the simulation, the documents and the shopping list. `auto.py diff` shows what really changed; search the documents for the old number.
- Names on connectors and test pads did not follow a later net change. Check the printed texts at the end.
