"""TCP/JSON transport adapter; all allocation decisions execute in native C++."""
import argparse, subprocess, os, shlex, json
from pathlib import Path
from allocation_algorithm.discovery import available_algorithms
from shared.common import validate, floors
from shared.transport import serve

def main():
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=0); p.add_argument('--algorithm',choices=available_algorithms(),default='alg_1'); args=p.parse_args()
    root=Path(__file__).parent/'native'; name='elevator_allocator'+('.exe' if os.name=='nt' else '')
    exe=next((x for x in [root/'build'/name,root/'build'/'Release'/name] if x.exists()),None)
    if exe is None: raise SystemExit('Build native allocator first: cmake -S allocation_algorithm/native -B allocation_algorithm/native/build; cmake --build allocation_algorithm/native/build --config Release')
    with subprocess.Popen([str(exe)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True,encoding='utf-8') as proc:
        def call(op,*args):
            proc.stdin.write(' '.join([op,*[json.dumps(x,ensure_ascii=False) if isinstance(x,str) else str(x) for x in args]])+'\n'); proc.stdin.flush()
            line=proc.stdout.readline().strip()
            if not line.startswith('ok'): raise RuntimeError(line or 'Native allocator disconnected')
            return iter(shlex.split(line)[1:])
        def encode(s): return s.encode("utf-8").hex()
        def decode(s): return bytes.fromhex(s).decode("utf-8")
        def jobs(it): return [dict(request_id=decode(next(it)),time_s=float(next(it)),src=int(next(it)),dst=int(next(it))) for _ in range(int(next(it)))]
        def handle(op,d):
            if op=='config':
                validate('SimulationConfig',d); call('select',args.algorithm); call('reset')
                for e in d['building']['elevators']:
                    fs=floors(e['floors']); call('add',encode(e['id']),e['initial_floor'],min(e['max_persons'],max(1,int(e['max_weight_kg']//75))),e['max_speed_floors_per_s'],e['acceleration_floors_per_s2'],e['door_open_s']+e['door_close_s'],e['boarding_time_s']['mean'],len(fs),*fs)
            elif op=='algorithm': return args.algorithm
            elif op=='dynamic_boarding': return next(call(op))=='1'
            elif op=='request':
                validate('Request',d); return dict(request_id=d['request_id'],elevator_id=decode(next(call(op,encode(d['request_id']),d['time_s'],d['src'],d['dst']))))
            elif op=='state': call(op,encode(d['elevator_id']),d['floor'],len(d['queue']))
            elif op=='complete': call(op,encode(d['elevator_id']),*[encode(r['request_id']) for r in d['requests']])
            elif op=='plan':
                it=call(op,encode(d)); return [[int(next(it)),jobs(it),jobs(it)] for _ in range(int(next(it)))]
            elif op=='boarding':
                it=call(op,encode(d['elevator_id']),d['floor'],d['time_s']); return [jobs(it),jobs(it)]
            else: raise ValueError('Unknown operation')
        try: serve(handle,args.port)
        finally: proc.stdin.close()
if __name__=='__main__': main()
