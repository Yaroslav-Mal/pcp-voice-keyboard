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
        m = re.match(r'^\s*(y_min|y_max)\s*:\s*(open|triggered)\b', line, re.I)
        if m:
            matches.append((m.group(1).lower(), m.group(2).lower()))
    if not matches:
        raise RuntimeError('В ответе M119 нет y_min или y_max. Движение запрещено.')
    return dict(matches)


def ask_max():
    while True:
        raw = input('Максимальный ход до остановки, мм (например 50): ').replace(',', '.')
        try:
            value = float(raw)
            if 0 < value <= 300:
                return value
        except ValueError:
            pass
        print('Введите число больше 0 и не больше 300.')


def main():
    ports = list(list_ports.comports())
    print('Доступные порты:')
    for p in ports:
        print(f'  {p.device}: {p.description}')
    name = input('COM-порт [COM10]: ').strip() or 'COM10'
    with serial.Serial(name, BAUD, timeout=0.2, write_timeout=2) as port:
        time.sleep(3)
        port.reset_input_buffer()
        command(port, 'M115')
        print('\nОтпустите концевик Y и нажмите Enter.')
        input()
        released = endstop(port)
        print('\nНажмите концевик Y рукой и держите нажатым. Нажмите Enter.')
        input()
        pressed = endstop(port)
        changed = [k for k in released if released[k] == 'open' and pressed.get(k) == 'triggered']
        if len(changed) != 1:
            raise RuntimeError('Проверка концевика не пройдена: нужна одна строка Y, меняющаяся с open на TRIGGERED.')
        key = changed[0]
        print('\nОтпустите концевик и нажмите Enter.')
        input()
        if endstop(port).get(key) != 'open':
            raise RuntimeError('Концевик не отпущен или нет его состояния.')
        print(f'Проверка пройдена: {key}.')
        print('Направление + или - зависит от подключения. При первом запуске будьте готовы выключить питание.')
        direction = input('В какую сторону двигать Z к концевику? Введите + или -: ').strip()
        if direction not in ('+', '-'):
            raise RuntimeError('Направление не выбрано.')
        max_mm = ask_max()
        print(f'Шаг: {STEP_MM} мм, скорость: {FEED_MM_MIN} мм/мин, предел: {max_mm:g} мм.')
        if input('Для запуска напишите ДА: ').strip().lower() != 'да':
            print('Запуск отменён.')
            return
        if endstop(port).get(key) != 'open':
            raise RuntimeError('Концевик уже нажат или его состояние неизвестно.')
        command(port, 'G91')
        travelled = 0.0
        while travelled + 1e-9 < max_mm:
            distance = min(STEP_MM, max_mm - travelled)
            signed = distance if direction == '+' else -distance
            command(port, f'G1 Z{signed:.4f} F{FEED_MM_MIN}')
            command(port, 'M400')
            travelled += distance
            state = endstop(port).get(key)
            if state is None:
                raise RuntimeError('Состояние концевика пропало. Остановлено.')
            if state == 'triggered':
                print(f'\nКонцевик {key} нажат. Движение остановлено. Командовано {travelled:.1f} мм.')
                return
        print(f'\nДостигнут предел {max_mm:g} мм, концевик не нажат. Движение остановлено.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nПрервано. Если движение продолжается — выключите питание.')
    except (serial.SerialException, OSError, RuntimeError, TimeoutError) as exc:
        print('\nОстановлено:', exc)
        print('Если движение продолжается или плата не отвечает — выключите питание.')
    input('\nНажмите Enter для выхода...')
