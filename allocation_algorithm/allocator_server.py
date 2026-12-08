import argparse
from allocation_algorithm.discovery import available_algorithms, load_algorithm
from shared.common import validate
from shared.transport import serve

def main():
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=0); p.add_argument("--algorithm", choices=available_algorithms(), default="alg_1"); args=p.parse_args(); algorithm=None
    Allocator=load_algorithm(args.algorithm)
    def handle(op,data):
        nonlocal algorithm
        if op=='config':
            validate('SimulationConfig',data); algorithm=Allocator(data); return None
        if op=='request':
            validate('Request',data); result=algorithm.allocate(data); validate('Response',result); return result
        if op=='state': validate('ElevatorState',data); return algorithm.update(data)
        if op=='dynamic_boarding': return callable(getattr(algorithm, 'boarding', None))
        if op=='boarding': return algorithm.boarding(data['elevator_id'],data['floor'],data['time_s'])
        if op=='plan': return algorithm.plan(data)
        if op=='complete': return algorithm.complete(data['elevator_id'],data['requests'])
        raise ValueError('Unknown operation')
    serve(handle,args.port)
if __name__=='__main__': main()
