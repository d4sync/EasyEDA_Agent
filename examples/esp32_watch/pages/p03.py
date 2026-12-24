from sch_build import part, res, cap
PAGE = {'page': '03_Display_Motion', 'texts': [
    {'x': 60, 'y': 790, 'text': 'Display: ER-TFT013-1, 1.3 inch 240x240 IPS, ST7789, 24 pin 0.5 mm. Folded behind the board its contacts face up and pin 1 lies left = pin 1 of J3'},
    {'x': 60, 'y': 770, 'text': 'IM = high: 4-wire SPI. DB0-7 to GND, RD high. Backlight 12 ohm: 25 mA typical, 39 mA highest'},
    {'x': 60, 'y': 750, 'text': 'Motion: LSM6DS3TR-C, I2C address 0x6A. Motor: 3 V coin motor (up to 100 mA), wires on pads M+ (3V3) and M- (MOT_N)'}],
  'parts': [
    part('J3', 'C262643', 240, 420, {'#1': '3V3', '#2': 'LED_BLK', '#3': 'GND', '#4': '3V3', '#5': '3V3', '#6': '3V3', '#7': 'LCD_RST', '#8': 'LCD_CS', '#9': 'LCD_SCK', '#10': 'LCD_DC',
         '#11': '3V3', '#12': 'LCD_SDA', **{'#%d' % n: 'GND' for n in range(13, 21)}, '#21': 'LCD_TE', '#22': 'NC', '#23': 'GND', '#24': 'GND', '#25': 'GND', '#26': 'GND'}),
    res('R14', '33R', 440, 640, 'LCD_SCK_M', 'LCD_SCK'), res('R15', '33R', 520, 640, 'LCD_SDA_M', 'LCD_SDA'), cap('C12', '1u', 600, 640, '3V3'),
    res('R16', '12R', 480, 430, 'LED_BLK', 'BL_D'), part('Q3', 'C20917', 600, 430, {'#1': 'LCD_BL', '#2': 'GND', '#3': 'BL_D'}), res('R17', '100k', 480, 280, 'LCD_BL', 'GND'),
    part('U4', 'C967633', 860, 580, {'#1': 'GND', '#2': 'GND', '#3': 'GND', '#4': 'IMU_INT', '#5': '3V3', '#6': 'GND', '#7': 'GND', '#8': '3V3', '#9': 'NC', '#10': 'NC', '#11': 'NC', '#12': '3V3', '#13': 'I2C_SCL', '#14': 'I2C_SDA'}),
    cap('C13', '100n', 1040, 640, '3V3'), cap('C14', '100n', 1110, 640, '3V3'), res('R18', '4.7k', 1040, 480, '3V3', 'I2C_SDA'), res('R19', '4.7k', 1110, 480, '3V3', 'I2C_SCL'),
    part('Q2', 'C20917', 860, 320, {'#1': 'MOTOR', '#2': 'GND', '#3': 'MOT_N'}), part('D2', 'C191023', 980, 320, {'#1': '3V3', '#2': 'MOT_N'}), res('R20', '100k', 760, 320, 'MOTOR', 'GND'),
]}
