import re
import time

try:
    import serial
except ImportError:
    print('Установите библиотеку: py -m pip install pyserial')
    raise SystemExit(1)

# ─── Связь ───
PORT = 'COM7'
BAUD = 115200
RESPONSE_TIMEOUT = 30

# ─── Оси (оба мотора на своих драйверах, останов в прошивке) ───
AXES = ('X', 'Y')
SWITCH = {'X': 'x_min', 'Y': 'y_min'}
TO_SWITCH = {'X': -1, 'Y': -1}            # прошивка проверяет *_min при движении в минус
HOME_LIMIT_MM = {'X': 420.0, 'Y': 320.0}  # для первого запуска Y поставьте 30–50

# ─── Скорости и пути homing ───
HW_FAST_FEED = 3000          # быстрый поиск, 50 мм/с
HW_FINE_FEED = 300           # финальный подъезд, 5 мм/с
HW_BACKOFF_MM = 3.0          # отъезд до отпускания
HW_APPROACH_MM = 6.0         # макс. длина финального подъезда

# ─── Проверка направления перед homing ───
CHECK_DIRECTION = True       # после первого успешного запуска можно поставить False
CHECK_MM = 5.0
CHECK_FEED = 600             # 10 мм/с

# ─── Перемещение к цели ───
TRAVEL_FEED_MM_MIN = 9000    # 150 мм/с
RELEASE_MM = 3.0
X_LIMIT_MM = 400.0
Y_LIMIT_MM = 300.0
TARGET_X_MM = 200.0
TARGET_Y_MM = 150.0

ENDSTOP_RE = re.compile(
    r'^\s*([xyz]_(?:min|max))\s*:\s*(open|triggered)\b', re.I)


# ───────────────────────── Связь с платой ─────────────────────────

def is_error(low):
    return (low.startswith(('error', '!!', 'alarm', 'resend', 'rs '))
            or 'unknown command' in low or 'home xyz first' in low)


def batch(port, cmds, timeout=RESPONSE_TIMEOUT, quiet=False):
    """Отправить несколько команд одним пакетом и дождаться всех 'ok'."""
    if not quiet:
        for g in cmds:
            print('> ' + g)
    port.write(''.join(g + '\n' for g in cmds).encode('ascii'))
    port.flush()
    need, got, lines = len(cmds), 0, []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        raw = port.readline()
        if not raw:
            continue
        line = raw.decode('utf-8', errors='replace').strip()
        if not line:
            continue
        if not quiet:
            print('< ' + line)
        lines.append(line)
        low = line.lower()
        if is_error(low):
            raise RuntimeError('Плата сообщила об ошибке: ' + line)
        if re.match(r'^ok(?:\s|$)', low):
            got += 1
            if got >= need:
                return lines
    raise TimeoutError('Нет подтверждения платы для ' + ' | '.join(cmds))


def command(port, gcode, timeout=RESPONSE_TIMEOUT, quiet=False):
    return batch(port, [gcode], timeout, quiet)


def endstop(port, quiet=False):
    res = {}
    for line in command(port, 'M119', timeout=5, quiet=quiet):
        m = ENDSTOP_RE.match(line)
        if m:
            res[m.group(1).lower()] = m.group(2).lower()
    if not res:
        raise RuntimeError('В ответе M119 нет концевиков. Движение запрещено.')
    return res


def get_state(port, switch, quiet=False):
    state = endstop(port, quiet=quiet).get(switch)
    if state is None:
        raise RuntimeError(f'В ответе M119 нет {switch}. Остановлено.')
    return state


def move_time(dist, feed):
    return abs(dist) / feed * 60 + 10


def jog(port, axis, dist, feed, timeout=None):
    if timeout is None:
        timeout = move_time(dist, feed)
    batch(port, [f'G1 {axis}{dist:.4f} F{feed}', 'M400'], timeout=timeout)


def hw_move(port, axis, switch, dist, feed, expect):
    """G1 + M400. При включённом M120 прошивка сама обрывает движение
    к концевику. Возвращает True, если итоговое состояние == expect."""
    jog(port, axis, dist, feed)
    return get_state(port, switch) == expect


# ───────────────────────── Проверка направления ─────────────────────────

def check_direction(port, axis):
    """Короткий пробный ход к концевику, подтверждает оператор."""
    sw, d = SWITCH[axis], TO_SWITCH[axis]
    if get_state(port, sw) == 'triggered':
        print(f'{sw} уже нажат — проверка направления {axis} пропущена.')
        return
    print(f'\nПроверка направления {axis}: ход {d * CHECK_MM:+.0f} мм '
          f'(должен ехать К концевику {sw}).')
    jog(port, axis, d * CHECK_MM, CHECK_FEED)
    ans = input(f'Каретка {axis} поехала К концевику? (y/n): ').strip().lower()
    if ans != 'y':
        jog(port, axis, -d * CHECK_MM, CHECK_FEED)   # вернуть на место
        raise RuntimeError(
            f'Ось {axis} едет не к концевику. Переверните разъём мотора '
            f'или включите INVERT_{axis}_DIR в прошивке. Знак в TO_SWITCH '
            f'менять нельзя: прошивка проверяет {sw} только при движении '
            f'в минус.')


# ───────────────────────── Homing ─────────────────────────

