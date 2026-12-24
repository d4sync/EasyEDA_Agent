# What the hardware expects from the firmware

The board must be safe with an empty controller; this list holds what is only safe or only works when the firmware keeps to it. Values are calculated from the datasheets. Every rule names the reason, otherwise somebody will "simplify" it.

## 1. Pins in the first milliseconds
| Pin | Net | Level from the hardware at reset | First thing the firmware does | Never |
|---|---|---|---|---|
| << >> | << >> | << >> | << >> | << for example: used as UART by the core before setup() runs, although a power switch hangs on it >> |

Look up what the framework does **before** your code: default serial pins, boot messages, USB start, watchdog.

## 2. Start-up order
1. << measure the supplies, then switch loads on, one after the other >>

## 3. Settings of chips, written again after each reset or watchdog of the chip
| Chip | Register | Value | Why | What happens with the default |
|---|---|---|---|---|

## 4. Limits the firmware watches
| What | Limit | Action | Back on at | What catches it if the firmware hangs |
|---|---|---|---|---|

The last column must not be empty for anything that can burn. Charging outside the temperature window is stopped by the hardware, not by the firmware.

## 5. Battery
- Empty: at << V >> save and go to the lowest state (ship mode), not to sleep: sleep empties a cell in weeks, ship mode in many months.
- Deeply discharged: do not refuse to charge below a voltage for ever. Allow the charger's own pre-charge with a time limit, otherwise a cell that was left in a drawer never comes back.
- Storage: wake up now and then only if the clock really runs in the chosen sleep mode.

## 6. Faults to report to the user
<< which signals exist, what they mean, what the user shall do >>

## 7. Toolchain
<< framework, version, board package, how to flash an empty board >>
