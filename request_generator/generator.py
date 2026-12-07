import csv, random
from shared.common import floors, REQUEST_FIELDS
class RequestGenerator:
    def __init__(self,config,path,rate=.18):
        self.rng=random.Random(config['seed']); self.rate=rate; self.n=0; self.active=True
        b=config['building']; self.lobby=b.get('metadata',{}).get('lobby_floor',0)
        self.pairs=sorted({(a,z) for e in b['elevators'] for a in floors(e['floors']) for z in floors(e['floors']) if a!=z})
        self.file=open(path,'w',newline='',encoding='utf-8'); self.writer=csv.DictWriter(self.file,REQUEST_FIELDS); self.writer.writeheader(); self.file.flush()
        self.next=self.rng.expovariate(rate) if self.pairs else float('inf')
    def advance(self,t):
        out=[]
        while self.active and self.next<=t:
            phase=int(self.next//120)%3
            weights=[(5 if (a==self.lobby if phase==0 else z==self.lobby if phase==2 else a==self.lobby or z==self.lobby) else 1) for a,z in self.pairs]
            a,z=self.rng.choices(self.pairs,weights)[0]; self.n+=1
            r=dict(request_id=f'R{self.n:08}',time_s=self.next,src=a,dst=z); self.writer.writerow(r); self.file.flush(); out.append(r); self.next+=self.rng.expovariate(self.rate)
        return out
    def stop(self):
        self.active=False; self.file.close()