def home_axis(port, axis):
    sw, d = SWITCH[axis], TO_SWITCH[axis]

    if get_state(port, sw) == 'triggered':
        print(f'[1/3] {sw} уже нажат — быстрый поиск пропущен')
    else:
        print(f'[1/3] Быстрый поиск {axis} → {sw}, F{HW_FAST_FEED}')
        if not hw_move(port, axis, sw, d * HOME_LIMIT_MM[axis],
                       HW_FAST_FEED, 'triggered'):
            raise RuntimeError(
                f'{axis}: проехали {HOME_LIMIT_MM[axis]:g} мм, {sw} не нажат. '
                f'Проверьте провод концевика и направление мотора.')

    print(f'[2/3] Отъезд {axis} на {HW_BACKOFF_MM:g} мм')
    if not hw_move(port, axis, sw, -d * HW_BACKOFF_MM, HW_FINE_FEED, 'open'):
        raise RuntimeError(f'{sw} не отпустился после отъезда.')

    print(f'[3/3] Точный подъезд {axis} → {sw}, F{HW_FINE_FEED}')
    if not hw_move(port, axis, sw, d * HW_APPROACH_MM, HW_FINE_FEED,
                   'triggered'):
        raise RuntimeError(f'{sw} не сработал при точном подъезде.')
    command(port, f'G92 {axis}0')
    print(f'  Ноль {axis} установлен (G92 {axis}0)')


# ───────────────────────── Движение к цели ─────────────────────────

def move_away_to_target(port, axis, distance):
    sw, d = SWITCH[axis], -TO_SWITCH[axis]
    print(f'Отъезд {axis} от {sw} на {distance:g} мм '
          f'(F{TRAVEL_FEED_MM_MIN} = {TRAVEL_FEED_MM_MIN / 60:.0f} мм/с)')
    jog(port, axis, d * RELEASE_MM, TRAVEL_FEED_MM_MIN, timeout=30)
    if get_state(port, sw) != 'open':
        raise RuntimeError(f'{sw} не отпустился после отъезда.')
    remaining = distance - RELEASE_MM
    if remaining > 0:
        jog(port, axis, d * remaining, TRAVEL_FEED_MM_MIN,
            timeout=move_time(remaining, TRAVEL_FEED_MM_MIN) + 20)
    print(f'{axis}: доехал на {distance:g} мм от нуля.')


# ───────────────────────── main ─────────────────────────

def main():
    if not (0 <= TARGET_X_MM <= X_LIMIT_MM and 0 <= TARGET_Y_MM <= Y_LIMIT_MM):
        raise RuntimeError('Заданная точка выходит за пределы рабочей области.')
    if TARGET_X_MM < RELEASE_MM * 2 or TARGET_Y_MM < RELEASE_MM * 2:
        raise RuntimeError(f'Цель должна быть ≥ {RELEASE_MM * 2:g} мм.')

    print(f'Подключение к {PORT}, скорость {BAUD}...')
    with serial.Serial(PORT, BAUD, timeout=0.1, write_timeout=2) as port:
        time.sleep(3)
        port.reset_input_buffer()
        command(port, 'M115')

        states = endstop(port)
        for axis in AXES:
            if SWITCH[axis] not in states:
                raise RuntimeError(f'В ответе M119 нет {SWITCH[axis]}.')
        print(f'Концевики до старта: {states}')

        response = command(port, 'M211')
        text = ' '.join(response).lower()
        if re.search(r'soft endstops:\s*on\b', text):
            limits_were_on = True
        elif re.search(r'soft endstops:\s*off\b', text):
            limits_were_on = False
        else:
            raise RuntimeError('Не удалось определить состояние M211.')

        endstops_enabled = False
        try:
            if limits_were_on:
                command(port, 'M211 S0')
            command(port, 'G21')
            command(port, 'G91')

            if CHECK_DIRECTION:
                for axis in AXES:
                    check_direction(port, axis)

            command(port, 'M120')          # концевики работают в прошивке
            endstops_enabled = True

            print('\n=== HOMING X ===')
            home_axis(port, 'X')
            print('\n=== HOMING Y ===')
            home_axis(port, 'Y')
            print('\n=== (0,0) установлен, едем к цели ===')

            move_away_to_target(port, 'X', TARGET_X_MM)
            move_away_to_target(port, 'Y', TARGET_Y_MM)

            print(f'\n=== ГОТОВО: X = {TARGET_X_MM / 10:g} см, '
                  f'Y = {TARGET_Y_MM / 10:g} см ===')
        finally:
            for g in (['M121'] if endstops_enabled else []) + ['G90']:
                try:
                    command(port, g)
                except Exception as exc:
                    print(f'Не удалось выполнить {g}:', exc)
            if limits_were_on:
                try:
                    command(port, 'M211 S1')
                    print('Программные ограничения M211 S1 восстановлены.')
                except Exception as exc:
                    print('Не удалось восстановить M211 S1:', exc)


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('\nПрервано. Если движение продолжается — выключите питание.')
    except (serial.SerialException, OSError, RuntimeError, TimeoutError) as exc:
        print('\nОстановлено:', exc)
        print('Если движение продолжается или плата не отвечает — '
              'выключите питание.')
    input('\nНажмите Enter для выхода...')