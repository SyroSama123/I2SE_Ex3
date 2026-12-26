import argparse
from allocation_algorithm.discovery import available_algorithms
from request_generator.generator import TRAFFIC_PATTERNS
from pathlib import Path
from shared.common import load, floors, ROOT, validate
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
    from tkinter import ttk
    root = tk.Tk()
    root.withdraw()
    if algorithm is None and args.allocator_port is None:
        dialog = tk.Toplevel(root)
        dialog.title('Select allocation algorithm')
        dialog.configure(bg='#171b22', padx=24, pady=20)
        tk.Label(
            dialog,
            text='Choose an allocation algorithm',
            bg='#171b22',
            fg='#d4dbe5',
            font=('Arial', 14, 'bold')
        ).pack(pady=(0, 14))
        platform = tk.StringVar(value='PC')
        ttk.Combobox(dialog, textvariable=platform, values=['PC', 'ESP32'], state='readonly').pack(pady=4)
        ip = tk.StringVar()
        tk.Label(dialog, text='ESP32 IP (ESP32 mode only)', bg='#171b22', fg='#d4dbe5').pack()
        ttk.Entry(dialog, textvariable=ip).pack(pady=4)
        selected = tk.StringVar(value=available_algorithms()[0])
        ttk.Combobox(
            dialog,
            textvariable=selected,
            values=available_algorithms(),
            state='readonly',
            width=30
        ).pack(pady=8)

        def start():
            global algorithm
            if platform.get() == 'ESP32':
                from tkinter import messagebox
                if not ip.get().strip():
                    messagebox.showerror('ESP32', 'Enter the ESP32 IP address', parent=dialog)
                    return
                args.esp32 = ip.get().strip()
                args.allocator_host = args.esp32
                args.allocator_port = 8765
            algorithm = selected.get()
            dialog.destroy()
        ttk.Button(dialog, text='Start simulation', command=start).pack(pady=10)
        dialog.protocol('WM_DELETE_WINDOW', dialog.destroy)
        dialog.grab_set()
        root.wait_window(dialog)
        if algorithm is None:
            root.destroy()
            raise SystemExit(0)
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
# UI palette: muted colors and a dark canvas.
BG = '#171b22'
PANEL = '#222833'
TEXT = '#d4dbe5'
MUTED = '#a2adbd'
LINE = '#343d4a'
COLORS = ['#344b68', '#31594e', '#51456b', '#68503e']


