import csv
import json
import math
import random
import statistics
from shared.common import OUTPUT_FIELDS, validate
from simulator.interfaces import RemoteAllocator, CsvGenerator
from simulator.research import write_json


class Car:
    def __init__(self, e):
        self.e = e
        self.id = e['id']
        self.pos = self.start = e['initial_floor']
        self.plan = []
        self.phase = 'idle'
        self.until = 0
        self.begin = 0
        self.on = []
        self.last = self.pos

    def move(self, t):
        self.start = self.pos
        self.begin = t
        self.target = self.plan[0][0]
        d = abs(self.target - self.start)
        a = self.e['acceleration_floors_per_s2']
        v = self.e['max_speed_floors_per_s']
        self.ramp = min(v / a, math.sqrt(d / a))
        self.cruise = max(0, (d - a * self.ramp ** 2) / (a * self.ramp)) if d else 0
        self.duration = 2 * self.ramp + self.cruise
        self.until = t + self.duration
        self.phase = 'moving'

    def position(self, t):
        x = max(0, min(t - self.begin, self.duration))
        a = self.e['acceleration_floors_per_s2']
        r = self.ramp
        d = abs(self.target - self.start)
        # Integrate acceleration, constant speed, then deceleration.
        if x < r:
            dist = 0.5 * a * x * x
        elif x > r + self.cruise:
            dist = d - 0.5 * a * (self.duration - x) ** 2
        else:
            dist = 0.5 * a * r * r + a * r * (x - r)
        self.pos = self.start + math.copysign(dist, self.target - self.start)
        self.last = math.floor(self.pos + 1e-09) if self.target >= self.start else math.ceil(self.pos - 1e-09)


