"""Управление пальцем установки ПЦП из консоли Windows."""

import argparse
import json
import math
import re
import time
from contextlib import closing
from functools import lru_cache
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event, Thread

from homing import (
    AXES, BAUD, CHECK_DIRECTION, PORT, RELEASE_MM, SWITCH, X_LIMIT_MM,
    Y_LIMIT_MM, check_direction, command, endstop, get_state, home_axis, jog,
    move_time,
)
from keyboard_layout import ANCHORS, PHOTO_KEYS, key_positions, physical_key

PROFILE = Path(__file__).resolve().with_name('calibration.json')


XY_FEED = 3000             # мм/мин при печати
Z_FEED = 900               # единиц прошивки в минуту при печати
VOSK_MODEL_PATH = None     # можно указать путь к распакованной русской модели
MICROPHONE_DEVICE = None   # None — микрофон по умолчанию
VOICE_SECONDS = 8


CAL_XY_FEED = 1800         # мм/мин при наведении и калибровке
CAL_Z_FEED = 600           # единиц прошивки в минуту при калибровке
PRESS_MM = 40.0            # физический ход от верхнего положения
PRESS_HOLD = 0.15          # секунды нажатия
MAX_Z_CAL_JOG = 10.0       # единиц прошивки за одну пробную команду
JOG_RE = re.compile(r'([xy])([+-](?:\d+(?:[.,]\d*)?|[.,]\d+))', re.I)
POS_RE = re.compile(r'\b([XYZ]):\s*(-?\d+(?:\.\d+)?)')


def valid_xy(x, y):
    return RELEASE_MM <= x <= X_LIMIT_MM and RELEASE_MM <= y <= Y_LIMIT_MM


def read_position(port):
    lines = command(port, 'M114', quiet=True)
    result = {}
    for line in lines:
        for axis, value in POS_RE.findall(line.split('Count')[0]):
            result[axis] = float(value)
    if not {'X', 'Y', 'Z'} <= result.keys():
        raise RuntimeError('Ответ M114 не содержит координаты X, Y и Z.')
    return result


def layout(saved):
    if not all(key in saved for key in ANCHORS):
        return {}
    positions = key_positions(saved)
    if not all(valid_xy(*point) for point in positions.values()):
        raise ValueError('По опорным точкам часть клавиш выходит за рабочую область.')
    return positions


def load_profile():
    if not PROFILE.exists():
        return {}, None
    try:
        data = json.loads(PROFILE.read_text(encoding='utf-8'))
        saved = data['keys']
        stroke = data['z_down']
        if any(key not in PHOTO_KEYS or not valid_xy(*point)
               for key, point in saved.items()):
            raise ValueError('Неверные координаты клавиш.')
        if stroke is not None and (not math.isfinite(stroke) or abs(stroke) < 0.01):
            raise ValueError('Неверный ход Z.')
        layout(saved)
        return saved, stroke
    except (AttributeError, KeyError, TypeError, ValueError) as exc:
        raise RuntimeError(f'Ошибка в {PROFILE.name}: {exc}') from exc


def save_profile(saved, stroke):
    data = {'keys': saved, 'z_down': stroke}
    temp = PROFILE.with_suffix('.tmp')
    temp.write_text(json.dumps(data, indent=2) + '\n', encoding='utf-8')
    temp.replace(PROFILE)


class Keyboard:
    def __init__(self, port):
        self.port = port
        self.xyz = read_position(port)

    def move(self, feed, **target):
        distance = math.dist(
            [self.xyz[axis] for axis in target], list(target.values())
        )
        if distance < 0.0001:
            return
        coordinates = ' '.join(f'{axis}{value:.4f}' for axis, value in target.items())
        command(self.port, f'G1 {coordinates} F{feed}')
        command(self.port, 'M400', timeout=move_time(distance, feed) + 20)
        self.xyz = read_position(self.port)
        for axis, value in target.items():
            if abs(self.xyz[axis] - value) > 0.025:
                raise RuntimeError(f'Ось {axis}: плата не подтвердила координату {value:g}.')

    def go(self, x, y, feed=CAL_XY_FEED):
        if not valid_xy(x, y):
            raise ValueError(f'Точка X{x:g} Y{y:g} выходит за рабочую область.')
        if abs(self.xyz['Z']) > 0.025:
            raise ValueError('Поднимите палец командой :поднять перед движением X/Y.')
        self.move(feed, X=x, Y=y)
        states = endstop(self.port, quiet=True)
        if any(states.get(SWITCH[axis]) != 'open' for axis in AXES):
            raise RuntimeError('Концевик X/Y сработал или пропал после перемещения.')

    def press(self, key, point, stroke, stop=None):
        print(f'Клавиша {key}')
        self.go(*point, feed=XY_FEED)
        if stop is not None and stop.is_set():
            return
        self.move(Z_FEED, Z=stroke)
        if stop is None:
            time.sleep(PRESS_HOLD)
        else:
            stop.wait(PRESS_HOLD)
        self.move(Z_FEED, Z=0)


