import argparse
import math
import re
import time

try:
    import serial
except ImportError:
    print('Установи pySerial: py -m pip install pyserial')
    raise SystemExit(1)

PORT = 'COM7'
BAUD = 115200
RESPONSE_TIMEOUT = 15

# Единицы прошивки: пока ось не откалибрована, её физический ход может отличаться.
HOME_SEGMENT = 0.10
HOME_LOOKAHEAD = 0.30
HOME_STALL_TIMEOUT = 2.0
HOME_SEARCH = 10.0
HOME_BACKOFF = 2.0
HOME_SLOW_FEED = 60
TEST_DISTANCE = 5.0

# Физические координаты механизма, в миллиметрах от концевиков.
WORK_LIMIT_MM = (400.0, 300.0)
TARGET_MM = (200.0, 150.0)
# Ось механизма, выход платы, вход концевика, знак к концевику,
# скорость подхода и выезда (в единицах прошивки за минуту).
AXES = (
    ('X', 'X', 'x_min', -1, 180, 600),
    ('Y', 'Z', 'y_min', +1, 120, 480),
)


def command(port, gcode, timeout=RESPONSE_TIMEOUT, quiet=False):
    if not quiet:
        print('> ' + gcode)
    port.write((gcode + '\n').encode('ascii'))
    deadline = time.monotonic() + timeout
    lines = []
    while time.monotonic() < deadline:
        line = port.readline().decode('utf-8', errors='replace').strip()
        if not line:
            continue
        lines.append(line)
        low = line.lower()
        if ('error' in low or low.startswith(('!!', 'alarm', 'resend', 'rs '))
                or 'unknown command' in low or 'home xyz first' in low):
            raise RuntimeError(f'{gcode}: {line}')
        if re.match(r'^ok(?:\s|$)', low):
            return lines
        if not quiet:
            print('< ' + line)
    raise TimeoutError(f'Плата не подтвердила {gcode}')


def switch_states(port, timeout=RESPONSE_TIMEOUT):
    states = {}
    for line in command(port, 'M119', timeout=timeout, quiet=True):
        match = re.fullmatch(r'([xy]_(?:min|max))\s*:\s*(open|triggered)', line, re.I)
        if match:
            name, state = match.groups()
            states[name.lower()] = state.lower()
    for name in ('x_min', 'y_min'):
        if name not in states:
            raise RuntimeError(f'Плата не вернула состояние {name}.')
    return states


def is_pressed(port, switch):
    return switch_states(port)[switch] == 'triggered'


def move(port, motor, delta, feed, quiet=False):
    if delta == 0:
        return
    command(port, f'G1 {motor}{delta:.5f} F{feed}', quiet=quiet)
    command(port, 'M400', timeout=abs(delta) / feed * 60 + 15, quiet=True)


def home_step_scales(port):
    for line in command(port, 'M503', quiet=True):
        settings = re.search(r'\bM92\s+(.+)', line)
        if settings:
            scales = dict(re.findall(r'([XZ])\s*([0-9]+(?:\.[0-9]+)?)', settings[1]))
            if scales.keys() >= {'X', 'Z'}:
                result = {axis: float(value) for axis, value in scales.items()}
                if all(value * HOME_SEGMENT >= 6 for value in result.values()):
                    return result
    raise RuntimeError('Не удалось прочитать совместимые шаги на единицу X и Z из M503.')


def step_count(port, motor):
    # В M114 перед Count стоят заданные координаты. После Count идут шаги моторов.
    for line in command(port, 'M114', timeout=0.5, quiet=True):
        _, separator, counts = line.partition('Count')
        if separator:
            match = re.search(rf'\b{motor}:\s*(-?\d+)\b', counts)
            if match:
                return int(match[1])
    raise RuntimeError(f'В M114 нет счётчика шагов мотора {motor}.')


def seek_switch(port, motor, switch, sign, feed, search, steps_per_unit):
    if is_pressed(port, switch):
        return
    start = step_count(port, motor)
    sent = 0.0
    last_count = start
    last_progress = time.monotonic()

    while True:
        count = step_count(port, motor)
        travelled = (count - start) * sign
        if switch_states(port, timeout=0.5)[switch] == 'triggered':
            command(port, 'M410', timeout=2)
            command(port, 'M400', timeout=2, quiet=True)
            if not is_pressed(port, switch):
                raise RuntimeError(f'{switch} отпустился после остановки. Проверь его крепление.')
            return

        if count != last_count:
            last_count = count
            last_progress = time.monotonic()
        if travelled < 0:
            raise RuntimeError(f'Счётчик мотора {motor} меняется в обратную сторону.')

        remaining = round(search - sent, 5)
        if remaining <= 0 and travelled >= round(search * steps_per_unit) - 1:
            raise RuntimeError(f'{switch} не сработал за {search:g} единиц. Проверь вход и положение каретки.')
        if time.monotonic() - last_progress > HOME_STALL_TIMEOUT:
            raise RuntimeError(f'Мотор {motor}: счётчик шагов перестал меняться до срабатывания {switch}.')

        segment = min(HOME_SEGMENT, remaining)
        # Плата сама соединяет сегменты. Без новых команд она закончит только
        # небольшой остаток в очереди, даже если ноутбук перестанет отвечать.
        max_queued_steps = int(HOME_LOOKAHEAD * steps_per_unit)
        next_end = round((sent + segment) * steps_per_unit)
        if segment > 0 and next_end - travelled <= max_queued_steps:
            command(port, f'G1 {motor}{sign * segment:.5f} F{feed}', timeout=0.5, quiet=True)
            sent = round(sent + segment, 5)
        else:
            time.sleep(0.005)