class Simulator:
    def __init__(
        self,
        config,
        folder,
        rate=0.18,
        host='127.0.0.1',
        port=None,
        algorithm='alg_1',
        generator=None,
        optimize_esp32=False,
        allocator=None,
    ):
        self.t = 0
        self.rng = random.Random(config['seed'])
        self.cars = [Car(e) for e in config['building']['elevators']]
        self.algorithm = allocator if allocator is not None else RemoteAllocator(
            config,
            host,
            port,
            algorithm,
            select_remote=bool(port is not None and optimize_esp32)
        )
        self.algorithm_name = algorithm if port is None else f'external:{host}:{port}'
        self.generator = generator if generator is not None else CsvGenerator(config, folder / 'requests.csv', rate)
        self.waiting = {}
        self.events = []
        self.stops = []
        self.folder = folder
        self.done = False
        self.esp32_profiler = None
        self.total_wait_s = 0.0
        self.picked_up = 0
        self.dynamic_boarding = self.algorithm.client.call('dynamic_boarding')
        # Skip redundant RPCs for ESP32; committed routes also need queue length updates.
        self.optimize_esp32 = optimize_esp32
        self.standby = algorithm.startswith('alg_standby_')
        self.hybrid = algorithm in (
            'alg_adaptive',
            'alg_nn_adaptive',
            'alg_nn_traffic',
            'alg_hybrid_insertion',
            'alg_hybrid_look',
            'alg_age_adaptive',
            'alg_age_look',
            'alg_soft_age_adaptive',
            'alg_soft_age_look',
        )
        self.clean_standby = algorithm in ('alg_standby_clean', 'alg_standby_look')
        self.advanced = self.standby or algorithm in ('alg_eta', 'alg_insertion')
        self.last_sent_queue = {car.id: 0 for car in self.cars}
        self.last_sent_floor = {car.id: car.last for car in self.cars}
        self.empty_plans = set()
        self.pickup_times = {}
        self.wait_samples = []
        self.ride_samples = []
        self.journey_samples = []
        self.diagnostics = (folder / 'diagnostics.csv').open('w', newline='', encoding='utf-8')
        self.diag = csv.writer(self.diagnostics)
        self.diag.writerow([
            'time_s',
            'elevator_id',
            'event',
            'position',
            'phase',
            'direction',
            'onboard',
            'assigned_waiting',
            'route_stops',
            'target_floor'
        ])
        self.diag_last = {}
        self.diag_next = 0

    def diagnostic(self, car, event):
        direction = (1 if car.target > car.start else -1 if car.target < car.start else 0) if car.phase == 'moving' else 0
        self.diag.writerow([
            round(self.t, 6), car.id, event, car.pos, car.phase, direction, len(car.on),
            sum(elevator_id == car.id for request, elevator_id in self.waiting.values()), len(car.plan),
            car.plan[0][0] if car.plan else '',
        ])

    def close_diagnostics(self):
        self.diagnostics.close()

    def log(self, request, elevator_id, event, floor, at=None):
        row = dict(
            request,
            time_s=request['time_s'] if event == 'ASSIGN' else self.t if at is None else at,
            elevator_id=elevator_id,
            event=event,
            floor=floor
        )
        validate('OutputCsvRow', row)
        self.events.append(row)
        if event == 'PICKUP':
            self.total_wait_s += row['time_s'] - request['time_s']
            self.picked_up += 1
            self.pickup_times[request['request_id']] = row['time_s']
            self.wait_samples.append(row['time_s'] - request['time_s'])
        elif event == 'DROPOFF':
            self.ride_samples.append(row['time_s'] - self.pickup_times.pop(request['request_id']))
            self.journey_samples.append(row['time_s'] - request['time_s'])

    @property
    def average_waiting_time(self):
        return self.total_wait_s / self.picked_up if self.picked_up else None

    def state(self, car):
        if (
            self.optimize_esp32
            and self.last_sent_floor[car.id] == car.last
            and (not self.advanced or self.last_sent_queue[car.id] == len(car.plan))
        ):
            return
        state = dict(
            elevator_id=car.id, time_s=self.t, floor=car.last,
            queue=[p[0] for p in car.plan], persons=len(car.on),
            load_kg=len(car.on) * min(75, car.e['max_weight_kg']),
        )
        self.algorithm.update(state)
        self.last_sent_floor[car.id] = car.last
        self.last_sent_queue[car.id] = len(car.plan)

    def stop(self):
        if self.generator.active:
            self.generator.stop()

    def step(self, dt=0.05):
        if self.done:
            return
        self.t += dt
        for request in self.generator.advance(self.t):
            validate('Request', request)
            response = self.algorithm.allocate(request)
            validate('Response', response)
            elevator_id = response['elevator_id']
            self.waiting[request['request_id']] = (request, elevator_id)
            self.log(request, elevator_id, 'ASSIGN', request['src'])
            self.empty_plans.discard(elevator_id)
            if self.standby:
                self.empty_plans.clear()
        for car in self.cars:
            if (
                car.phase == 'idle'
                and (not self.standby or self.generator.active or self.waiting or car.on)
                and (not self.dynamic_boarding or self.generator.active
                     or self.waiting or any(car.on for car in self.cars))
            ):
                if not self.optimize_esp32 or car.id not in self.empty_plans:
                    car.plan = self.algorithm.plan(car.id)
                    if car.plan:
                        car.reposition = (
                            self.standby and not car.plan[0][1] and not car.plan[0][2]
                            and (not self.dynamic_boarding or (
                                not car.on and not any(elevator_id == car.id for request, elevator_id in self.waiting.values())
                            ))
                        )
                        car.move(self.t)
                        self.diagnostic(car, 'standby_start' if car.reposition else 'move_start')
                    elif self.optimize_esp32:
                        self.empty_plans.add(car.id)
            if car.phase == 'moving':
                car.position(self.t)
            while car.phase != 'idle' and car.until <= self.t + 1e-09:
                t = car.until
                floor, drop, pick = car.plan[0]
                if car.phase == 'moving':
                    car.pos = car.last = floor
                    # Record each actual arrival, including empty stops and
                    # door-free standby arrivals. Keep passenger events unchanged.
                    opens_doors = not (self.clean_standby and car.reposition)
                    self.stops.append({
                        'time_s': t,
                        'elevator_id': car.id,
                        'floor': floor,
                        'opens_doors': int(opens_doors),
                    })
                    if not opens_doors:
                        car.plan.pop(0)
                        car.phase = 'idle'
                        self.diagnostic(car, 'standby_arrival')
                    else:
                        car.phase = 'opening'
                        car.until = t + car.e['door_open_s']
                elif car.phase == 'opening':
                    if self.dynamic_boarding:
                        drop, pick = self.algorithm.boarding(car.id, floor, t)
                        car.plan[0] = [floor, drop, pick]
                    for request in drop:
                        self.log(request, car.id, 'DROPOFF', floor, t)
                    for request in pick:
                        self.log(request, car.id, 'PICKUP', floor, t)
                    handling = car.e['boarding_time_s']
                    car.until = t + sum((max(handling['min'], self.rng.gauss(handling['mean'], handling['std'])) for _ in drop + pick))
                    car.phase = 'boarding'
                elif car.phase == 'boarding':
                    for request in drop:
                        car.on.remove(request)
                    if drop or not self.optimize_esp32:
                        self.algorithm.complete(car.id, drop)
                    for request in pick:
                        self.waiting.pop(request['request_id'])
                        car.on.append(request)
                    car.phase = 'closing'
                    car.until = t + car.e['door_close_s']
                else:
                    car.plan.pop(0)
                    if car.plan:
                        car.reposition = False
                        car.move(t)
                    else:
                        car.phase = 'idle'
            self.state(car)
            signature = (car.phase, len(car.on), car.plan[0][0] if car.plan else None)
            if self.diag_last.get(car.id) != signature:
                self.diagnostic(car, 'change')
                self.diag_last[car.id] = signature
            elif self.t >= self.diag_next:
                self.diagnostic(car, 'sample')
        if self.t >= self.diag_next:
            self.diag_next = self.t + 1
        if not self.generator.active and (not self.waiting) and all((car.phase == 'idle' and (not car.on) for car in self.cars)):
            with open(self.folder / 'output.csv', 'w', newline='', encoding='utf-8') as f:
                w = csv.DictWriter(f, OUTPUT_FIELDS)
                w.writeheader()
                w.writerows(sorted(self.events, key=lambda request: request['time_s']))
            with (self.folder / 'stops.csv').open('w', newline='', encoding='utf-8') as f:
                writer = csv.DictWriter(f, ['time_s', 'elevator_id', 'floor', 'opens_doors'])
                writer.writeheader()
                writer.writerows(sorted(self.stops, key=lambda stop: stop['time_s']))
            with open(self.folder / 'benchmark.json', 'w', encoding='utf-8') as f:
                json.dump(
                    dict(
                        algorithm=self.algorithm_name,
                        average_waiting_time_s=self.average_waiting_time,
                        passengers_picked_up=self.picked_up,
                        total_waiting_time_s=self.total_wait_s,
                        simulation_duration_s=self.t,
                        passengers_dropped_off=len(self.journey_samples),
                        average_riding_time_s=statistics.mean(self.ride_samples) if self.ride_samples else None,
                        average_journey_time_s=statistics.mean(self.journey_samples) if self.journey_samples else None,
                        total_journey_time_s=sum(self.journey_samples),
                        maximum_waiting_time_s=max(self.wait_samples, default=None),
                        p95_waiting_time_s=(
                            sorted(self.wait_samples)[math.ceil(0.95 * len(self.wait_samples)) - 1]
                            if self.wait_samples else None
                        ),
                    ),
                    f,
                    indent=2
                )
                f.write('\n')
            if self.hybrid:
                with open(self.folder / 'policy_stats.json', 'w', encoding='utf-8') as f:
                    json.dump(self.algorithm.client.call('policy_stats'), f, indent=2)
                    f.write('\n')
            if self.esp32_profiler is not None:
                write_json(
                    self.folder / 'esp32_profile.json',
                    self.esp32_profiler.finish(),
                )
            self.close_diagnostics()
            self.done = True
            self.algorithm.close()