def capacity(car):
    # Match the existing simulator's assumed passenger weight and allocator limit.
    weight = min(75, car.e['max_weight_kg'])
    limit = min(car.e['max_persons'], max(1, int(car.e['max_weight_kg'] // weight)))
    count = len(car.on)
    ratio = count / limit
    color = '#d87979' if ratio >= 1 else '#d3aa61' if ratio >= 0.75 else '#69b39a'
    return (count, limit, ratio, color)


def draw(sim, canvas, awt, status):
    awt.config(text=f'Average Waiting Time: {format_awt(sim.average_waiting_time)} | Picked up: {sim.picked_up}')
    canvas.delete('all')
    w, h = (canvas.winfo_width(), canvas.winfo_height())
    if w < 100 or h < 100:
        return
    dy = (h - 65) / max(1, max(fs) - min(fs) + 1)
    y = lambda f: h - 20 - (f - min(fs)) * dy
    shaft = min(100, w * 0.55 / len(sim.cars))
    left = 55
    for f in fs:
        yy = y(f)
        canvas.create_line(40, yy, w - 15, yy, fill=LINE)
        canvas.create_text(20, yy - dy / 2, text=str(f), fill=MUTED)
    for j, c in enumerate(sim.cars):
        x = left + j * shaft
        x1, x2 = (x + 3, x + shaft - 11)
        count, limit, ratio, color = capacity(c)
        canvas.create_rectangle(x, 40, x + shaft - 8, h - 15, outline=LINE)
        canvas.create_text((x1 + x2) / 2, 12, text=c.id, fill=TEXT)
        canvas.create_text((x1 + x2) / 2, 26, text=f'{count}/{limit}', fill=color, font=('Arial', 9, 'bold'))
        yy = y(c.pos)
        top, bottom = (yy - dy + 2, yy - 2)
        canvas.create_rectangle(x1, top, x2, bottom, fill=COLORS[j % len(COLORS)], outline='#526174')
        if dy >= 19 and shaft >= 42:
            canvas.create_text(
                (x1 + x2) / 2,
                (top + bottom) / 2 - 2,
                text=f'{count}/{limit}',
                fill=TEXT,
                font=('Arial', 9, 'bold')
            )
        # The bar travels with the car; the header stays readable on dense buildings.
        bx1, bx2 = (x1 + 3, x2 - 3)
        if bx2 > bx1 and bottom - top >= 6:
            canvas.create_rectangle(bx1, bottom - 5, bx2, bottom - 2, fill=BG, outline='')
            if count:
                canvas.create_rectangle(
                    bx1,
                    bottom - 5,
                    bx1 + (bx2 - bx1) * min(1, ratio),
                    bottom - 2,
                    fill=color,
                    outline=''
                )
    counts = {}
    for r, i in sim.waiting.values():
        f = r['src']
        n = counts.get(f, 0)
        counts[f] = n + 1
        x = left + len(sim.cars) * shaft + 10 + n * 25
        if x < w - 20:
            yy = y(f) - dy / 2
            canvas.create_oval(x, yy - 4, x + 8, yy + 4, fill=MUTED, outline='')
            canvas.create_text(x + 15, yy, text=str(r['dst']), font=('Arial', 8), fill=TEXT)
    onboard = sum(len(car.on) for car in sim.cars)
    phase = (
        f'Finished: results saved in {sim.folder.name}' if sim.done
        else 'Generating' if sim.generator.active else 'Draining'
    )
    status.config(
        text=f'Time {sim.t:.1f}s | Waiting {len(sim.waiting)} | Onboard {onboard} | {phase}'
    )
speed = tk.DoubleVar(value=1)
paused = tk.BooleanVar()
views = []
fs = floors(config['building']['floors'])


def stop_all():
    comparison.stop()
    paused.set(False)


def make_view(sim, window):
    window.title(f'{sim.algorithm_name} simulation')
    window.geometry('1000x760')
    window.configure(bg=BG)
    bar = tk.Frame(window, bg=PANEL, padx=12, pady=8)
    bar.pack(fill='x')
    tk.Label(
        bar,
        text=f'Algorithm: {sim.algorithm_name}' if args.allocator_port is None or args.esp32 else 'Algorithm: external allocator',
        bg=PANEL,
        fg='#a8c7fa',
        font=('Arial', 11, 'bold')
    ).pack(side='right', padx=(12, 0))
    tk.Label(bar, text='Speed', bg=PANEL, fg=TEXT).pack(side='left')
    tk.Scale(
        bar,
        from_=0.25,
        to=16,
        resolution=0.25,
        orient='horizontal',
        variable=speed,
        bg=PANEL,
        fg=TEXT,
        troughcolor=BG,
        activebackground='#46566b',
        highlightthickness=0,
        relief='flat'
    ).pack(side='left')
    tk.Checkbutton(
        bar,
        text='Pause',
        variable=paused,
        bg=PANEL,
        fg=TEXT,
        selectcolor=BG,
        activebackground=PANEL,
        activeforeground=TEXT,
        highlightthickness=0
    ).pack(side='left', padx=12)
    tk.Button(
        bar,
        text='Stop requests & drain',
        command=stop_all,
        bg='#384353',
        fg=TEXT,
        activebackground='#48576a',
        activeforeground=TEXT,
        relief='flat',
        padx=12,
        pady=6
    ).pack(side='left')
    status = tk.Label(window, bg=BG, fg=TEXT, pady=8)
    status.pack(fill='x')
    awt = tk.Label(window, bg=BG, fg='#69b39a', font=('Arial', 13, 'bold'), pady=4)
    awt.pack(fill='x')
    canvas = tk.Canvas(window, bg=BG, highlightthickness=0)
    canvas.pack(fill='both', expand=True)
    views.append((sim, canvas, awt, status))
    window.protocol('WM_DELETE_WINDOW', stop_all)
for i, sim in enumerate(sims):
    window = root if i == 0 else tk.Toplevel(root)
    make_view(sim, window)
root.deiconify()
accumulator = 0


def tick():
    global accumulator
    if not paused.get() and (not comparison.done):
        accumulator += 0.03 * speed.get()
        while accumulator >= 0.05 and (not comparison.done):
            comparison.step()
            accumulator -= 0.05
    for view in views:
        draw(*view)
    if comparison.done:
        for window in [root, *[w for w in root.winfo_children() if isinstance(w, tk.Toplevel)]]:
            window.protocol('WM_DELETE_WINDOW', root.destroy if window is root else window.destroy)
    else:
        root.after(30, tick)
try:
    tick()
    root.mainloop()
finally:
    comparison.close()