def home_axis(port, axis, steps_per_unit):
    label, motor, switch, sign, feed, _ = axis
    print(f'{label}: поиск {switch} мотором {motor} в направлении {sign:+d}.')
    seek_switch(port, motor, switch, sign, feed, HOME_SEARCH, steps_per_unit)
    move(port, motor, -sign * HOME_BACKOFF, HOME_SLOW_FEED)
    if is_pressed(port, switch):
        raise RuntimeError(f'{switch} не отпустился при отходе. Проверь концевик и направление.')
    seek_switch(port, motor, switch, sign, HOME_SLOW_FEED,
                HOME_BACKOFF + HOME_SEGMENT, steps_per_unit)
    print(f'{label}: концевик отпустился и повторно сработал.')


def work_move(port, axis, units, test):
    label, motor, switch, sign, _, feed = axis
    if not is_pressed(port, switch):
        raise RuntimeError(f'{switch} отпущен до выезда. Повтори поиск нуля.')
    release = min(HOME_BACKOFF, units)
    move(port, motor, -sign * release, HOME_SLOW_FEED)
    if is_pressed(port, switch):
        raise RuntimeError(f'{switch} не отпустился после выезда. Длинный ход отменён.')
    move(port, motor, -sign * (units - release), HOME_SLOW_FEED if test else feed)
    print(f'{label}: отъезд на {units:.3f} единиц платы.')


def soft_limits_enabled(port, gcode='M211'):
    response = ' '.join(command(port, gcode))
    match = re.search(r'Soft endstops:\s*(ON|OFF)\b', response, re.I)
    if not match:
        raise RuntimeError('Не удалось прочитать состояние программных ограничений M211.')
    return match.group(1).upper() == 'ON'


def read_distances():
    parser = argparse.ArgumentParser(description='Поиск нуля и выезд по X и Y механизма.')
    parser.add_argument('--x-test-mm', type=float, help='Фактический ход X в мм при пробном выезде.')
    parser.add_argument('--y-test-mm', type=float, help='Фактический ход Y в мм при пробном выезде.')
    parser.add_argument('--y-safe-cm', type=float, help='Измеренный свободный ход Y от нуля, с запасом до упора, в см.')
    args = parser.parse_args()
    values = (args.x_test_mm, args.y_test_mm, args.y_safe_cm)
    if all(value is None for value in values):
        return (TEST_DISTANCE, TEST_DISTANCE), True
    if any(value is None or not math.isfinite(value) or value <= 0 for value in values):
        parser.error('Укажи три положительных числа: --x-test-mm, --y-test-mm, --y-safe-cm.')

    safe_y_mm = min(WORK_LIMIT_MM[1], args.y_safe_cm * 10)
    if not (0 < TARGET_MM[0] <= WORK_LIMIT_MM[0] and 0 < TARGET_MM[1] <= safe_y_mm):
        parser.error(f'Точка 20 × 15 см выходит за доступный ход Y ({safe_y_mm / 10:g} см).')

    distances = tuple(target * TEST_DISTANCE / measured
                      for target, measured in zip(TARGET_MM, values[:2]))
    if any(not math.isfinite(distance) or distance < HOME_SEGMENT for distance in distances):
        parser.error('По этим замерам нельзя рассчитать ход. Проверь единицы измерения.')
    return distances, False


def main():
    distances, test = read_distances()
    if test:
        print('Пробный выезд: по 5 единиц платы от концевиков.')
    else:
        print('Выезд к рабочей точке X = 20 см, Y = 15 см.')
    print('Перед запуском обе оси должны стоять рядом со своими концевиками.')

    with serial.Serial(PORT, BAUD, timeout=0.2, write_timeout=2) as port:
        time.sleep(3)
        port.reset_input_buffer()
        command(port, 'M115')
        switch_states(port)
        command(port, 'M400', quiet=True)
        command(port, 'M410', quiet=True)
        scales = home_step_scales(port)
        limits_were_on = soft_limits_enabled(port)
        try:
            if limits_were_on and soft_limits_enabled(port, 'M211 S0'):
                raise RuntimeError('Прошивка не отключила штатные координатные ограничения.')
            command(port, 'G21')
            command(port, 'G91')
            for axis in AXES:
                home_axis(port, axis, scales[axis[1]])
            for axis, distance in zip(AXES, distances):
                work_move(port, axis, distance, test)
        finally:
            # Пытаемся вернуть штатные ограничения и при ошибке движения.
            try:
                if limits_were_on and not soft_limits_enabled(port, 'M211 S1'):
                    raise RuntimeError('Не удалось восстановить программные ограничения.')
            finally:
                command(port, 'G90')

    if test:
        print('Замерь линейкой фактический ход каждой оси от концевика и свободный ход Y до упора.')
    else:
        print('Команды перемещения к точке 20 × 15 см выполнены.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nВыполнение прервано.')
        raise SystemExit(130)
    except (OSError, RuntimeError) as exc:
        print(f'\nПрограмма остановлена. {exc}')
        raise SystemExit(1)
