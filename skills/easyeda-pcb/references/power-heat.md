# Current, voltage drop and heat

First the small numbers by `calc.py`, then the real copper by simulation. Both work on the exported Gerber files, so they see the board the factory makes.

## Current: `flow.py`
Quick look: `flow.py net 5V 3 L1.2 J4.1 J4.3`. For real work write the scenarios into `sim.json` (template). One entry per net along the path, from the connector pin to the load pin, **and the ground on the way back**. The scenario that matters is the worst one the owner will really use, for example full load from an almost empty battery, because the battery current is highest then.

Judge:
- Drop from connector to load under 2 % of the rail; for 5 V feeding a computer module under about 100 mV in total.
- Vias: 1.0 A for a 0.30 mm hole, 0.7 A for 0.20 mm. The script also removes the busiest via and solves again: the rest must survive, because one badly plated hole in a thousand is normal.
- Dense spots (above about 10 A per mm of width) beside a pad are normal when they are shorter than the pad. In the middle of an area they mean a bottleneck. Look at the picture: `epcb.py photo top`, `overlay.py flow full_load top`.
- Current does not share equally between vias. The first row takes most.

## A supply that has to change layers
Seen on a USB-C plug whose two supply pads lie on both sides of the data pins: the far pad went down through three vias in a row, over a narrow area and up again through the three vias of the near pad. On average everything was within the limit, and still it was poor.

- **Vias do not share equally.** The one nearest to the pad takes the most (0.56 A of 1.1 A with three in a row). Put them in two rows right at the pad, not in one line away from it, and look at the current of the busiest one, not at the sum.
- **Count each layer change twice**: down and up again both need the full number.
- **Lead the lower area to the place where the current is needed** (the surge protector, then the capacitor) and come up there, instead of loading the vias and the copper of the other pad with everything.
- **Calculate the bad case too**: one of two parallel plug contacts worn, all current through the other pad. Its ground pads need as many vias as the supply.
- A short via of 0.3 mm at 1.5 A loses only about 4 mW, so the limit of 1 A is margin and not the point where it burns. Say so when there is no room for more, for example below a chip.

## Behaviour over time: `transient.py`
`flow.py` and `heat.py` know only the steady state. Many boards fail in the first millisecond or after half an hour. Always calculate three things ("time" and "charge" in `sim.json`):
- **The largest load step from the weakest source**: radio burst, motor start, back light, with a nearly empty cell and the highest resistance of cell, plug, switch and regulator. Does the supply stay above the minimum of the chip? If not: bigger capacitor (helps for microseconds), lower resistance, a buck-boost, or a firmware rule that is written down.
- **Hot plugging**: a cable (about 1 µH per metre) and a ceramic capacitor ring to nearly twice the voltage, 9 V from a 5 V plug. Compare with the absolute maximum of the first chip and with the clamp: `max` in `sim.json` is **the lowest absolute maximum of all parts on that net, read from the datasheet page**, never the rating of the part you had in mind. A comfortable limit typed by hand makes a wrong board pass (it happened on our own sample board: 9 V at a regulator for 7 V, "0 outside a limit").
- **Charging in the closed case** with the temperature stop: how long, how hot, does it pause for ever?

Capacitance after the loss by DC voltage, not the printed value. Reaction time `tau` of a regulator from the load-transient figure in its datasheet (open the page: how long until the voltage turns round?), not guessed: with 20 µs instead of 2 µs our sample board showed 3.71 V on a 3.3 V rail that in truth stays below 3.35 V. A picture that looks alarming is a reason to check the input first, then the board. Give both limits, `min` and `max`. Open the pictures.

## Heat: `heat.py`
Losses per part come from you, so the result is as good as your reading of the datasheet:
- Switching regulator: efficiency curve at your input voltage, output current and temperature. Loss = Pout · (1/η − 1), minus the coil's own part if you list the coil separately.
- MOSFET and coil: I² · R with R at about 100 °C (roughly 1.3 × the value at 25 °C). Use `tc` 0.0038 with the 25 °C value.
- Linear regulator: (Vin − Vout) · I. No curve needed and no way around it. Small packages (SOT-23: 0.25 to 0.4 W) reach the **rating of the package** long before the chip looks hot in the picture: give `rated_W` from the table of absolute maximum ratings, `heat.py` compares with it. Calculate the short circuit at the output too.
- `psi_jb` (junction to board) from the thermal table. `RθJA` of the datasheet belongs to a test board, not to yours. Without a value: exposed pad 10, SOT-23 50 to 60, SOIC 35.

Cases: the bench (what the owner will compare with first), and the closed case with everything else that heats it. A closed plastic box of phone size gets about 5 to 8 K warmer inside per watt. That usually limits the product, not the chip.

Judge: chip at least 20 K below its limit in the worst case, plastic connectors and battery below 60 °C, a surface that a hand touches below about 45 °C (metal) or 55 °C (plastic).

`overlay.py heat closed top` and `overlay.py flow full_load top` draw the results on the real picture of the board. **Open both before you decide**: a table says which chip is hot, the picture says whether the heat can spread, which cold area lies next to it, and whether a hot spot reaches the battery, the crystal or the display. The current picture shows bottlenecks as bright necks in an otherwise dark area. Write down what you saw and what you changed, then open the picture again. Show the last one to the owner.

## Improving
More copper area at the hot pad on the same layer, then vias to the other side and copper there, then the inner planes. Move heat sources apart, keep them away from batteries, crystals and electrolytics. A second small part (two MOSFETs, a larger coil) often beats all copper. A few holes in the case and a small fan are worth more than anything on the board: say so if that is the truth.

## Honesty
On the board this skill comes from, the general model agreed with a detailed one within 2 % for voltage drop and losses and within about 10 K for heat, where the detailed model also knew the hot computer module below the board. Nothing of that was measured. Say "calculated" and give the assumptions. When somebody asks why the number is higher than on their older board, compare voltages, currents and losses with them instead of defending the number.
