import argparse
from allocation_algorithm.discovery import available_algorithms
from pathlib import Path
from shared.common import load,floors,ROOT
from simulator.simulator import Simulator
from simulator.sessions import create_session
p=argparse.ArgumentParser(); p.add_argument('--config',default=ROOT/'config'/'config.json'); p.add_argument('--output',default='run'); p.add_argument('--rate',type=float,default=.18); p.add_argument('--headless',type=float); p.add_argument('--allocator-host',default='127.0.0.1'); p.add_argument('--allocator-port',type=int); p.add_argument("--algorithm", choices=available_algorithms()); args=p.parse_args()
if args.rate<=0:p.error('rate must be positive')
config=load(args.config)
if args.allocator_port is not None and args.algorithm is not None:
    p.error('--algorithm selects a local allocator; external servers select their own')
algorithm = args.algorithm
if args.allocator_port is None and not available_algorithms():
    p.error('No alg_*.py algorithms found')
if args.headless is None:
    import tkinter as tk
    from tkinter import ttk
    root = tk.Tk()
    root.withdraw()
    if algorithm is None and args.allocator_port is None:
        dialog = tk.Toplevel(root)
        dialog.title('Select allocation algorithm')
        dialog.configure(bg='#171b22', padx=24, pady=20)
        tk.Label(dialog, text='Choose an allocation algorithm', bg='#171b22', fg='#d4dbe5', font=('Arial', 14, 'bold')).pack(pady=(0, 14))
        selected = tk.StringVar(value=available_algorithms()[0])
        ttk.Combobox(dialog, textvariable=selected, values=available_algorithms(), state='readonly', width=30).pack(pady=8)
        def start():
            global algorithm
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
folder=create_session(Path(args.output))
sim=Simulator(config,folder,args.rate,args.allocator_host,args.allocator_port,algorithm)
def format_awt(value):
    return 'N/A' if value is None else f'{value:.2f}s'

if args.headless is not None:
    while sim.t<args.headless:sim.step()
    sim.stop()
    while not sim.done:sim.step()
    print(f'Completed at {sim.t:.2f}s; {sim.picked_up} passengers; AWT: {format_awt(sim.average_waiting_time)}; results: {folder}'); raise SystemExit
# UI palette: muted colors and a dark canvas.
BG = '#171b22'
PANEL = '#222833'
TEXT = '#d4dbe5'
MUTED = '#a2adbd'
LINE = '#343d4a'
COLORS = ['#344b68', '#31594e', '#51456b', '#68503e']

root.deiconify()
root.title(f'Elevator allocation simulator — {sim.algorithm_name}')
root.geometry('1000x760')
root.configure(bg=BG)
bar = tk.Frame(root, bg=PANEL, padx=12, pady=8)
bar.pack(fill='x')
speed = tk.DoubleVar(value=1)
paused = tk.BooleanVar()
tk.Label(bar, text='Speed', bg=PANEL, fg=TEXT).pack(side='left')
tk.Scale(bar, from_=.25, to=16, resolution=.25, orient='horizontal',
         variable=speed, bg=PANEL, fg=TEXT, troughcolor=BG,
         activebackground='#46566b', highlightthickness=0, relief='flat').pack(side='left')
tk.Checkbutton(bar, text='Pause', variable=paused, bg=PANEL, fg=TEXT,
               selectcolor=BG, activebackground=PANEL, activeforeground=TEXT,
               highlightthickness=0).pack(side='left', padx=12)
tk.Button(bar, text='Stop requests & drain', command=sim.stop, bg='#384353',
          fg=TEXT, activebackground='#48576a', activeforeground=TEXT,
          relief='flat', padx=12, pady=6).pack(side='left')
status = tk.Label(root, bg=BG, fg=TEXT, pady=8)
status.pack(fill='x')
awt = tk.Label(root, bg=BG, fg='#69b39a', font=('Arial', 13, 'bold'), pady=4)
awt.pack(fill='x')
canvas = tk.Canvas(root, bg=BG, highlightthickness=0)
canvas.pack(fill='both', expand=True)
fs = floors(config['building']['floors'])
accumulator = 0


