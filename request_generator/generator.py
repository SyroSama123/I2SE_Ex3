"""Seeded arrivals and configurable destination traffic patterns."""

import csv
import random

from shared.common import floors, REQUEST_FIELDS


TRAFFIC_PATTERNS = ("mixed", "uniform", "up_peak", "down_peak")
PEAK_SHARE = 0.8


class RequestGenerator:
    def __init__(self, config, path, rate=0.18, traffic_pattern="mixed"):
        if traffic_pattern not in TRAFFIC_PATTERNS:
            raise ValueError(f"Unknown traffic pattern: {traffic_pattern}")

        self.rng = random.Random(config["seed"])
        self.rate = rate
        self.traffic_pattern = traffic_pattern
        self.n = 0
        self.active = True
        building = config["building"]
        # Keep the historical default when no lobby was specified.
        # Peak modes instead use the lowest building floor as a fallback.
        self.lobby = building.get("metadata", {}).get(
            "lobby_floor",
            0 if traffic_pattern == "mixed" else min(floors(building["floors"])),
        )

        # Only generate trips that at least one car can serve directly.
        self.pairs = sorted({
            (source, destination)
            for elevator in building["elevators"]
            for source in floors(elevator["floors"])
            for destination in floors(elevator["floors"])
            if source != destination
        })
        self.weights = self._prepare_weights()

        self.file = open(path, "w", newline="", encoding="utf-8")
        self.writer = csv.DictWriter(self.file, REQUEST_FIELDS)
        self.writer.writeheader()
        self.file.flush()
        self.next = self.rng.expovariate(rate) if self.pairs else float("inf")

    def traffic_weight(self, source, destination, phase):
        """Historical mixed traffic: lobby weighting changes every 120 seconds."""
        if phase == 0:
            lobby_trip = source == self.lobby
        elif phase == 2:
            lobby_trip = destination == self.lobby
        else:
            lobby_trip = source == self.lobby or destination == self.lobby
        return 5 if lobby_trip else 1

    def _prepare_weights(self):
        if self.traffic_pattern == "mixed":
            return [
                [self.traffic_weight(source, destination, phase)
                 for source, destination in self.pairs]
                for phase in range(3)
            ]

        if self.traffic_pattern == "uniform":
            return [[1] * len(self.pairs)]

        # Peak modes give approximately 80% of requests to the selected
        # class rather than multiplying individual pair weights. This
        # keeps the expected share independent of the number of floors.
        preferred = [
            source == self.lobby if self.traffic_pattern == "up_peak"
            else destination == self.lobby
            for source, destination in self.pairs
        ]
        preferred_count = sum(preferred)
        other_count = len(preferred) - preferred_count

        # A valid building might have no car serving the lobby, or all
        # feasible trips might be in one class. Sample available pairs.
        if not preferred_count or not other_count:
            return [[1] * len(self.pairs)]

        return [[
            PEAK_SHARE / preferred_count if flag
            else (1 - PEAK_SHARE) / other_count
            for flag in preferred
        ]]

    def advance(self, time):
        batch = []
        while self.active and self.next <= time:
            phase = int(self.next // 120) % 3 if self.traffic_pattern == "mixed" else 0
            # Each choice uses one RNG draw, preserving the historical
            # mixed stream and aligning arrival timestamps across patterns.
            source, destination = self.rng.choices(self.pairs, self.weights[phase])[0]
            self.n += 1
            request = dict(
                request_id=f"R{self.n:08}", time_s=self.next,
                src=source, dst=destination,
            )
            self.writer.writerow(request)
            self.file.flush()
            batch.append(request)
            self.next += self.rng.expovariate(self.rate)
        return batch

    def stop(self):
        self.active = False
        self.file.close()