def calibrate(machine, saved, stroke):
    print('Совместите палец с центрами Й, Ъ, Я и Ю.')
    print('x+10 или y-1 — подвинуть каретку. :запомнить й — сохранить точку.')
    print(':клавиша ф — подъехать без нажатия. :печать — начать ввод букв.')
    print(':z -1 — пробный ход к отметке Z=-1. :поднять — вернуть палец.')
    print(f'Измерьте линейкой {PRESS_MM:g} мм вниз и введите :запомнить_z, '
          'чтобы сохранить этот ход и поднять палец.')
    labels = dict(zip(ANCHORS, 'йъяю', strict=True))
    while True:
        xyz = machine.xyz
        missing = ', '.join(labels[key] for key in ANCHORS if key not in saved)
        if missing:
            print(f'Осталось привязать: {missing.upper()}')
        if stroke is None:
            print(f'Осталось сохранить ход пальца на {PRESS_MM:g} мм.')
        line = input(f'X{xyz["X"]:g} Y{xyz["Y"]:g} Z{xyz["Z"]:g}> ').strip().lower()
        if not line:
            continue
        action, *arguments = line.split(maxsplit=1)
        arg = arguments[0] if arguments else ''
        key = physical_key(arg) if arg else ' '
        try:
            jog_match = JOG_RE.fullmatch(line)
            if jog_match:
                axis, distance = jog_match.groups()
                target = {'X': xyz['X'], 'Y': xyz['Y']}
                target[axis.upper()] += float(distance.replace(',', '.'))
                machine.go(target['X'], target['Y'])
            elif action == ':запомнить':
                if key not in PHOTO_KEYS:
                    raise ValueError('Укажите одну клавишу, например :запомнить й.')
                if abs(xyz['Z']) > 0.025:
                    raise ValueError('Перед сохранением X/Y поднимите палец.')
                updated = {**saved, key: [xyz['X'], xyz['Y']]}
                layout(updated)
                save_profile(updated, stroke)
                saved = updated
                print('Координаты сохранены.')
            elif action == ':клавиша':
                point = layout(saved).get(key)
                if point is None:
                    raise ValueError('Сначала привяжите четыре опорные клавиши.')
                machine.go(*point)
            elif action == ':z':
                height = float(arg.replace(',', '.'))
                if not math.isfinite(height) or abs(height - xyz['Z']) > MAX_Z_CAL_JOG:
                    raise ValueError(f'За один шаг можно пройти до {MAX_Z_CAL_JOG:g} '
                                     'единиц прошивки.')
                machine.move(CAL_Z_FEED, Z=height)
            elif action == ':поднять':
                machine.move(CAL_Z_FEED, Z=0)
            elif action == ':запомнить_z':
                if abs(xyz['Z']) < 0.025:
                    raise ValueError('Сначала опустите палец и измерьте ход.')
                if input(f'Палец опустился на {PRESS_MM:g} мм? [д/н] ').lower() != 'д':
                    continue
                measured = xyz['Z']
                machine.move(CAL_Z_FEED, Z=0)
                save_profile(saved, measured)
                stroke = measured
                print('Ход сохранён, палец поднят.')
            elif action == ':печать':
                positions = layout(saved)
                if not positions or stroke is None:
                    raise ValueError('Сначала сохраните четыре опоры и ход пальца.')
                if abs(xyz['Z']) > 0.025:
                    raise ValueError('Перед печатью поднимите палец.')
                type_letters(machine, positions, stroke)
                return
            elif action == ':выход':
                if abs(xyz['Z']) > 0.025:
                    raise ValueError('Перед выходом поднимите палец командой :поднять.')
                return
            else:
                print('Доступны x+10, y-1, :запомнить, :клавиша, :z, '
                      ':поднять, :запомнить_z, :печать и :выход.')
        except ValueError as exc:
            print(exc)


