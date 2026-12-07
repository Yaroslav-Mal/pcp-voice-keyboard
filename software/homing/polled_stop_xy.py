"""Хоуминг механизма ПЦП через COM-порт платы Ender-3 S1 Pro.

Проверка концевиков без движения: py homing_pcp.py --check
Хоуминг: py homing_pcp.py
Порт по умолчанию COM7, при необходимости укажи --port COM10.
В ячейке Jupyter после вставки кода вызови main(['--check']) для проверки
или main([]) для запуска хоуминга.
"""

import argparse
import re
import sys
import time
from dataclasses import dataclass


@dataclass(frozen=True)
class Axis:
    name: str
    motor: str
    switch: str
    toward: int
    approach_feed: int


AXES = (
    Axis('X', 'X', 'x_min', -1, 120),
    Axis('Y', 'Z', 'y_min', +1, 90),
)

# Расстояния в единицах платы, скорости F в единицах платы за минуту.
SEARCH_TRAVEL = 3.0
BACKOFF = 0.8
FINE_TRAVEL = 1.2
BACKOFF_FEED = 60
FINE_FEED = 30
POLL_TIMEOUT = 0.30

ACK = re.compile(r'^ok(?:\s|$)', re.I)
SWITCH_STATE = re.compile(r'^([a-z]_(?:min|max))\s*:\s*(open|triggered)$', re.I)
SOFT_LIMITS = re.compile(r'\bSoft endstops:\s*(ON|OFF)\b', re.I)
FIRMWARE_ERROR = re.compile(
    r'^(?:echo:\s*)?(?:error:|!!|alarm\b|resend:|rs\s|unknown command|'
    r'home\b.*\bfirst\b|homing failed|stopped\b)', re.I
)


class Marlin:
    def __init__(self, port):
        self.port = port
        self.pending = 0
        self.partial_line = b''

    def send(self, gcode):
        data = (gcode + '\n').encode('ascii')
        if self.port.write(data) != len(data):
            raise OSError(f'Команда {gcode} отправлена не полностью.')
        self.pending += 1

    def read_replies(self, deadline, stop_on=None):
        lines = []
        while self.pending and time.monotonic() < deadline:
            chunk = self.port.readline()
            if not chunk:
                continue
            self.partial_line += chunk
            if not chunk.endswith(b'\n'):
                continue
            line = self.partial_line.decode('ascii', errors='replace').strip()
            self.partial_line = b''
            if ACK.match(line):
                self.pending -= 1
                continue
            lines.append(line)
            if stop_on and switch_state(line) == (stop_on, True):
                # Посылаем стоп на строке TRIGGERED, ещё до ok команды M119.
                self.send('M410')
                stop_on = None
                deadline = time.monotonic() + 3.0
        if self.pending:
            raise TimeoutError('Плата не подтвердила команду вовремя.')
        return lines

    def command(self, gcode, timeout=2.0, stop_on=None, optional=False):
        self.send(gcode)
        lines = self.read_replies(time.monotonic() + timeout, stop_on=stop_on)
        for line in lines:
            if optional and 'unknown command' in line.lower():
                continue
            if FIRMWARE_ERROR.match(line) or line.lower() == 'start':
                raise RuntimeError(f'{gcode}: {line}')
        return lines

    def stop(self):
        # Даже если предыдущая команда ещё ждёт ok, сначала отправляем стоп.
        self.command('M410', timeout=3.0)


def switch_state(line):
    match = SWITCH_STATE.fullmatch(line)
    if match:
        return match[1].lower(), match[2].lower() == 'triggered'
    return None


def switches(board, stop_on=None):
    lines = board.command('M119', timeout=POLL_TIMEOUT if stop_on else 2.0, stop_on=stop_on)
    states = dict(state for line in lines if (state := switch_state(line)) is not None)
    for axis in AXES:
        if axis.switch not in states:
            raise RuntimeError(f'M119 не вернула {axis.switch}.')
    return states


def soft_limits(board, command='M211'):
    match = SOFT_LIMITS.search(' '.join(board.command(command)))
    if not match:
        raise RuntimeError(f'{command}: не удалось прочитать состояние программных ограничений.')
    return match[1].upper() == 'ON'


def check_switches(board):
    print('По очереди нажми и отпусти оба концевика. Выход Ctrl+C.', flush=True)
    previous = None
    while True:
        states = switches(board)
        values = tuple(states[axis.switch] for axis in AXES)
        if values != previous:
            print('  '.join(f'{axis.switch}={"TRIGGERED" if pressed else "open"}'
                            for axis, pressed in zip(AXES, values)), flush=True)
            previous = values
        time.sleep(0.04)


