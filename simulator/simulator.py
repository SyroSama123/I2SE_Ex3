import csv, json, math, random, statistics
from shared.common import OUTPUT_FIELDS,validate
from simulator.interfaces import RemoteAllocator, CsvGenerator
class Car:
    def __init__(self,e):
        self.e=e; self.id=e['id']; self.pos=self.start=e['initial_floor']; self.plan=[]; self.phase='idle'; self.until=0; self.begin=0; self.on=[]; self.last=self.pos
    def move(self,t):
        self.start=self.pos; self.begin=t; self.target=self.plan[0][0]; d=abs(self.target-self.start); a=self.e['acceleration_floors_per_s2']; v=self.e['max_speed_floors_per_s']; self.ramp=min(v/a,math.sqrt(d/a)); self.cruise=max(0,(d-a*self.ramp**2)/(a*self.ramp)) if d else 0; self.duration=2*self.ramp+self.cruise; self.until=t+self.duration; self.phase='moving'
    def position(self,t):
        x=max(0,min(t-self.begin,self.duration)); a=self.e['acceleration_floors_per_s2']; r=self.ramp; d=abs(self.target-self.start)
        dist=.5*a*x*x if x<r else d-.5*a*(self.duration-x)**2 if x>r+self.cruise else .5*a*r*r+a*r*(x-r)
        self.pos=self.start+math.copysign(dist,self.target-self.start); self.last=math.floor(self.pos+1e-9) if self.target>=self.start else math.ceil(self.pos-1e-9)
