import json
from pathlib import Path
from jsonschema import Draft202012Validator
ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / 'shared' / 'elevator-contract.schema.json').read_text())


def validate(kind, obj):
    Draft202012Validator({'$defs': SCHEMA['$defs'], '$ref': '#/$defs/' + kind}).validate(obj)


def floors(x):
    return sorted(x if isinstance(x, list) else range(x['min'], x['max'] + 1))


def load(path):
    c = json.loads(Path(path).read_text())
    validate('SimulationConfig', c)
    b = c['building']
    fs = set(floors(b['floors']))
    ids = set()
    if not fs or b.get('metadata', {}).get('lobby_floor', min(fs)) not in fs:
        raise ValueError('Invalid building floors/lobby')
    for e in b['elevators']:
        ef = set(floors(e['floors']))
        t = e['boarding_time_s']
        if e['id'] in ids or not ef or (not ef <= fs) or (e['initial_floor'] not in ef) or (t['min'] > t['mean']):
            raise ValueError('Invalid elevator configuration')
        ids.add(e['id'])
    return c
REQUEST_FIELDS = 'request_id,time_s,src,dst'.split(',')
OUTPUT_FIELDS = REQUEST_FIELDS + ['elevator_id', 'event', 'floor']
