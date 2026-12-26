import argparse
from allocation_algorithm.discovery import available_algorithms
from request_generator.generator import TRAFFIC_PATTERNS
from pathlib import Path
from shared.common import load, ROOT, validate
from simulator.sessions import create_session
from simulator.parallel import Comparison
import json
import math
import time
from simulator.research import metadata, write_json
p = argparse.ArgumentParser()
p.add_argument('--config', default=ROOT / 'config' / 'config.json')
p.add_argument('--output', default='sessions')
p.add_argument('--rate', type=float, default=0.18)
p.add_argument('--traffic-pattern', choices=TRAFFIC_PATTERNS, default='mixed',
               help='Passenger origin/destination distribution (default: mixed)')
p.add_argument('--headless', type=float)
p.add_argument('--allocator-host', default='127.0.0.1')
p.add_argument('--allocator-port', type=int)
p.add_argument('--algorithm', choices=available_algorithms())
p.add_argument('algorithms', nargs='*', choices=None)
p.add_argument('--esp32', metavar='IP', help='Run selected algorithm on ESP32 at this IP')
p.add_argument('--profile-esp32', action='store_true',
               help='Save core timings, heap and host RTT for a headless ESP32 session')
p.add_argument('--seed', type=int)
p.add_argument('--progress-interval', type=float, default=5)
args = p.parse_args()
if args.profile_esp32 and (not args.esp32 or args.headless is None):
    p.error('--profile-esp32 requires --esp32 and --headless')
if args.esp32:
    if args.allocator_port is not None:
        p.error('Use --esp32 or --allocator-port, not both')
    if len(args.algorithms) > 1 or args.algorithms == ['all']:
        p.error('ESP32 supports one session at a time')
    args.allocator_host = args.esp32
    args.allocator_port = 8765
if not math.isfinite(args.rate) or args.rate <= 0:
    p.error('rate must be finite and positive')
config = load(args.config)
if args.seed is not None:
    config['seed'] = args.seed
    validate('SimulationConfig', config)
if args.progress_interval < 0:
    p.error('progress interval must be nonnegative')
if args.headless is not None and args.headless < 0:
    p.error('duration must be nonnegative')
limit = json.loads((ROOT / 'config' / 'simulator.json').read_text())['max_parallel_algorithms']
if type(limit) is not int or limit < 1:
    p.error('max_parallel_algorithms must be a positive integer')
if args.algorithms and args.algorithm:
    p.error('Use positional algorithms or --algorithm, not both')
if 'all' in args.algorithms:
    if args.algorithms != ['all']:
        p.error("Use 'all' by itself, not with other algorithm names")
    if args.allocator_port is not None:
        p.error("'all' requires local allocators")
    discovered = available_algorithms()
    if not discovered:
        p.error('No native algorithms found')
    args.algorithms = discovered[:limit]
    if len(discovered) > limit:
        print(f"Algorithm limit {limit}: running {', '.join(args.algorithms)}; skipping {', '.join(discovered[limit:])}", flush=True)
if len(args.algorithms) > limit:
    p.error(f'At most {limit} algorithms allowed')
if len(set(args.algorithms)) != len(args.algorithms):
    p.error('Duplicate algorithms are not allowed')
if any((a not in available_algorithms() for a in args.algorithms)):
    p.error('Unknown algorithm; available: ' + ', '.join(available_algorithms()))
if args.allocator_port is not None and (not args.esp32) and args.algorithms:
    p.error('Positional algorithms require local allocators')
if args.allocator_port is not None and (not args.esp32) and (args.algorithm is not None):
    p.error('--algorithm selects a local allocator; external servers select their own')
algorithm = args.algorithms[0] if args.algorithms else args.algorithm
if args.allocator_port is None and (not available_algorithms()):
    p.error('No native algorithms found')
if args.headless is None:
    import tkinter as tk
    from simulator.ui.window import choose_algorithm, run_gui

    root = tk.Tk()
    root.withdraw()
    if algorithm is None and args.allocator_port is None:
        selection = choose_algorithm(root, available_algorithms())
        if selection is None:
            root.destroy()
            raise SystemExit(0)
        algorithm, address = selection
        if address is not None:
            args.esp32 = address
            args.allocator_host = address
            args.allocator_port = 8765

if algorithm is None:
    algorithm = 'alg_1' if 'alg_1' in available_algorithms() else next(iter(available_algorithms()), 'alg_1')
folder = create_session(Path(args.output))
names = args.algorithms or [algorithm]
comparison = Comparison(
    config,
    folder,
    names,
    args.rate,
    args.allocator_host,
    args.allocator_port,
    optimize_esp32=bool(args.esp32),
    traffic_pattern=args.traffic_pattern,
)
comparison.metadata = metadata(
    config,
    names,
    args.rate,
    args.headless,
    'ESP32' if args.esp32 else 'external' if args.allocator_port else 'PC',
    traffic_pattern=args.traffic_pattern,
)
write_json(folder / 'metadata.json', comparison.metadata)
sims = comparison.simulators
if args.esp32:
    for sim in sims:
        sim.algorithm_name = f'{algorithm} (ESP32)'

if args.profile_esp32:
    from simulator.esp32_profiling import ESP32Profiler
    try:
        sims[0].esp32_profiler = ESP32Profiler(sims[0].algorithm.client)
    except Exception:
        comparison.close()
        raise
    comparison.metadata['esp32_profiling'] = True
    write_json(folder / 'metadata.json', comparison.metadata)


def format_awt(value):
    return 'N/A' if value is None else f'{value:.2f}s'
if args.headless is not None:
    started = time.monotonic()
    last = started

    def progress():
        global last
        now = time.monotonic()
        if args.progress_interval and now - last >= args.progress_interval:
            completed = sum(sim.done for sim in sims)
            waiting = sum(len(sim.waiting) for sim in sims)
            phase = "generating" if comparison.source.active else "draining"
            print(
                f"{comparison.time:.1f}s simulated | {completed}/{len(sims)} complete | "
                f"{waiting} waiting across runs | {now - started:.1f}s elapsed | {phase}",
                flush=True,
            )
            last = now
    try:
        while comparison.time < args.headless:
            comparison.step()
            progress()
        comparison.stop()
        while not comparison.done:
            comparison.step()
            progress()
        for sim in sims:
            print(
                f'{sim.algorithm_name}: Completed at {sim.t:.2f}s; '
                f'{sim.picked_up} passengers; AWT: {format_awt(sim.average_waiting_time)}; '
                f'results: {sim.folder}'
            )
    finally:
        comparison.close()
    raise SystemExit
# The desktop view is optional. All simulation and session logic above is
# shared with the headless runner and is independent of the 3D renderer.
try:
    run_gui(root, comparison, config['building'])
finally:
    comparison.close()
