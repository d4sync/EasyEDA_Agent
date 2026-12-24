from sch_build import part, res, cap
# USB-C (sink only, 5.1k on CC), ESD, charger with power path, battery with reverse-polarity FET, 3.3 V LDO
PAGE = {'page': '01_Power', 'texts': [
    {'x': 60, 'y': 790, 'text': 'USB-C in: 5 V, sink. EN1 high from VBUS = 500 mA input limit even with an empty controller'},
    {'x': 60, 'y': 770, 'text': 'Charge current 890/5.6k = 0.16 A, pauses above about 50 C (TH1). Cell: 1S LiPo, 250 to 400 mAh, WITH its own protection board'},
    {'x': 60, 'y': 750, 'text': 'Q1: battery plugged in backwards = Q1 stays off. LDO 3.3 V / 600 mA, 2 uA quiescent'}],
  'parts': [
    part('J1', 'C165948', 180, 560, {'#A1B12': 'GND', '#B1A12': 'GND', '#A4B9': 'VBUS', '#B4A9': 'VBUS', '#A5': 'CC1', '#B5': 'CC2',
         '#A6': 'USB_DP', '#B6': 'USB_DP', '#A7': 'USB_DM', '#B7': 'USB_DM', '#A8': 'NC', '#B8': 'NC', '#1': 'GND', '#2': 'GND', '#3': 'GND', '#4': 'GND'}),
    res('R1', '5.1k', 100, 300, 'CC1', 'GND'), res('R2', '5.1k', 200, 300, 'CC2', 'GND'),
    part('U5', 'C2827654', 380, 330, {'#1': 'USB_DP', '#6': 'USB_DP', '#3': 'USB_DM', '#4': 'USB_DM', '#2': 'GND', '#5': 'VBUS'}),
    cap('C1', '1u50', 360, 600, 'VBUS'), res('R3', '100k', 440, 600, 'VBUS', 'CHG_EN1'),
    part('U2', 'C54313', 620, 580, {'#1': 'TS', '#2': 'VBAT', '#3': 'VBAT', '#4': 'GND', '#5': 'GND', '#6': 'CHG_EN1', '#7': 'PGOOD_N', '#8': 'GND',
         '#9': 'CHG_N', '#10': 'VSYS', '#11': 'VSYS', '#12': 'ILIM', '#13': 'VBUS', '#14': 'NC', '#15': 'NC', '#16': 'ISET', '#17': 'GND'}),
    res('R4', '3.3k', 560, 330, 'ILIM', 'GND'), res('R5', '5.6k', 640, 330, 'ISET', 'GND'), part('TH1', 'C13564', 740, 230, {'#1': 'GND', '#2': 'TS'}),
    cap('C2', '10u25', 820, 620, 'VSYS'), cap('C3', '10u25', 900, 620, 'VBAT'),
    part('J2', 'C53454634', 1050, 330, {'#1': 'BAT_IN', '#2': 'GND', '#3': 'GND', '#4': 'GND'}),
    part('Q1', 'C15127', 1050, 600, {'#1': 'GND', '#2': 'VBAT', '#3': 'BAT_IN'}),
    part('U3', 'C841192', 180, 140, {'#1': 'VSYS', '#2': 'GND', '#3': 'VSYS', '#4': 'NC', '#5': '3V3'}),
    cap('C4', '1u', 340, 140, 'VSYS'), cap('C5', '10u', 420, 140, '3V3'),
    part('D1', 'C2286', 820, 330, {'#1': '3V3', '#2': 'LED_K'}), res('R7', '1k', 910, 330, 'LED_K', 'CHG_N'),
]}
