import csv
from shared.transport import Client
from shared.common import validate, floors


class RemoteAllocator:
    def __init__(self, config, host='127.0.0.1', port=None, algorithm='alg_1', select_remote=False):
        self.client = Client(port, host=host, script_args=('--algorithm', algorithm))
        if select_remote:
            self.client.call('select', algorithm)
        self.client.call('config', config)
        self.spec = {e['id']: e for e in config['building']['elevators']}

    def boarding(self, i, floor, t):
        return self.client.call('boarding', dict(elevator_id=i, floor=floor, time_s=t))

    def allocate(self, r):
        result = self.client.call('request', r)
        validate('Response', result)
        if result['request_id'] != r['request_id'] or not {r['src'], r['dst']} <= set(floors(self.spec[result['elevator_id']]['floors'])):
            raise ValueError('Invalid allocation')
        return result

    def update(self, s):
        self.client.call('state', s)

    def plan(self, i):
        return self.client.call('plan', i)

    def complete(self, i, requests):
        self.client.call('complete', {'elevator_id': i, 'requests': requests})

    def close(self):
        self.client.close()


class CsvGenerator:
    def __init__(self, config, path, rate, traffic_pattern='mixed'):
        self.client = Client(script='request_generator.generator_server')
        self.client.call('config', {
            'config': config, 'path': str(path.resolve()), 'rate': rate,
            'traffic_pattern': traffic_pattern,
        })
        self.active = True
        self.file = open(path, encoding='utf-8', newline='')
        self.reader = csv.DictReader(self.file)
        self.reader.fieldnames

    def advance(self, t):
        if not self.active:
            return []
        self.client.call('advance', t)
        return [dict(
            request_id=r['request_id'],
            time_s=float(r['time_s']),
            src=int(r['src']),
            dst=int(r['dst'])
        ) for r in self.reader]

    def stop(self):
        if self.active:
            self.client.call('stop')
            self.active = False
            self.file.close()
            self.client.close()
