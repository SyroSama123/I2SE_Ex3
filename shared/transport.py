"""Newline-delimited JSON RPC; contract payloads remain unchanged."""

import json
import os
import socket
import subprocess
import sys
import time
from collections import defaultdict

from shared.common import ROOT


class RpcTiming:
    """Constant-space host-side round-trip measurements."""

    def __init__(self):
        self.count = 0
        self.total_ns = 0
        self.min_ns = None
        self.max_ns = 0

    def record(self, elapsed_ns):
        self.count += 1
        self.total_ns += elapsed_ns
        self.min_ns = elapsed_ns if self.min_ns is None else min(self.min_ns, elapsed_ns)
        self.max_ns = max(self.max_ns, elapsed_ns)

    def summary(self):
        return dict(
            calls=self.count,
            total_ms=self.total_ns / 1_000_000,
            mean_ms=self.total_ns / self.count / 1_000_000 if self.count else None,
            min_ms=self.min_ns / 1_000_000 if self.count else None,
            max_ms=self.max_ns / 1_000_000 if self.count else None,
        )


class Client:
    def __init__(
        self,
        port=None,
        script='allocation_algorithm.allocator_server',
        host='127.0.0.1',
        script_args=(),
    ):
        self.process = None
        if port is None:
            self.process = subprocess.Popen(
                [sys.executable, '-u', '-m', script, *script_args],
                stdout=subprocess.PIPE,
                text=True,
                cwd=ROOT,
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
        self.stats = defaultdict(RpcTiming)

    def start_profile(self):
        self.stats.clear()
        self.profile = True

    def profile_summary(self):
        return {op: timing.summary() for op, timing in sorted(self.stats.items())}

    def stop_profile(self):
        summary = self.profile_summary()
        self.profile = False
        return summary

    def call(self, op, payload=None):
        start = time.perf_counter_ns() if self.profile else 0
        self.stream.write((json.dumps({'op': op, 'payload': payload}) + '\n').encode())
        self.stream.flush()
        line = self.stream.readline()
        if not line:
            raise ConnectionError('Component disconnected')
        if self.profile:
            self.stats[op].record(time.perf_counter_ns() - start)
        result = json.loads(line)
        if 'error' in result:
            raise RuntimeError(result['error'])
        return result['result']

    def close(self):
        if self.profile:
            print(f'RPC profile {self.sock.getpeername()}:', file=sys.stderr)
            for op, stats in self.profile_summary().items():
                print(
                    f'  {op}: {stats["calls"]} calls, '
                    f'{stats["total_ms"] / 1000:.3f}s total, '
                    f'{stats["mean_ms"]:.2f}ms mean',
                    file=sys.stderr,
                )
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
