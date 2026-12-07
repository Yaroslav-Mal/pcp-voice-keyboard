"""Голосовое управление Creality через COM10 (тестовая конфигурация)."""

import json
import queue
import time

import serial
import sounddevice as sd
from vosk import KaldiRecognizer, Model, SetLogLevel

# ---------- Настройки платы ----------
PORT = "COM10"
BAUD = 115200

# Укажите ДРАЙВЕРЫ платы, к которым фактически подключены двигатели.
# Если второй двигатель подключен к выходу Z, замените "Y" на "Z".
HORIZONTAL_AXIS = "X"
DEPTH_AXIS = "Y"

STEP_MM = 1.0              # небольшой шаг для первого испытания
MAX_STEP_MM = 5.0         # защита от случайно большой команды
SPEED_XY = 180            # мм/мин = 3 мм/с
SPEED_Z = 60              # мм/мин = 1 мм/с

# Только после проверки отдельной вертикальной оси:
ENABLE_VERTICAL = False
VERTICAL_AXIS = "Z"

# Пока нет подключенного привода нажатия, оставляем выключенным.
ENABLE_PRESS = False
PRESS_MM = 1.0

COMMANDS = [
    "лево", "право", "вперёд", "вперед", "назад",
    "вверх", "вниз", "нажать", "домой",
    "шаг", "стоп", "старт", "выход", "[unk]",
]

paused = False
printer = None


def send(command: str, timeout: float = 15) -> list[str]:
    """Отправка G-code и ожидание ответа, включая диагностику отказов."""
    print(f">>> {command}")
    printer.write((command + "\n").encode("ascii"))
    printer.flush()

    responses = []
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        line = printer.readline().decode("utf-8", errors="replace").strip()
        if not line:
            continue
        responses.append(line)
        print("<<<", line)
        low = line.lower()
        if ("error:" in low or "home xyz first" in low
                or "home xy first" in low or "printer halted" in low
                or "unknown command" in low):
            raise RuntimeError(f"Плата отклонила команду: {line}")
        if low.startswith("ok"):
            return responses
    raise TimeoutError(f"Нет ответа 'ok' на {command!r}; проверьте порт и питание")


def jog(axis: str, millimeters: float) -> None:
    """Один короткий относительный ход; без G28 и отключения ограничителей."""
    if axis not in ("X", "Y", "Z"):
        raise ValueError("Доступны только драйверы X/Y/Z")
    if not 0 < abs(millimeters) <= MAX_STEP_MM:
        raise ValueError(f"Допустимый шаг: от 0 до {MAX_STEP_MM} мм")
    speed = SPEED_Z if axis == "Z" else SPEED_XY
    send("G91")
    try:
        send(f"G1 {axis}{millimeters:g} F{speed}")
        send("M400", timeout=25)  # Ждём завершения движения
        send("M114")              # Показываем координаты по мнению прошивки
    finally:
        send("G90")


def change_step() -> None:
    global STEP_MM
    try:
        value = float(input(f"Новый шаг 0–{MAX_STEP_MM} мм (сейчас {STEP_MM}): "))
    except (ValueError, EOFError):
        print("Неверное число")
        return
    if 0 < value <= MAX_STEP_MM:
        STEP_MM = value
        print(f"Шаг установлен: {STEP_MM} мм")
    else:
        print("Шаг не изменён")


def execute_command(command: str) -> bool:
    """True — продолжать, False — выход."""
    global paused
    command = command.strip().lower()
    if command == "выход":
        return False
    if command == "стоп":
        paused = True
        print("Голосовые перемещения заблокированы (НЕ аварийная остановка!)")
        return True
    if command == "старт":
        paused = False
        print("Управление возобновлено")
        return True
    if paused:
        print("Пауза: скажите 'старт'")
        return True
    if command == "шаг":
        change_step()
        return True
    if command == "домой":
        print("G28 отключена: концевики на перестроенной раме не проверены")
        return True
    if command == "нажать":
        if not ENABLE_PRESS:
            print("Привод нажатия ещё не подключён. Команда отключена")
        else:
            print("Нажатие требует отдельной проверенной настройки привода")
        return True
    if command in ("вверх", "вниз") and not ENABLE_VERTICAL:
        print("Вертикальная ось отключена в настройках")
        return True

    moves = {
        "лево": (HORIZONTAL_AXIS, -STEP_MM),
        "право": (HORIZONTAL_AXIS, STEP_MM),
        "вперёд": (DEPTH_AXIS, STEP_MM),
        "вперед": (DEPTH_AXIS, STEP_MM),
        "назад": (DEPTH_AXIS, -STEP_MM),
        "вверх": (VERTICAL_AXIS, STEP_MM),
        "вниз": (VERTICAL_AXIS, -STEP_MM),
    }
    if command in moves:
        axis, distance = moves[command]
        try:
            jog(axis, distance)
        except (RuntimeError, TimeoutError) as err:
            print("ОШИБКА:", err)
            print("Если написано 'Home XYZ First', прошивка не допускает ход без homing.")
            print("Не запускайте G28, пока не проверены концевики и геометрия.")
    elif command:
        print("Неизвестная команда:", command)
    return True


