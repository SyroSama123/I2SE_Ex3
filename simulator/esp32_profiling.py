"""Collect ESP32 core timings and host-side network observations."""

import math
import statistics
import time


def sample_ping(client, count=20):
    """Small, no-work RPCs; round trip, not one-way network delay."""
    samples = []
    for _ in range(count):
        start = time.perf_counter_ns()
        response = client.call('ping')
        samples.append((time.perf_counter_ns() - start) / 1_000_000)
        if response != 'pong':
            raise RuntimeError('Unexpected ESP32 ping response')
    ordered = sorted(samples)
    return dict(
        calls=len(samples),
        mean_ms=statistics.mean(samples),
        median_ms=statistics.median(samples),
        p95_ms=ordered[math.ceil(0.95 * len(samples)) - 1],
        min_ms=ordered[0],
        max_ms=ordered[-1],
        samples_ms=samples,
    )


class ESP32Profiler:
    def __init__(self, client):
        self.client = client
        self.before = sample_ping(client)
        if client.call('profile_start') is not True:
            raise RuntimeError('ESP32 did not start profiling')
        client.start_profile()
        self.started = time.perf_counter()

    def finish(self):
        wall_elapsed = time.perf_counter() - self.started
        # Take the RTT summary before the statistics and post-run pings.
        rpc = self.client.stop_profile()
        firmware = self.client.call('profile_finish')
        after = sample_ping(self.client)
        return dict(
            firmware=firmware,
            host_rpc=rpc,
            ping_before=self.before,
            ping_after=after,
            measured_wall_duration_s=wall_elapsed,
        )