def seek(board, axis, travel, feed):
    # Один ограниченный ход. G1 подтверждается при постановке в очередь.
    # Пока мотор идёт, посылаем только M119. M400 здесь блокировал бы опрос.
    board.command(f'G1 {axis.motor}{axis.toward * travel:g} F{feed}', timeout=POLL_TIMEOUT)
    deadline = time.monotonic() + travel * 60 / feed + 0.75
    while time.monotonic() < deadline:
        if switches(board, stop_on=axis.switch)[axis.switch]:
            if not switches(board)[axis.switch]:
                raise RuntimeError(f'{axis.switch} отпустился сразу после остановки. '
                                   'Проверь крепление и ход концевика.')
            return
    raise RuntimeError(f'{axis.switch} не сработал за ход {travel:g}. '
                       'Проверь направление и подведи каретку ближе.')


def home_axis(board, axis):
    direction = '+' if axis.toward > 0 else '−'
    print(f'{axis.name} механизма: {axis.motor}{direction} → {axis.switch}', flush=True)
    if not switches(board)[axis.switch]:
        seek(board, axis, SEARCH_TRAVEL, axis.approach_feed)

    board.command(f'G1 {axis.motor}{-axis.toward * BACKOFF:g} F{BACKOFF_FEED}')
    board.command('M400', timeout=3.0)
    if switches(board)[axis.switch]:
        raise RuntimeError(f'{axis.switch} не отпустился после отхода.')
    seek(board, axis, FINE_TRAVEL, FINE_FEED)
    print(f'{axis.name}: повторное касание подтверждено.', flush=True)


def restore_settings(board, limits_were_on):
    try:
        board.command('G90')
    finally:
        if limits_were_on and not soft_limits(board, 'M211 S1'):
            raise RuntimeError('Плата не подтвердила восстановление программных ограничений.')


def home(board):
    switches(board)
    board.command('M400', timeout=3.0)
    limits_were_on = soft_limits(board)
    try:
        if limits_were_on and soft_limits(board, 'M211 S0'):
            raise RuntimeError('Плата не отключила программные ограничения на время поиска.')
        # В сборках без режима дюймов G21 может отсутствовать, единицы уже метрические.
        board.command('G21', optional=True)
        board.command('G91')
        for axis in AXES:
            home_axis(board, axis)
        states = switches(board)
        if not all(states[axis.switch] for axis in AXES):
            raise RuntimeError('Один из концевиков отпустился до выставления нуля.')
        board.command('G92 X0 Z0')
    except (OSError, RuntimeError, KeyboardInterrupt):
        try:
            board.stop()
        except (OSError, RuntimeError, KeyboardInterrupt) as error:
            print(f'Плата не подтвердила стоп. Проверь каретку и питание. {error}', file=sys.stderr)
        try:
            restore_settings(board, limits_were_on)
        except (OSError, RuntimeError, KeyboardInterrupt) as error:
            print(f'Настройки платы нужно проверить перед следующим запуском. {error}', file=sys.stderr)
        raise
    restore_settings(board, limits_were_on)
    print('Готово. Ноль механизма (X, Y) = (0, 0), на плате X0 Z0.', flush=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description='Хоуминг механизма ПЦП на плате Marlin.')
    parser.add_argument('--port', default='COM7', help='COM-порт, по умолчанию COM7')
    parser.add_argument('--check', action='store_true', help='Проверка концевиков без движения')
    args = parser.parse_args(argv)

    try:
        import serial
    except ImportError:
        print('Сначала установи pySerial командой py -m pip install pyserial', file=sys.stderr)
        return 1

    try:
        with serial.Serial(args.port, 115200, timeout=0.02, write_timeout=0.2) as port:
            time.sleep(2.0)
            port.reset_input_buffer()
            board = Marlin(port)
            if args.check:
                check_switches(board)
            else:
                home(board)
    except KeyboardInterrupt:
        print('\nОстановлено пользователем.')
        return 0 if args.check else 130
    except (OSError, RuntimeError) as error:
        print(f'\nХоуминг прерван. {error}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__' and '__file__' in globals():
    raise SystemExit(main())
elif __name__ == '__main__':
    # При вставке в ячейку sys.argv принадлежит ядру Jupyter.
    print("Для проверки концевиков вызови main(['--check']). Для хоуминга вызови main([]).")