def keyboard_mode() -> bool:
    """Сначала проверить короткие движения с клавиатуры."""
    print(f"\nТЕСТ: a+ a- (первый мотор: {HORIZONTAL_AXIS}), "
          f"b+ b- (второй мотор: {DEPTH_AXIS})")
    print("Каждый ход — по 1 мм. Для перехода к голосу введите: голос")
    while True:
        cmd = input("Команда > ").strip().lower()
        if cmd == "голос":
            return True
        if cmd == "выход":
            return False
        if cmd in {"a+", "a-", "b+", "b-"}:
            axis = HORIZONTAL_AXIS if cmd[0] == "a" else DEPTH_AXIS
            sign = 1 if cmd[1] == "+" else -1
            try:
                jog(axis, sign * STEP_MM)
            except (RuntimeError, TimeoutError) as err:
                print("ОШИБКА:", err)
                print("Проверьте питание 24 В, проводку и требование homing")
        else:
            print("Используйте a+, a-, b+, b-, голос или выход")


def voice_mode() -> None:
    SetLogLevel(-1)
    print("Загружаю русскую модель Vosk...")
    model = Model(lang="ru")
    sample_rate = int(sd.query_devices(None, "input")["default_samplerate"])
    recognizer = KaldiRecognizer(
        model, sample_rate, json.dumps(COMMANDS, ensure_ascii=False)
    )
    audio_queue = queue.Queue(maxsize=30)

    def audio_callback(indata, frames, time_info, status):
        if status:
            print("Микрофон:", status)
        try:
            audio_queue.put_nowait(bytes(indata))
        except queue.Full:
            pass

    print("\nГОЛОС: лево, право, вперёд, назад, стоп, старт, шаг, выход")
    print("'Стоп' блокирует СЛЕДУЮЩИЕ команды, не прерывает текущий ход")
    with sd.RawInputStream(
        samplerate=sample_rate,
        blocksize=2000,
        dtype="int16",
        channels=1,
        callback=audio_callback,
    ):
        while True:
            audio = audio_queue.get()
            if recognizer.AcceptWaveform(audio):
                recognized = json.loads(recognizer.Result()).get("text", "").strip()
                if recognized and recognized != "[unk]":
                    print("Распознано:", recognized)
                    if not execute_command(recognized):
                        break
                    # Не выполнять устаревшие команды, накопившиеся во время движения
                    while True:
                        try:
                            audio_queue.get_nowait()
                        except queue.Empty:
                            break


def main():
    global printer
    try:
        with serial.Serial(PORT, BAUD, timeout=0.3, write_timeout=2) as printer:
            time.sleep(3)
            printer.reset_input_buffer()
            print(f"Подключено к {PORT}")
            send("M115")  # версия прошивки
            send("M119")  # состояние концевиков — пока только для информации
            send("G90")   # сброс режима координат (абсолютный)

            print("\nУбедитесь: штатное питание 24 В включено;")
            print("кабели моторов действительно в выходах двигателей;")
            print("перед каретками есть хотя бы 1–2 мм свободного хода.")
            mode = input("Введите 1 для теста с клавиатуры, 2 для голоса: ").strip()
            if mode == "1":
                if keyboard_mode():
                    voice_mode()
            elif mode == "2":
                voice_mode()
            else:
                print("Режим не выбран")
            send("G90")
    except (serial.SerialException, TimeoutError, RuntimeError,
            OSError, KeyboardInterrupt) as exc:
        print("Программа завершена:", exc)
    finally:
        print("COM-порт закрыт")


if __name__ == "__main__":
    main()