@lru_cache(maxsize=1)
def load_voice_model(path):
    from vosk import Model, SetLogLevel

    SetLogLevel(-1)
    print('Загружаю русскую модель Vosk. При первом запуске может потребоваться интернет.')
    return Model(str(path)) if path else Model(lang='ru')


def open_voice_input():
    import sounddevice as sd
    from vosk import KaldiRecognizer

    info = sd.query_devices(MICROPHONE_DEVICE, 'input')
    rate = int(info['default_samplerate'])
    recognizer = KaldiRecognizer(load_voice_model(VOSK_MODEL_PATH), rate)
    stream = sd.RawInputStream(device=MICROPHONE_DEVICE, samplerate=rate,
                               channels=1, dtype='int16')
    return stream, recognizer, rate


def voice_phrases(voice_input, stop=None):
    stream, recognizer, rate = voice_input
    chunk_frames = max(1, rate // 10)
    remaining = math.ceil(VOICE_SECONDS * rate / chunk_frames) if stop is None else None
    with stream:
        if stop is None:
            print(f'Говорите короткую фразу по-русски. Запись до {VOICE_SECONDS:g} секунд.')
        else:
            print('Микрофон включён. Говорите по-русски с короткими паузами.')
        while remaining != 0 and (stop is None or not stop.is_set()):
            audio, overflowed = stream.read(chunk_frames)
            if overflowed:
                raise RuntimeError('Микрофон пропустил звук. Запустите голосовой ввод снова.')
            if remaining is not None:
                remaining -= 1
            if recognizer.AcceptWaveform(bytes(audio)):
                text = json.loads(recognizer.Result()).get('text', '').strip()
                if text:
                    yield text
        if stop is None:
            text = json.loads(recognizer.FinalResult()).get('text', '').strip()
            if text:
                yield text


def listen_for_phrase():
    with closing(voice_phrases(open_voice_input())) as phrases:
        return next(phrases, '')


def speech_text(heard):
    return ' '.join(re.findall(r'[а-яё]+', heard.lower()))


def report_voice_error(error):
    if isinstance(error, ImportError):
        print('Для голоса выполните python -m pip install vosk sounddevice.')
    else:
        print(f'Голосовой ввод недоступен: {error}')


def press_text(machine, positions, stroke, line, stop=None):
    keys = [physical_key(char) for char in line]
    unsupported = sorted(set(keys) - positions.keys())
    if unsupported:
        print('Нет клавиш для символов: ' + ', '.join(map(repr, unsupported)))
        return
    for char, key in zip(line, keys):
        if stop is not None and stop.is_set():
            break
        machine.press(repr(char), positions[key], stroke, stop=stop)


def stream_voice(machine, positions, stroke):
    try:
        voice_input = open_voice_input()
    except (Exception, SystemExit) as exc:
        report_voice_error(exc)
        return

    stop = Event()
    pending = SimpleQueue()
    motion_errors = []

    def capture():
        try:
            for phrase in voice_phrases(voice_input, stop=stop):
                line = speech_text(phrase)
                if line and not stop.is_set():
                    pending.put(line)
        except (Exception, SystemExit) as exc:
            stop.set()
            report_voice_error(exc)
            print('Введите «стоп», чтобы вернуться к строке ввода.')

    def print_phrases():
        first = True
        try:
            while not stop.is_set():
                try:
                    line = pending.get(timeout=0.1)
                except Empty:
                    continue
                if stop.is_set():
                    return
                print(f'Распознано: {line}')
                if not first and ' ' in positions:
                    line = ' ' + line
                press_text(machine, positions, stroke, line, stop=stop)
                first = False
        except Exception as exc:
            motion_errors.append(exc)
            stop.set()
            print(f'Движение остановлено: {exc}')
            print('Введите «стоп», чтобы завершить сеанс.')

    workers = (Thread(target=capture, name='microphone'),
               Thread(target=print_phrases, name='keyboard'))
    print('Поточный голос. Для остановки введите «стоп» в строку «Поток>».')
    try:
        for worker in workers:
            worker.start()
        while True:
            action = input('Поток> ').strip().lower()
            if action in ('стоп', ':стоп') or stop.is_set():
                break
            print('Чтобы остановить поточный голос, введите «стоп».')
    finally:
        stop.set()
        for worker in workers:
            if worker.ident is not None:
                worker.join()
    if motion_errors:
        raise motion_errors[0]
    print('Поточный голос остановлен.')


def type_letters(machine, positions, stroke):
    print('Введите букву или слово и нажмите Enter.')
    print(':голос — одна фраза. :поток — поточный голос.')
    print(':клавиша й — проверить наведение. :выход — закрыть.')
    while True:
        line = input('Буквы> ')
        action = line.strip().lower()
        if action == ':выход':
            return
        if action == ':поток':
            stream_voice(machine, positions, stroke)
            continue
        if action == ':голос':
            try:
                heard = listen_for_phrase()
            except (Exception, SystemExit) as exc:
                report_voice_error(exc)
                continue
            line = speech_text(heard)
            if not line:
                print('Фраза не распознана. Введите :голос, чтобы попробовать снова.')
                continue
            print(f'Распознано: {line}')
        elif action.startswith(':клавиша '):
            symbol = physical_key(action[len(':клавиша '):].strip())
            point = positions.get(symbol)
            if point is not None:
                machine.go(*point)
            else:
                print('Укажите одну клавишу.')
            continue
        press_text(machine, positions, stroke, line)


def run(port, check_only, calibration):
    command(port, 'M115')
    states = endstop(port)
    for axis in AXES:
        if SWITCH[axis] not in states:
            raise RuntimeError(f'В ответе M119 нет {SWITCH[axis]}.')
    if check_only:
        return

    saved, stroke = load_profile()
    response = ' '.join(command(port, 'M211'))
    limits = re.search(r'soft endstops:\s*(on|off)\b', response, re.I)
    if limits is None:
        raise RuntimeError('Не удалось прочитать состояние M211.')
    if input('Палец поднят в исходную точку, путь каретки свободен? [д/н] ').lower() != 'д':
        return

    try:
        if limits[1].lower() == 'on':
            command(port, 'M211 S0')
        command(port, 'G21')
        command(port, 'G91')
        command(port, 'M120')
        if CHECK_DIRECTION:
            for axis in AXES:
                check_direction(port, axis)
        for axis in AXES:
            home_axis(port, axis)
            jog(port, axis, RELEASE_MM, CAL_XY_FEED)
            if get_state(port, SWITCH[axis]) != 'open':
                raise RuntimeError(f'{SWITCH[axis]} не отпустился после отхода.')
        command(port, 'G90')
        command(port, 'G92 Z0')

        machine = Keyboard(port)
        positions = layout(saved)
        if calibration or not positions or stroke is None:
            calibrate(machine, saved, stroke)
        else:
            type_letters(machine, positions, stroke)
    finally:
        restore = ['G90', 'M121']
        if limits[1].lower() == 'on':
            restore.insert(1, 'M211 S1')
        for gcode in restore:
            try:
                command(port, gcode, timeout=3)
            except (RuntimeError, OSError) as exc:
                print(f'Не удалось подтвердить {gcode}: {exc}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', default=PORT, help=f'порт платы, по умолчанию {PORT}')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--calibrate', action='store_true', help='настроить клавиши и ход')
    modes.add_argument('--check', action='store_true', help='только связь и концевики')
    args = parser.parse_args()
    try:
        import serial
    except ImportError:
        print('Установите pyserial: python -m pip install pyserial')
        return 1

    try:
        print(f'Подключение к {args.port}, {BAUD} бод.')
        with serial.Serial(args.port, BAUD, timeout=0.1, write_timeout=2) as port:
            time.sleep(3)
            port.reset_input_buffer()
            run(port, args.check, args.calibrate)
    except (KeyboardInterrupt, EOFError):
        print('\nРабота прервана. Если движение продолжается, отключите питание.')
        return 1
    except (RuntimeError, OSError, ValueError) as exc:
        print(f'Остановлено: {exc}')
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
