import time
try:
    import serial
    from serial.tools import list_ports
except ImportError:
    print('Нет библиотеки pyserial. Установите: py -m pip install pyserial')
    input('Нажмите Enter...')
    raise SystemExit(1)


def run(port, cmd):
    print('\n>>>', cmd, flush=True)
    port.write((cmd + '\n').encode('ascii'))
    port.flush()
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        line = port.readline().decode('utf-8', errors='replace').strip()
        if line:
            print(line, flush=True)
            if line.lower() == 'ok' or line.lower().startswith('ok '):
                return
    print('Нет подтверждения ok за 8 секунд.')


def main():
    print('Проверка связи. Движение моторов не запускается.')
    print('Найденные порты:')
    for p in list_ports.comports():
        print(p.device, p.description)
    with serial.Serial('COM7', 115200, timeout=0.2, write_timeout=2) as port:
        time.sleep(3)
        port.reset_input_buffer()
        for cmd in ('M115', 'M119', 'M114', 'M211', 'M503'):
            run(port, cmd)
    print('\nГотово. Пришлите фото или скопируйте весь вывод.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, serial.SerialException, TimeoutError) as exc:
        print('\nОшибка подключения:', exc)
    except KeyboardInterrupt:
        print('\nПроверка прервана.')
    input('\nНажмите Enter для выхода...')
