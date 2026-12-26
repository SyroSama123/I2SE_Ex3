from request_generator.generator import RequestGenerator
from shared.transport import serve
from pathlib import Path


def main():
    generator = None

    def handle(op, data):
        nonlocal generator
        if op == 'config':
            generator = RequestGenerator(
                data['config'], Path(data['path']), data['rate'],
                traffic_pattern=data.get('traffic_pattern', 'mixed'),
            )
            return None
        if op == 'advance':
            generator.advance(data)
            return None
        if op == 'stop':
            generator.stop()
            return None
        raise ValueError('Unknown operation')
    serve(handle)
if __name__ == '__main__':
    main()
