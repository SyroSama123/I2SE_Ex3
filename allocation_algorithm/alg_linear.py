"""Shabbat elevator: fixed cyclic stops, independent of passenger demand.
Uses the simulator boarding RPC.
Only configured service floors may be visited.
"""
from shared.common import floors


class Allocator:
    def __init__(self, config):
        self.spec = {e['id']: e for e in config['building']['elevators']}
        self.served = {i: floors(e['floors']) for i, e in self.spec.items()}
        self.index = {i: fs.index(self.spec[i]['initial_floor']) for i, fs in self.served.items()}
        self.direction = {i: (-1 if self.index[i] == len(self.served[i]) - 1 else 1)
                          for i in self.spec}
        self.first = set(self.spec)
        self.waiting = {i: [] for i in self.spec}
        self.onboard = {i: [] for i in self.spec}
        self.ids = list(self.spec)
        self.next_car = 0

    def update(self, state):
        pass

    def allocate(self, request):
        for _ in self.ids:
            i = self.ids[self.next_car]
            self.next_car = (self.next_car + 1) % len(self.ids)
            if {request['src'], request['dst']} <= set(self.served[i]):
                self.waiting[i].append(request)
                return dict(request_id=request['request_id'], elevator_id=i)
        raise ValueError('No compatible elevator')

    def plan(self, i):
        fs = self.served[i]
        if i in self.first:
            self.first.remove(i)
        elif len(fs) > 1:
            self.index[i] += self.direction[i]
        k = self.index[i]
        if k == len(fs)-1:
            self.direction[i] = -1
        elif k == 0:
            self.direction[i] = 1
        # Always return exactly one mandatory stop, even with no requests.
        return [(fs[k], [], [])]

    def boarding(self, i, floor, time_s):
        drop = [r for r in self.onboard[i] if r['dst'] == floor]
        self.onboard[i] = [r for r in self.onboard[i] if r['dst'] != floor]
        e = self.spec[i]
        capacity = min(e['max_persons'], int(e['max_weight_kg'] // min(75, e['max_weight_kg'])))
        pick = [r for r in self.waiting[i] if r['src'] == floor
                and r['time_s'] <= time_s + 1e-9
                and (r['dst'] - floor) * self.direction[i] > 0][:max(0, capacity-len(self.onboard[i]))]
        self.onboard[i].extend(pick)
        ids = {r['request_id'] for r in pick}
        self.waiting[i] = [r for r in self.waiting[i] if r['request_id'] not in ids]
        return [drop, pick]

    def complete(self, i, requests):
        pass
