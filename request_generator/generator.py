"""Seeded passenger arrivals with alternating traffic patterns."""
import csv
import random

from shared.common import floors, REQUEST_FIELDS


class RequestGenerator:
    def __init__(self, config, path, rate=0.18):
        self.rng = random.Random(config["seed"])
        self.rate = rate
        self.n = 0
        self.active = True
        building = config["building"]
        self.lobby = building.get("metadata", {}).get("lobby_floor", 0)
        # Only generate trips that at least one car can serve directly.
        self.pairs = sorted({
            (source, destination)
            for elevator in building["elevators"]
            for source in floors(elevator["floors"])
            for destination in floors(elevator["floors"])
            if source != destination
        })
        self.file = open(path, "w", newline="", encoding="utf-8")
        self.writer = csv.DictWriter(self.file, REQUEST_FIELDS)
        self.writer.writeheader()
        self.file.flush()
        self.next = self.rng.expovariate(rate) if self.pairs else float("inf")

    def traffic_weight(self, source, destination, phase):
        if phase == 0:
            lobby_trip = source == self.lobby
        elif phase == 2:
            lobby_trip = destination == self.lobby
        else:
            lobby_trip = source == self.lobby or destination == self.lobby
        return 5 if lobby_trip else 1

    def advance(self, time):
        batch = []
        while self.active and self.next <= time:
            phase = int(self.next // 120) % 3
            weights = [
                self.traffic_weight(source, destination, phase)
                for source, destination in self.pairs
            ]
            source, destination = self.rng.choices(self.pairs, weights)[0]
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
