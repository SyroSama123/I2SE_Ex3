"""Lockstep comparison with one request generator and independent allocators."""
import csv
from shared.common import REQUEST_FIELDS
from simulator.interfaces import CsvGenerator
from simulator.simulator import Simulator

class Feed:
    def __init__(self, path):
        self.active = True
        self.batch = []
        self.file = path.open('w', newline='', encoding='utf-8')
        self.writer = csv.DictWriter(self.file, REQUEST_FIELDS)
        self.writer.writeheader()
        self.file.flush()

    def publish(self, batch):
        self.batch = [dict(r) for r in batch]
        self.writer.writerows(self.batch)
        self.file.flush()

    def advance(self, t):
        batch, self.batch = self.batch, []
        return batch

    def stop(self):
        if self.active:
            self.active = False
            self.file.close()

class Comparison:
    def __init__(self, config, folder, names, rate, host, port, optimize_esp32=False):
        self.simulators = []
        self.feeds = []
        self.time = 0
        self.source = CsvGenerator(config, folder/'requests.csv', rate)
        try:
            for name in names:
                target = folder/name if len(names)>1 else folder
                target.mkdir(exist_ok=True)
                # Single mode uses the source CSV directly, without a second writer.
                feed = Feed(target/'requests.csv') if len(names)>1 else None
                if feed is not None: self.feeds.append(feed)
                self.simulators.append(Simulator(config, target, rate, host, port, name, generator=feed or self.source, optimize_esp32=optimize_esp32))
        except BaseException:
            self.close()
            raise

    @property
    def done(self):
        return all(s.done for s in self.simulators)

    def step(self, dt=.05):
        self.time += dt
        if self.feeds and self.source.active:
            batch = self.source.advance(self.time)
            for feed in self.feeds: feed.publish(batch)
        for sim in self.simulators:
            if not sim.done: sim.step(dt)

    def stop(self):
        self.source.stop()
        for feed in self.feeds: feed.stop()

    def close(self):
        self.stop()
        for sim in self.simulators:
            if not sim.done: sim.algorithm.close()
