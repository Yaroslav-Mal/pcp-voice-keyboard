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
        m = re.match(r'^\s*([xy]_min|[xy]_max)\s*:\s*(open|triggered)\b', line, re.I)
        if m:
            matches.append((m.group(1).lower(), m.group(2).lower()))
    if not matches:
        raise RuntimeError('В ответе M119 нет концевиков X или Y. Движение запрещено.')
    return dict(matches)


# Максимальный командованный ход каждой оси в миллиметрах.
MAX_HOD_MM = 100.0
PORT = 'COM7'


def move_to_endstop(port, axis, switch, direction):
    state = endstop(port).get(switch)
    if state is None:
        raise RuntimeError(f'В ответе M119 нет {switch}. Движение запрещено.')
    if state == 'triggered':
        print(f'Концевик {switch} уже нажат; мотор {axis} не запускается.')
        return
    travelled = 0.0
    print(f'Движение {axis} в сторону {direction:+d} к {switch}; предел {MAX_HOD_MM:g} мм.')
    while travelled + 1e-9 < MAX_HOD_MM:
        distance = min(STEP_MM, MAX_HOD_MM - travelled)
        command(port, f'G1 {axis}{direction * distance:.4f} F{FEED_MM_MIN}')
        command(port, 'M400')
        travelled += distance
        state = endstop(port).get(switch)
        if state is None:
            raise RuntimeError(f'Состояние {switch} пропало. Остановлено.')
        if state == 'triggered':
            print(f'Концевик {switch} нажат; {axis} остановлен. Командовано {travelled:.1f} мм.')
            return
    raise RuntimeError(f'{axis}: достигнут предел {MAX_HOD_MM:g} мм, а {switch} не нажат. Дальнейшие движения отменены.')


def main():
    print(f'Подключение к {PORT}, скорость {BAUD}...')
    with serial.Serial(PORT, BAUD, timeout=0.2, write_timeout=2) as port:
        time.sleep(3)
        port.reset_input_buffer()
        command(port, 'M115')
        # Проверить наличие обоих концевиков до начала движения.
        states = endstop(port)
        for key in ('x_min', 'y_min'):
            if key not in states:
                raise RuntimeError(f'В ответе M119 нет {key}. Движение запрещено.')
        response = command(port, 'M211')
        text = ' '.join(response).lower()
        if re.search(r'soft endstops:\s*on\b', text):
            limits_were_on = True
        elif re.search(r'soft endstops:\s*off\b', text):
            limits_were_on = False
        else:
            raise RuntimeError('Не удалось определить состояние программных ограничений M211.')
        try:
            if limits_were_on:
                command(port, 'M211 S0')
            command(port, 'G91')
            move_to_endstop(port, 'X', 'x_min', -1)
            move_to_endstop(port, 'Z', 'y_min', +1)
            print('Оба концевика достигнуты.')
        finally:
            if limits_were_on:
                try:
                    command(port, 'M211 S1')
                    print('Программные ограничения восстановлены.')
                except Exception as exc:
                    print('Не удалось восстановить ограничения M211 S1:', exc)



if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nПрервано. Если движение продолжается — выключите питание.')
    except (serial.SerialException, OSError, RuntimeError, TimeoutError) as exc:
        print('\nОстановлено:', exc)
        print('Если движение продолжается или плата не отвечает — выключите питание.')
    input('\nНажмите Enter для выхода...')
