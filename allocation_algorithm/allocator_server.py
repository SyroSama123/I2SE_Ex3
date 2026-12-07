import argparse
from allocation_algorithm.allocator import Allocator
from shared.common import validate
from shared.transport import serve

def main():
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=0); args=p.parse_args(); algorithm=None
    def handle(op,data):
        nonlocal algorithm
        if op=='config':
            validate('SimulationConfig',data); algorithm=Allocator(data); return None
        if op=='request':
            validate('Request',data); result=algorithm.allocate(data); validate('Response',result); return result
        if op=='state': validate('ElevatorState',data); return algorithm.update(data)
        if op=='plan': return algorithm.plan(data)
        if op=='complete': return algorithm.complete(data['elevator_id'],data['requests'])
        raise ValueError('Unknown operation')
    serve(handle,args.port)
if __name__=='__main__': main()
