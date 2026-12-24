# First power-up

Do it in this order. Each step has to pass before the next one. Never measured values are marked (*).

## 0. What can destroy the board
1.

## 1. Tools
Supply with current limit, multimeter, magnifier; for each step the load resistor it needs.

## 2. Before any power
Look at every chip under the magnifier: pin 1, bridges. Resistance from each rail to GND, both directions:

| Rail | Point (x, y) | Expected |
|---|---|---|

## 3. First power: current limit 100 mA
| Step | Do | Measure at (x, y) | Good | Stop if |
|---|---|---|---|---|

## 4. Load, step by step
25 %, 50 %, 100 % for ten minutes each. Finger test is not a measurement: note the temperature.

## 5. Functions
One line per interface: what to connect, what to send, what to see.

## 6. Limits
Continuous current, temperature, what this board must not be connected to.

(Check the points of this file with `fab.py points docs/bringup.md`.)
