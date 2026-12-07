import re
import time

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

RELEASE_MM = 3.0
X_LIMIT_MM = 400.0
Y_LIMIT_MM = 300.0

ENDSTOP_RE = re.compile(
    r'^\s*([xyz]_(?:min|max))\s*:\s*(open|triggered)\b', re.I)


# ───────────────────────── Связь с платой ─────────────────────────

def is_error(low):
    return (low.startswith(('error', '!!', 'alarm', 'resend', 'rs ', 'start'))
            or 'unknown command' in low or 'home xyz first' in low
            or 'printer halted' in low or 'printer stopped' in low)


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
    command(port, f'G1 {axis}{dist:.4f} F{feed}')
    command(port, 'M400', timeout=timeout)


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
