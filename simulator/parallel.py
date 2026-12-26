"""Lockstep comparison with one request generator and independent allocators."""
import csv, json
from simulator.research import write_json, tied_groups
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
        batch, self.batch = (self.batch, [])
        return batch

    def stop(self):
        if self.active:
            self.active = False
            self.file.close()


class Comparison:
    def __init__(self, config, folder, names, rate, host, port,
                 optimize_esp32=False, traffic_pattern='mixed'):
        self.simulators = []
        self.folder = folder
        self.report_written = False
        self.metadata = None
        self.feeds = []
        self.time = 0
        self.source = CsvGenerator(
            config, folder / 'requests.csv', rate, traffic_pattern=traffic_pattern
        )
        try:
            for name in names:
                target = folder / name if len(names) > 1 else folder
                target.mkdir(exist_ok=True)
                # Single mode uses the source CSV directly, without a second writer.
                feed = Feed(target / 'requests.csv') if len(names) > 1 else None
                if feed is not None:
                    self.feeds.append(feed)
                self.simulators.append(Simulator(
                    config,
                    target,
                    rate,
                    host,
                    port,
                    name,
                    generator=feed or self.source,
                    optimize_esp32=optimize_esp32
                ))
        except BaseException:
            self.close()
            raise

    @property
    def done(self):
        return all((s.done for s in self.simulators))

    def step(self, dt=0.05):
        self.time += dt
        if self.feeds and self.source.active:
            batch = self.source.advance(self.time)
            for feed in self.feeds:
                feed.publish(batch)
        for sim in self.simulators:
            if not sim.done:
                sim.step(dt)
        if self.done and (not self.report_written):
            if len(self.simulators) > 1:
                self.write_benchmark()
            if self.metadata is not None:
                self.metadata['completed'] = True
                write_json(self.folder / 'metadata.json', self.metadata)
            self.report_written = True

    def stop(self):
        if self.source.active and self.metadata is not None:
            self.metadata['actual_generation_stop_s'] = self.time
            write_json(self.folder / 'metadata.json', self.metadata)
        self.source.stop()
        for feed in self.feeds:
            feed.stop()

    def close(self):
        self.stop()
        for sim in self.simulators:
            if not sim.done:
                sim.close_diagnostics()
                sim.algorithm.close()

    def write_benchmark(self):
        results = {
            sim.folder.name: json.loads((sim.folder / 'benchmark.json').read_text(encoding='utf-8'))
            for sim in self.simulators
        }
        metrics = [
            'total_journey_time_s',
            'average_waiting_time_s',
            'maximum_waiting_time_s',
            'p95_waiting_time_s',
            'average_riding_time_s',
            'average_journey_time_s',
            'simulation_duration_s'
        ]
        rankings = {
            metric: sorted(
                (name for name, result in results.items() if result.get(metric) is not None),
                key=lambda name: (results[name][metric], name),
            )
            for metric in metrics
        }
        baseline = results.get('alg_1', {})
        improvements = {
            name: {
                metric: 100 * (baseline[metric] - result[metric]) / baseline[metric]
                for metric in metrics
                if baseline.get(metric) and result.get(metric) is not None
            }
            for name, result in results.items()
        } if baseline else {}
        report = dict(
            completed=True,
            algorithms=results,
            rankings=rankings,
            best={metric: names[0] if names else None for metric, names in rankings.items()},
            improvement_vs_alg_1_percent=improvements,
        )
        report['tied_rankings'] = tied_groups(results, rankings)
        report['best_ties'] = {m: g[0] if g else [] for m, g in report['tied_rankings'].items()}
        path = self.folder / 'benchmark.json'
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
        temp.replace(path)
        self.report_written = True
