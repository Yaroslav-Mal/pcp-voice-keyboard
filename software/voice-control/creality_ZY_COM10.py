"""Проверка и голосовое управление двумя шаговыми двигателями Creality: Z/Y.

Работает со штатной прошивкой Marlin, если она разрешает G-code движения.
Не запускает G28. Для теста без homing имеет ручной, ограниченный режим M211 S0.
"""
import json
import queue
import time

import serial

PORT = "COM10"
BAUD = 115200
AXIS_A = "Z"       # a+ / a-  (первый двигатель)
AXIS_B = "Y"       # b+ / b-  (второй двигатель)
STEP = 1.0         # мм
FEED_Z = 60        # мм/мин
FEED_Y = 180       # мм/мин
MAX_OFFSET = 3.0   # макс. отклонение от положения при запуске, мм

printer = None
paused = False
soft_limits_test = False
position = {"Y": 0.0, "Z": 0.0}


def send(cmd, timeout=12):
    print(">>>", cmd)
    printer.write((cmd + "\n").encode("ascii"))
    printer.flush()
    lines = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        line = printer.readline().decode(errors="replace").strip()
        if not line:
            continue
        print("<<<", line)
        lines.append(line)
        low = line.lower()
        if ("error:" in low or "home xyz first" in low or
                "home xy first" in low or "unknown command" in low or
                "printer halted" in low):
            raise RuntimeError(line)
        if low.startswith("ok"):
            return lines
    raise TimeoutError("Ответ 'ok' не получен для " + cmd)


def move(axis, distance):
    if axis not in ("Y", "Z"):
        raise ValueError("Допустимые оси: Y, Z")
    if abs(distance) > STEP + 1e-6:
        raise ValueError("Превышен тестовый шаг")
    next_pos = position[axis] + distance
    if not -MAX_OFFSET <= next_pos <= MAX_OFFSET:
        print(f"Программный тестовый предел: ±{MAX_OFFSET} мм от старта")
        return
    feed = FEED_Z if axis == "Z" else FEED_Y
    send("G91")
    try:
        send(f"G1 {axis}{distance:+g} F{feed}")
        send("M400", timeout=20)
        send("M114")
        # Это запрошенное смещение. При активных лимитах фактического
        # движения может не быть! Поэтому проверяйте мотор визуально.
        position[axis] = next_pos
    finally:
        send("G90")


def toggle_limit_test():
    """Только явно разрешённый тест без software endstops."""
    global soft_limits_test
    if soft_limits_test:
        send("M211 S1")
        soft_limits_test = False
        print("Программные ограничители снова включены")
        return
    print("ВНИМАНИЕ: M211 S0 отключит программные ограничители ВСЕХ осей!")
    print("Применять только если моторы правильно подключены, каретки имеют")
    print("минимум 5 мм свободного места в обе стороны, и вы рядом с выключателем.")
    answer = input("Для короткого теста введите точно: ОТКЛЮЧИТЬ > ").strip()
    if answer != "ОТКЛЮЧИТЬ":
        print("Отмена — ограничители остаются включены")
        return
    send("M211 S0")
    soft_limits_test = True
    print("ТЕСТОВЫЙ РЕЖИМ: команды ограничены ±3 мм от начальной позиции")
    send("M211")


def keyboard_mode():
    print(f"\na+/a- = {AXIS_A}; b+/b- = {AXIS_B}; шаг {STEP} мм")
    print("проверка = M211/M114; лимиты = тест M211 S0; голос; выход")
    while True:
        command = input("Команда > ").strip().lower()
        if command == "выход":
            return False
        if command == "голос":
            return True
        if command == "проверка":
            send("M211")
            send("M114")
        elif command == "лимиты":
            toggle_limit_test()
        elif command in ("a+", "a-", "b+", "b-"):
            axis = AXIS_A if command[0] == "a" else AXIS_B
            direction = +STEP if command[1] == "+" else -STEP
            try:
                move(axis, direction)
            except (RuntimeError, TimeoutError) as exc:
                print("ОШИБКА:", exc)
        else:
            print("Допустимо: a+, a-, b+, b-, проверка, лимиты, голос, выход")


def voice_mode():
    import sounddevice as sd
    from vosk import Model, KaldiRecognizer, SetLogLevel

    SetLogLevel(-1)
    print("Загрузка Vosk...")
    model = Model(lang="ru")
    rate = int(sd.query_devices(None, "input")["default_samplerate"])
    words = ["лево", "право", "вперёд", "вперед", "назад", "стоп", "старт", "выход", "[unk]"]
    recognizer = KaldiRecognizer(model, rate, json.dumps(words, ensure_ascii=False))
    sounds = queue.Queue(maxsize=30)

    def on_audio(indata, frames, time_info, status):
        if status:
            print("Микрофон:", status)
        try:
            sounds.put_nowait(bytes(indata))
        except queue.Full:
            pass

    global paused
    print(f"Голос: лево/право = {AXIS_A}, вперёд/назад = {AXIS_B}, стоп, старт, выход")
    print("'Стоп' блокирует будущие команды, НЕ является аварийной остановкой!")
    with sd.RawInputStream(samplerate=rate, blocksize=2000, dtype="int16", channels=1,
                           callback=on_audio):
        while True:
            data = sounds.get()
            if not recognizer.AcceptWaveform(data):
                continue
            word = json.loads(recognizer.Result()).get("text", "").strip()
            if not word or word == "[unk]":
                continue
            print("Распознано:", word)
            if word == "выход":
                return
            if word == "стоп":
                paused = True
            elif word == "старт":
                paused = False
            elif not paused:
                directions = {
                    "лево": (AXIS_A, -STEP), "право": (AXIS_A, STEP),
                    "вперёд": (AXIS_B, STEP), "вперед": (AXIS_B, STEP),
                    "назад": (AXIS_B, -STEP)
                }
                if word in directions:
                    try:
                        move(*directions[word])
                    except (RuntimeError, TimeoutError) as exc:
                        print("ОШИБКА:", exc)
            # Отбрасываем устаревший звук после перемещения
            while not sounds.empty():
                try:
                    sounds.get_nowait()
                except queue.Empty:
                    break


def main():
    global printer
    try:
        with serial.Serial(PORT, BAUD, timeout=0.3, write_timeout=2) as printer:
            time.sleep(3)
            printer.reset_input_buffer()
            print(f"Подключено к {PORT}")
            send("M115")
            send("M211")
            send("M114")
            send("G90")
            print("\nПитание 24 В должно быть включено. Разъёмы двигателей должны")
            print("быть проверены, перед каретками нужен свободный ход.")
            try:
                mode = input("1 — тест, 2 — голос > ").strip()
                if mode == "1":
                    if keyboard_mode():
                        voice_mode()
                elif mode == "2":
                    voice_mode()
            finally:
                if soft_limits_test:
                    try:
                        send("M211 S1")
                        print("Программные ограничители восстановлены")
                    except Exception as exc:
                        print("Не удалось восстановить M211 S1:", exc)
                        print("Отключите питание платы, проверьте состояние M211 после перезапуска")
                try:
                    send("G90")
                except Exception:
                    pass
    except (serial.SerialException, RuntimeError, TimeoutError, OSError, KeyboardInterrupt) as exc:
        print("Завершено:", exc)
    print("COM-порт закрыт")


if __name__ == "__main__":
    main()