def capacity(car):
    # Match the existing simulator's assumed passenger weight and allocator limit.
    weight = min(75, car.e['max_weight_kg'])
    limit = min(car.e['max_persons'], max(1, int(car.e['max_weight_kg'] // weight)))
    count = len(car.on)
    ratio = count / limit
    color = '#d87979' if ratio >= 1 else '#d3aa61' if ratio >= .75 else '#69b39a'
    return count, limit, ratio, color


def tick():
    global accumulator
    if not paused.get() and not sim.done:
        accumulator += .03 * speed.get()
        while accumulator >= .05:
            sim.step()
            accumulator -= .05
    awt.config(text=f'Average Waiting Time: {format_awt(sim.average_waiting_time)} | Picked up: {sim.picked_up}')
    canvas.delete('all')
    w, h = canvas.winfo_width(), canvas.winfo_height()
    if w < 100 or h < 100:
        root.after(30, tick)
        return
    dy = (h - 65) / max(1, max(fs) - min(fs) + 1)
    y = lambda f: h - 20 - (f - min(fs)) * dy
    shaft = min(100, (w * .55) / len(sim.cars))
    left = 55
    for f in fs:
        yy = y(f)
        canvas.create_line(40, yy, w-15, yy, fill=LINE)
        canvas.create_text(20, yy-dy/2, text=str(f), fill=MUTED)
    for j, c in enumerate(sim.cars):
        x = left + j * shaft
        x1, x2 = x+3, x+shaft-11
        count, limit, ratio, color = capacity(c)
        canvas.create_rectangle(x, 40, x+shaft-8, h-15, outline=LINE)
        canvas.create_text((x1+x2)/2, 12, text=c.id, fill=TEXT)
        canvas.create_text((x1+x2)/2, 26, text=f'{count}/{limit}', fill=color, font=('Arial', 9, 'bold'))
        yy = y(c.pos)
        top, bottom = yy-dy+2, yy-2
        canvas.create_rectangle(x1, top, x2, bottom, fill=COLORS[j%len(COLORS)], outline='#526174')
        if dy >= 19 and shaft >= 42:
            canvas.create_text((x1+x2)/2, (top+bottom)/2-2, text=f'{count}/{limit}', fill=TEXT, font=('Arial', 9, 'bold'))
        # The bar travels with the car; the header stays readable on dense buildings.
        bx1, bx2 = x1+3, x2-3
        if bx2 > bx1 and bottom-top >= 6:
            canvas.create_rectangle(bx1, bottom-5, bx2, bottom-2, fill=BG, outline='')
            if count:
                canvas.create_rectangle(bx1, bottom-5, bx1+(bx2-bx1)*min(1, ratio), bottom-2, fill=color, outline='')
    counts = {}
    for r, i in sim.waiting.values():
        f = r['src']
        n = counts.get(f, 0)
        counts[f] = n+1
        x = left+len(sim.cars)*shaft+10+n*25
        if x < w-20:
            yy = y(f)-dy/2
            canvas.create_oval(x, yy-4, x+8, yy+4, fill=MUTED, outline='')
            canvas.create_text(x+15, yy, text=str(r['dst']), font=('Arial', 8), fill=TEXT)
    status.config(text=f'Time {sim.t:.1f}s | Waiting {len(sim.waiting)} | Onboard {sum(len(c.on) for c in sim.cars)} | '+(f'Finished: results saved in {folder.name}' if sim.done else 'Generating' if sim.generator.active else 'Draining'))
    root.after(30, tick)

def close():
    sim.stop()
    if not sim.done: sim.algorithm.close()
    root.destroy()
root.protocol("WM_DELETE_WINDOW",close)
tick(); root.mainloop()
