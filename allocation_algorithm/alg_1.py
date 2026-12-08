from shared.common import floors
class Allocator:
    """FIFO trips, with batching of consecutive requests sharing an origin."""
    def __init__(self,config):
        self.spec={e['id']:e for e in config['building']['elevators']}; self.states={i:dict(floor=e['initial_floor'],queue=[],persons=0) for i,e in self.spec.items()}; self.jobs={i:[] for i in self.spec}
    def update(self,state): self.states[state['elevator_id']]=state
    def allocate(self,r):
        candidates=[i for i,e in self.spec.items() if {r['src'],r['dst']}<=set(floors(e['floors']))]
        def score(i):
            s=self.states[i]; q=self.jobs[i]; e=self.spec[i]; p=s['floor']; cost=0
            for job in q:
                cost+=abs(p-job['src'])+abs(job['src']-job['dst'])+2; p=job['dst']
            return (cost+abs(p-r['src']))/e['max_speed_floors_per_s'],i
        i=min(candidates,key=score); self.jobs[i].append(r); return dict(request_id=r['request_id'],elevator_id=i)
    def plan(self,i):
        q=self.jobs[i]
        if not q:return []
        e=self.spec[i]; cap=min(e['max_persons'],max(1,int(e['max_weight_kg']//75)))
        batch=[]
        for r in q:
            if r['src']!=q[0]['src'] or len(batch)>=cap:break
            batch.append(r)
        return [(batch[0]['src'],[],batch)]+[(d,[r for r in batch if r['dst']==d],[]) for d in sorted({r['dst'] for r in batch},key=lambda d:(abs(d-batch[0]['src']),d))]
    def complete(self,i,requests):
        ids={r['request_id'] for r in requests}; self.jobs[i]=[r for r in self.jobs[i] if r['request_id'] not in ids]
