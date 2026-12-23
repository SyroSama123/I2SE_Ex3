"""Newline-delimited JSON RPC; contract payloads remain unchanged."""
import json, socket, subprocess, sys, os, time
from collections import defaultdict
from shared.common import ROOT


class Client:
    def __init__(
        self,
        port=None,
        script='allocation_algorithm.allocator_server',
        host='127.0.0.1',
        script_args=()
    ):
        self.process = None
        if port is None:
            self.process = subprocess.Popen(
                [sys.executable, '-u', '-m', script, *script_args],
                stdout=subprocess.PIPE,
                text=True,
                cwd=ROOT
            )
            line = self.process.stdout.readline()
            if not line:
                self.process.wait()
                self.process.stdout.close()
                raise RuntimeError('Component failed to start; see error above')
            port = int(line)
        self.sock = socket.create_connection((host, port), timeout=15)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.stream = self.sock.makefile('rwb')
        self.profile = os.environ.get('ELEVATOR_RPC_PROFILE') == '1'
        self.stats = defaultdict(lambda: [0, 0.0])

    def call(self, op, payload=None):
        start = time.perf_counter() if self.profile else 0
        self.stream.write((json.dumps({'op': op, 'payload': payload}) + '\n').encode())
        self.stream.flush()
        line = self.stream.readline()
        if not line:
            raise ConnectionError('Component disconnected')
        if self.profile:
            stat = self.stats[op]
            stat[0] += 1
            stat[1] += time.perf_counter() - start
        result = json.loads(line)
        if 'error' in result:
            raise RuntimeError(result['error'])
        return result['result']

    def close(self):
        if self.profile:
            print(f'RPC profile {self.sock.getpeername()}:', file=sys.stderr)
            for op, (count, elapsed) in sorted(self.stats.items()):
                print(f'  {op}: {count} calls, {elapsed:.3f}s total, {elapsed / count * 1000:.2f}ms mean', file=sys.stderr)
        self.stream.close()
        self.sock.close()
        if self.process:
            self.process.wait(timeout=5)
            self.process.stdout.close()


def serve(handler, port=0):
    with socket.socket() as server:
        server.bind(('127.0.0.1', port))
        server.listen(1)
        print(server.getsockname()[1], flush=True)
        conn, _ = server.accept()
        conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        with conn, conn.makefile('rwb') as stream:
            for line in stream:
                try:
                    msg = json.loads(line)
                    result = {'result': handler(msg['op'], msg['payload'])}
                except Exception as exc:
                    result = {'error': str(exc)}
                stream.write((json.dumps(result) + '\n').encode())
                stream.flush()
