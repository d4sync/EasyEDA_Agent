# First power-up

Do it in this order. Each step has to pass before the next one. Nothing in this file has been measured yet; write the measured values beside the expected ones.
A technician who does not know the board must be able to follow it: every point with its coordinates (front view, mm, x to the right, y down), every part with its designator and place on `assembly.pdf`.

## 0. What can destroy the board
1. << the wrong plug, a part that must not be fitted, a supply left on while soldering, a wrong setting >>

**Before every soldering step: disconnect all supplies and cells, and wait until the rails are below 0.5 V.**

## 1. Tools
Supply with current limit, multimeter, magnifier, load resistors: << value and watts for each step >>. For each cell connection a fuse or a supply with current limit instead of the real cell until step 5 has passed.

## 2. Soldering order
| Group | Parts | Fit after |
|---|---|---|
| << 1: input and regulators >> | << designators >> | - |

Not fitted: << none, or designators and why >>. Hand soldering of capacitors: heat both ends slowly, no force on the board near them, they crack.

## 3. Before any power
Look at every chip under the magnifier: pin 1, bridges, above all between << the neighbouring pins that would be fatal >>. Resistance from each rail to GND, both directions:

| Rail | Point (x, y) | Expected |
|---|---|---|
| << >> | << >> | << >> |

## 4. First power: current limit 100 mA
| Step | Do | Measure at (x, y) | Good | Stop if |
|---|---|---|---|---|
| << 4.1 >> | << >> | << >> | << >> | << >> |

## 5. Protection, on every board that leaves the house
Test each one with a supply, not with a real cell or an expensive load: over-voltage cut-off, short circuit, reverse polarity, under-voltage, charging stops when the temperature sensor says hot, cold or missing.

| Protection | How to provoke it | Must act at | Comes back at |
|---|---|---|---|
| << >> | << >> | << >> | << >> |

## 6. Load, step by step
25 %, 50 %, 100 % for ten minutes each, then the largest load step while an oscilloscope watches the rail. A finger test is not a measurement: note the temperature of << hottest parts from the simulation >>.

## 7. Functions
One line per interface: what to connect, what to send, what to see.

## 8. ESD and radio check at home
<< contact points a user can touch; how to notice an upset. A real test needs a lab >>

## 9. Limits
Continuous current, temperature, what this board must not be connected to.

(Check the points of this file with `fab.py points docs/bringup.md`.)
