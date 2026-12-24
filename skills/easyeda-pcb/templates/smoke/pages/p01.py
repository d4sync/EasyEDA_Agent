from sch_build import part, res, cap
PAGE = {'page': '01_Power', 'texts': [{'x': 60, 'y': 780, 'text': 'USB-C in, 3.3 V LDO, LED'}], 'parts': [
    part('J1', 'C165948', 200, 600, {'#A1B12': 'GND', '#B1A12': 'GND', '#A4B9': 'VBUS', '#B4A9': 'VBUS', '#A5': 'CC1', '#B5': 'CC2', '#A6': 'USB_DP', '#B6': 'USB_DP', '#A7': 'USB_DM', '#B7': 'USB_DM', '#A8': 'NC', '#B8': 'NC', '#1': 'GND', '#2': 'GND', '#3': 'GND', '#4': 'GND'}),
    part('U1', 'C435835', 500, 600, {'#1': 'GND', '#2': '3V3', '#3': 'VBUS', '#4': '3V3'}),
    part('U2', 'C7519', 380, 250, {'#1': 'USB_DM', '#2': 'GND', '#3': 'USB_DP', '#4': 'USB_DP', '#5': 'VBUS', '#6': 'USB_DM'}),
    cap('C1', '10u', 420, 500, 'VBUS'), cap('C2', '10u', 620, 500, '3V3'),
    res('R1', '5.1k', 300, 400, 'CC1', 'GND'), res('R2', '5.1k', 360, 400, 'CC2', 'GND'),
    res('R3', '1k', 700, 500, '3V3', 'LED_A'),
    part('D1', 'C2286', 780, 500, {'A': 'LED_A', 'K': 'GND'}),
    part('J2', 'C2691448', 900, 600, {'#1': '3V3', '#2': 'USB_DM', '#3': 'USB_DP', '#4': 'GND'}),
]}
