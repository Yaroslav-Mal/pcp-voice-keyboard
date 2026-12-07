import re
import time

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    print('Установите библиотеку: py -m pip install pyserial')
    raise SystemExit(1)

# Скорость порта, шаг и скорость движения можно изменить здесь.
BAUD = 115200
STEP_MM = 0.5
FEED_MM_MIN = 120
RESPONSE_TIMEOUT = 15


def command(port, gcode, timeout=RESPONSE_TIMEOUT):
    print('> ' + gcode)
    port.write((gcode + '\n').encode('ascii'))
    port.flush()
    deadline = time.monotonic() + timeout
    lines = []
    while time.monotonic() < deadline:
        raw = port.readline()
        if not raw:
            continue
        line = raw.decode('utf-8', errors='replace').strip()
        if not line:
            continue
        print('< ' + line)
        lines.append(line)
        low = line.lower()
        if low.startswith(('error', '!!', 'alarm', 'resend', 'rs ')) or 'unknown command' in low or 'home xyz first' in low:
            raise RuntimeError('Плата сообщила об ошибке: ' + line)
        if re.match(r'^ok(?:\s|$)', low):
            return lines
    raise TimeoutError('Нет подтверждения платы для ' + gcode)


def endstop(port):
    lines = command(port, 'M119')
    matches = []
    for line in lines:
        m = re.match(r'^\s*(x_min|x_max)\s*:\s*(open|triggered)\b', line, re.I)
        if m:
            matches.append((m.group(1).lower(), m.group(2).lower()))
    if not matches:
        raise RuntimeError('В ответе M119 нет x_min или x_max. Движение запрещено.')
    return dict(matches)


# Если до концевика больше 100 мм, измените это значение.
MAX_HOD_MM = 100.0
PORT = 'COM7'
KONCEVIK = 'x_min'


def main():
    print(f'Подключение к {PORT}, скорость {BAUD}...')
    with serial.Serial(PORT, BAUD, timeout=0.2, write_timeout=2) as port:
        time.sleep(3)
        port.reset_input_buffer()
        command(port, 'M115')
        state = endstop(port).get(KONCEVIK)
        if state is None:
            raise RuntimeError(f'В ответе M119 нет {KONCEVIK}. Движение запрещено.')
        if state == 'triggered':
            print('Концевик уже нажат. Движение не запущено.')
            return
        command(port, 'G91')
        travelled = 0.0
        print(f'Движение X в плюс; предел {MAX_HOD_MM:g} мм.')
        while travelled + 1e-9 < MAX_HOD_MM:
            distance = min(STEP_MM, MAX_HOD_MM - travelled)
            command(port, f'G1 X{distance:.4f} F{FEED_MM_MIN}')
            command(port, 'M400')
            travelled += distance
            state = endstop(port).get(KONCEVIK)
            if state is None:
                raise RuntimeError('Состояние концевика пропало. Остановлено.')
            if state == 'triggered':
                print(f'\nКонцевик {KONCEVIK} нажат. Движение остановлено. Командовано {travelled:.1f} мм.')
                return
        print(f'\nДостигнут предел {MAX_HOD_MM:g} мм, концевик не нажат. Движение остановлено.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nПрервано. Если движение продолжается — выключите питание.')
    except (serial.SerialException, OSError, RuntimeError, TimeoutError) as exc:
        print('\nОстановлено:', exc)
        print('Если движение продолжается или плата не отвечает — выключите питание.')
    input('\nНажмите Enter для выхода...')
