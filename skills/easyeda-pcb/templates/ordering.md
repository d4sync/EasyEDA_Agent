# Ordering the board and the parts

Nothing has been ordered. Uploading, ordering and paying is the owner's step; an agent asks before it even opens an order page.

## 1. Board
Use the files of **one** `release/` folder, the newest one. Its `MANIFEST.txt` names the state of the board; `auto.py` warns when the board has changed since.

| Field | Choose | Why |
|---|---|---|
| Size, layers | << from the Gerber files >> | |
| Thickness, copper | << 1.6 mm, 1 oz outside, 0.5 oz inside >> | current and heat were calculated with it |
| Stack-up | << JLC04161H-3313 >> | the impedance was calculated with it. If choosing it costs extra, stop and ask |
| Vias | << smallest 0.20 hole / 0.45 pad, tented >> | smallest size without extra charge |
| Solder mask | << green >> | green allows the narrowest bridge between pads; name the narrowest one: << part, mm >> |
| Surface | << prototype: lead-free HASL; series or fine pitch: ENIG >> | |
| Order number | << at the text JLCJLCJLCJLC / remove >> | |
| Stencil | << 0.10 or 0.12 mm, which side >> | << openings that must be smaller or left out >> |
| Assembly | << none, soldered by hand / by the factory >> | |

Remark for the factory (copy it): `<< slots, unusual holes, mask bridges, "as designed" where they might ask >>`

## 2. Parts to buy first
Stock on << date >>; look again on the day of the order (`parts.py bom`).

| Part | LCSC | In stock | Replacement with the same land pattern |
|---|---|---|---|
| << >> | << >> | << >> | << or "none: buy it first, with spares" >> |

## 3. Never replace by
<< for example: 22 uF 25 V not by the 16 V type, which loses most of its capacitance at 5 V; 0.1 % divider not by 1 % >>

## 4. Not fitted

| Part | Why | What happens if somebody fits it |
|---|---|---|
| << none >> | | |

## 5. Not on the board, but needed
<< cells with their maximum charge voltage and plug, cables with type A or B and length, screws, stand-offs, heat pad >>
