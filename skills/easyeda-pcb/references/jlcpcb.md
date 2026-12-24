# JLCPCB without extra charge

Read from the capability and quote pages in December 2026. Prices and limits change: check https://jlcpcb.com/capabilities/pcb-capabilities and the quote page before an order, and update this page.

| | 2 layers | 4 layers |
|---|---|---|
| Track and gap, smallest | 0.10 / 0.10 mm | 0.09 / 0.09 mm |
| Track and gap, planned | 0.15 / 0.15 | 0.15 / 0.15, locally 0.10 |
| Via that costs nothing extra | 0.30 hole, 0.60 pad (0.50 possible) | 0.20 hole with a pad of at least 0.45 |
| Costs extra | holes under 0.30 | 0.20/0.25 holes with smaller pads, 0.15 holes |
| Copper to a routed edge | 0.30 mm | 0.30 mm |
| Usual stack-up | 1.6 mm, FR4 1.5 mm | JLC04161H-3313 (0.0994 mm to the plane), or 7628 (0.21 mm) |

Extra on every board: filled or capped vias in pads, blind or buried vias, castellated or plated edges, edge connectors with bevel, more than the standard colours, impedance control as an ordered option (the stack-up itself is free), size above 100 × 100 mm, thickness and copper weight outside the standard.

- Order the stack-up by name, otherwise the factory may pick another one and the impedance is different.
- `board_check.py` counts vias by size and marks the ones that cost extra. `dfm.py` measures the smallest gaps in the Gerber files.
- Slots shorter than twice their width, holes without plating that carry copper, bridges of mask under 0.10 mm: say "as designed" in the remark, or the order waits for an answer. Green mask keeps the narrowest bridges.
- Text on the silkscreen: 1.0 mm high with 0.15 mm lines is the safe minimum. Designators may be smaller on a prototype, warnings never.
- For sale: board material with UL mark (flame class V-0), surface ENIG for fine pitch and storage. Ask the maker of delicate parts whether gold is allowed.
- `docs/ordering.md` (template) holds all choices of the order page, so that nobody has to guess them.
- Assembly: "basic" parts have no loading fee, each "extended" part has one. Compare pin 1 and rotation of every chip in the preview, the preview is wrong for some footprints.
- Put `JLCJLCJLCJLC` on the silkscreen where the order number may stand, or order without the number.
- Uploading, ordering and paying is done by the owner. Ask before you open an order page.
