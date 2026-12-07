"""Центры клавиш на фотографии после поворота изображения."""

ANCHORS = ('q', ']', 'z', '.')
RUSSIAN = dict(zip(
    'ёйцукенгшщзхъфывапролджэячсмитьбю',
    "`qwertyuiop[]asdfghjkl;'zxcvbnm,.",
    strict=True,
))

PHOTO_KEYS = {
    '`': (35, 132), ' ': (483, 429),
    'q': (125, 202), 'w': (197, 200), 'e': (269, 199), 'r': (342, 197),
    't': (415, 196), 'y': (489, 194), 'u': (563, 192), 'i': (639, 190),
    'o': (715, 189), 'p': (794, 187), '[': (872, 186), ']': (952, 185),
    'a': (148, 276), 's': (221, 274), 'd': (294, 273), 'f': (366, 271),
    'g': (439, 270), 'h': (514, 268), 'j': (589, 267), 'k': (666, 265),
    'l': (743, 263), ';': (821, 262), "'": (901, 260),
    'z': (184, 351), 'x': (257, 350), 'c': (331, 348), 'v': (405, 346),
    'b': (479, 345), 'n': (554, 343), 'm': (629, 342), ',': (706, 341),
    '.': (785, 340),
}


def physical_key(character):
    char = character.lower()
    return RUSSIAN.get(char, char)


def solve(matrix):
    """Решить систему с выбором главного элемента."""
    size = len(matrix)
    for i in range(size):
        pivot = max(range(i, size), key=lambda row: abs(matrix[row][i]))
        matrix[i], matrix[pivot] = matrix[pivot], matrix[i]
        divisor = matrix[i][i]
        if abs(divisor) < 1e-9:
            raise ValueError('Проверьте четыре разные опорные точки.')
        matrix[i] = [entry / divisor for entry in matrix[i]]
        for row in range(size):
            if row != i:
                factor = matrix[row][i]
                matrix[row] = [
                    entry - factor * base
                    for entry, base in zip(matrix[row], matrix[i])
                ]
    return [row[-1] for row in matrix]


def key_positions(saved):
    """Перевести пиксели фото в координаты платы по четырём опорам."""
    matrix = []
    for key in ANCHORS:
        u, v = PHOTO_KEYS[key]
        u, v = u / 1000, v / 1000
        x, y = saved[key]
        matrix.append([u, v, 1, 0, 0, 0, -u * x, -v * x, x])
        matrix.append([0, 0, 0, u, v, 1, -u * y, -v * y, y])
    a, b, c, d, e, f, g, h = solve(matrix)

    positions = {}
    for key, (u, v) in PHOTO_KEYS.items():
        u, v = u / 1000, v / 1000
        denominator = g * u + h * v + 1
        if denominator < 0.05:
            raise ValueError('Проверьте расположение и порядок опорных клавиш.')
        positions[key] = ((a * u + b * v + c) / denominator,
                          (d * u + e * v + f) / denominator)
    positions.update(saved)
    return positions
