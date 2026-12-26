"""Shared colors and display helpers for the simulator UI."""

BACKGROUND = '#11161e'
PANEL = '#191f29'
SURFACE = '#202936'
BORDER = '#303d4e'
TEXT = '#e0e6ef'
MUTED = '#a4b1c2'
ACCENT = '#79b9e2'
GREEN = '#68c6a5'
AMBER = '#e0ae6d'
RED = '#e28383'
UP = '#79c8ad'
DOWN = '#e2af74'
CAR_COLORS = (
    '#648fba',
    '#5bafa2',
    '#aa93c8',
    '#c1a06f',
    '#bf8590',
    '#7aa6d0',
)


def shade(color, factor):
    """Lighten or darken a hex RGB color for the faces of a solid."""
    channels = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return '#' + ''.join(f'{min(255, max(0, round(c * factor))):02x}' for c in channels)


def capacity(car):
    """Use the same assumed passenger weight as the simulation/allocator."""
    weight = min(75, car.e['max_weight_kg'])
    limit = min(car.e['max_persons'], max(1, int(car.e['max_weight_kg'] // weight)))
    count = len(car.on)
    ratio = count / limit
    color = RED if ratio >= 1 else AMBER if ratio >= 0.75 else GREEN
    return count, limit, ratio, color


def waiting_time(value):
    return 'N/A' if value is None else f'{value:.2f} s'