class Simulator:
    def __init__(self,c,folder,rate=.18,host="127.0.0.1",port=None, algorithm="alg_1", generator=None, optimize_esp32=False):
        self.t=0; self.rng=random.Random(c['seed']); self.cars=[Car(e) for e in c['building']['elevators']]; self.algorithm=RemoteAllocator(c,host,port,algorithm,select_remote=bool(port is not None and optimize_esp32)); self.algorithm_name=algorithm if port is None else f"external:{host}:{port}"; self.generator=generator if generator is not None else CsvGenerator(c,folder/'requests.csv',rate); self.waiting={}; self.events=[]; self.folder=folder; self.done=False; self.total_wait_s=0.0; self.picked_up=0; self.dynamic_boarding = self.algorithm.client.call("dynamic_boarding")
        # Only the known ESP32 alg_1 implementation uses floor-only state and demand-driven plans.
        self.optimize_esp32 = optimize_esp32
        self.standby = algorithm.startswith("alg_standby_")
        self.clean_standby = algorithm in ("alg_standby_clean", "alg_standby_look")
        self.advanced = self.standby or algorithm in ("alg_eta", "alg_insertion")
        self.last_sent_queue = {c.id: 0 for c in self.cars}
        self.last_sent_floor = {c.id: c.last for c in self.cars}
        self.empty_plans = set()
        self.pickup_times = {}
        self.wait_samples = []
        self.ride_samples = []
        self.journey_samples = []
        self.diagnostics = (folder/"diagnostics.csv").open("w",newline="",encoding="utf-8")
        self.diag = csv.writer(self.diagnostics)
        self.diag.writerow(["time_s","elevator_id","event","position","phase","direction","onboard","assigned_waiting","route_stops","target_floor"])
        self.diag_last = {}
        self.diag_next = 0
    def diagnostic(self,c,event):
        direction = (1 if c.target>c.start else -1 if c.target<c.start else 0) if c.phase=="moving" else 0
        self.diag.writerow([round(self.t,6),c.id,event,c.pos,c.phase,direction,len(c.on),sum(i==c.id for r,i in self.waiting.values()),len(c.plan),c.plan[0][0] if c.plan else ""])
    def close_diagnostics(self):
        self.diagnostics.close()
    def log(self,r,i,event,floor,at=None):
        row=dict(r,time_s=r['time_s'] if event=='ASSIGN' else (self.t if at is None else at),elevator_id=i,event=event,floor=floor); validate('OutputCsvRow',row); self.events.append(row)
        if event=='PICKUP':
            self.total_wait_s += row['time_s'] - r['time_s']
            self.picked_up += 1
            self.pickup_times[r['request_id']] = row['time_s']
            self.wait_samples.append(row['time_s'] - r['time_s'])
        elif event == 'DROPOFF':
            self.ride_samples.append(row['time_s'] - self.pickup_times.pop(r['request_id']))
            self.journey_samples.append(row['time_s'] - r['time_s'])
    @property
    def average_waiting_time(self):
        return self.total_wait_s / self.picked_up if self.picked_up else None
    def state(self,c):
        if self.optimize_esp32 and self.last_sent_floor[c.id] == c.last and (not self.advanced or self.last_sent_queue[c.id] == len(c.plan)):
            return
        s=dict(elevator_id=c.id,time_s=self.t,floor=c.last,queue=[p[0] for p in c.plan],persons=len(c.on),load_kg=len(c.on)*min(75,c.e['max_weight_kg'])); self.algorithm.update(s)
        self.last_sent_floor[c.id] = c.last
        self.last_sent_queue[c.id] = len(c.plan)
    def stop(self):
        if self.generator.active:self.generator.stop()
    def step(self,dt=.05):
        if self.done:return
        self.t+=dt
        for r in self.generator.advance(self.t):
            validate('Request',r); response=self.algorithm.allocate(r); validate('Response',response); i=response['elevator_id']; self.waiting[r['request_id']]=(r,i); self.log(r,i,'ASSIGN',r['src'])
            self.empty_plans.discard(i)
            if self.standby: self.empty_plans.clear()
        for c in self.cars:
            if c.phase=='idle' and (not self.standby or self.generator.active or self.waiting or c.on) and (not self.dynamic_boarding or self.generator.active or self.waiting or any(car.on for car in self.cars)):
                if not self.optimize_esp32 or c.id not in self.empty_plans:
                    c.plan=self.algorithm.plan(c.id)
                    if c.plan:
                        c.reposition = self.standby and not c.plan[0][1] and not c.plan[0][2] and (not self.dynamic_boarding or (not c.on and not any(i==c.id for r,i in self.waiting.values())))
                        c.move(self.t)
                        self.diagnostic(c,"standby_start" if c.reposition else "move_start")
                    elif self.optimize_esp32:self.empty_plans.add(c.id)
            if c.phase=='moving':c.position(self.t)
            while c.phase!='idle' and c.until<=self.t+1e-9:
                t=c.until; floor,drop,pick=c.plan[0]
                if c.phase=='moving':
                    c.pos=c.last=floor
                    if self.clean_standby and c.reposition:
                        c.plan.pop(0); c.phase='idle'; self.diagnostic(c,'standby_arrival')
                    else:
                        c.phase='opening'; c.until=t+c.e['door_open_s']
                elif c.phase=='opening':
                    if self.dynamic_boarding:
                        drop,pick=self.algorithm.boarding(c.id,floor,t)
                        c.plan[0]=[floor,drop,pick]
                    for r in drop:self.log(r,c.id,'DROPOFF',floor,t)
                    for r in pick:self.log(r,c.id,'PICKUP',floor,t)
                    b=c.e['boarding_time_s']; c.until=t+sum(max(b['min'],self.rng.gauss(b['mean'],b['std'])) for _ in drop+pick); c.phase='boarding'
                elif c.phase=='boarding':
                    for r in drop:c.on.remove(r)
                    if drop or not self.optimize_esp32:
                        self.algorithm.complete(c.id,drop)
                    for r in pick:self.waiting.pop(r['request_id']); c.on.append(r)
                    c.phase='closing'; c.until=t+c.e['door_close_s']
                else:
                    c.plan.pop(0)
                    if c.plan:
                        c.reposition=False; c.move(t)
                    else:c.phase='idle'
            self.state(c)
            signature=(c.phase,len(c.on),c.plan[0][0] if c.plan else None)
            if self.diag_last.get(c.id)!=signature:
                self.diagnostic(c,"change"); self.diag_last[c.id]=signature
            elif self.t>=self.diag_next: self.diagnostic(c,"sample")
        if self.t>=self.diag_next: self.diag_next=self.t+1
        if not self.generator.active and not self.waiting and all(c.phase=='idle' and not c.on for c in self.cars):
            with open(self.folder/'output.csv','w',newline='',encoding='utf-8') as f:
                w=csv.DictWriter(f,OUTPUT_FIELDS); w.writeheader(); w.writerows(sorted(self.events,key=lambda r:r['time_s']))
            with open(self.folder/'benchmark.json','w',encoding='utf-8') as f:
                json.dump(dict(algorithm=self.algorithm_name, average_waiting_time_s=self.average_waiting_time,
                               passengers_picked_up=self.picked_up,
                               total_waiting_time_s=self.total_wait_s,
                               simulation_duration_s=self.t,
                               passengers_dropped_off=len(self.journey_samples),
                               average_riding_time_s=statistics.mean(self.ride_samples) if self.ride_samples else None,
                               average_journey_time_s=statistics.mean(self.journey_samples) if self.journey_samples else None,
                               total_journey_time_s=sum(self.journey_samples),
                               maximum_waiting_time_s=max(self.wait_samples, default=None),
                               p95_waiting_time_s=sorted(self.wait_samples)[math.ceil(.95*len(self.wait_samples))-1] if self.wait_samples else None),f,indent=2)
                f.write('\n')
            self.close_diagnostics()
            self.done=True; self.algorithm.close()
