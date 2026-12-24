from sch_build import part, res, cap
G = {'#%d' % n: 'GND' for n in (1, 2, 11, 14, *range(36, 54))}
NC = {'#%d' % n: 'NC' for n in (4, 7, 21, 32, 33, 34, 35)}
PAGE = {'page': '02_MCU', 'texts': [
    {'x': 60, 'y': 790, 'text': 'ESP32-C6-MINI-1. Wake from deep sleep: IO2 (button 1) and IO4 (motion). Button 2 = IO9 = BOOT: hold it and tap RESET for download mode'},
    {'x': 60, 'y': 770, 'text': 'IO8 pulled up (strap). IO15 floats: only read when JTAG eFuses are burnt. USB: IO12 = D-, IO13 = D+'}],
  'parts': [
    part('U1', 'C5736265', 560, 500, {**G, **NC, '#3': '3V3', '#8': 'EN', '#5': 'BTN1', '#6': 'VBAT_ADC', '#9': 'IMU_INT', '#10': 'LCD_BL', '#12': 'LCD_CS', '#13': 'LCD_SCK_M',
         '#15': 'LCD_DC', '#16': 'LCD_SDA_M', '#17': 'USB_DM', '#18': 'USB_DP', '#19': 'LCD_TE', '#20': 'NC', '#22': 'IO8', '#23': 'BTN2', '#24': 'LCD_RST', '#25': 'I2C_SCL',
         '#26': 'I2C_SDA', '#27': 'MOTOR', '#28': 'PGOOD_N', '#29': 'CHG_N', '#30': 'UART_RX', '#31': 'UART_TX'}, stub=70),
    cap('C6', '22u25', 100, 640, '3V3'), cap('C7', '100n', 180, 640, '3V3'),
    res('R8', '10k', 100, 440, '3V3', 'EN'), cap('C8', '1u', 180, 440, 'EN'), part('SW3', 'C231329', 100, 260, {'#1': 'EN', '#2': 'GND'}),
    part('SW1', 'C388883', 950, 640, {'#1': 'BTN1', '#2': 'GND', "#1`": 'BTN1', "#2`": 'GND'}),
    res('R9', '100k', 1070, 640, '3V3', 'BTN1'), cap('C9', '100n', 1130, 640, 'BTN1'),
    part('SW2', 'C388883', 950, 400, {'#1': 'BTN2', '#2': 'GND', "#1`": 'BTN2', "#2`": 'GND'}),
    res('R10', '10k', 1070, 400, '3V3', 'BTN2'), cap('C10', '100n', 1130, 400, 'BTN2'),
    res('R11', '10k', 260, 640, '3V3', 'IO8'),
    res('R12', '1M', 260, 440, 'VBAT', 'VBAT_ADC'), res('R13', '1M', 330, 440, 'VBAT_ADC', 'GND'), cap('C11', '100n', 400, 440, 'VBAT_ADC'),
]}
