import argparse, tkinter as tk
from pathlib import Path
from shared.common import load,floors,ROOT
from simulator.simulator import Simulator
p=argparse.ArgumentParser(); p.add_argument('--config',default=ROOT/'config'/'config.json'); p.add_argument('--output',default='run'); p.add_argument('--rate',type=float,default=.18); p.add_argument('--headless',type=float); p.add_argument('--allocator-host',default='127.0.0.1'); p.add_argument('--allocator-port',type=int); args=p.parse_args()
if args.rate<=0:p.error('rate must be positive')
folder=Path(args.output); folder.mkdir(parents=True,exist_ok=True); config=load(args.config); sim=Simulator(config,folder,args.rate,args.allocator_host,args.allocator_port)
if args.headless is not None:
    while sim.t<args.headless:sim.step()
    sim.stop()
    while not sim.done:sim.step()
    print(f'Completed at {sim.t:.2f}s; {len(sim.events)//3} passengers'); raise SystemExit
root=tk.Tk(); root.title('Elevator allocation simulator'); root.geometry('1000x760'); bar=tk.Frame(root); bar.pack(fill='x'); speed=tk.DoubleVar(value=1); paused=tk.BooleanVar(); tk.Label(bar,text='Speed').pack(side='left'); tk.Scale(bar,from_=.25,to=16,resolution=.25,orient='horizontal',variable=speed).pack(side='left'); tk.Checkbutton(bar,text='Pause',variable=paused).pack(side='left'); tk.Button(bar,text='Stop requests & drain',command=sim.stop).pack(side='left'); status=tk.Label(root); status.pack(); canvas=tk.Canvas(root,bg='#f4f6fa'); canvas.pack(fill='both',expand=True); fs=floors(config['building']['floors']); colors=['#2563eb','#059669','#9333ea','#ea580c']; accumulator=0
def tick():
    global accumulator
    if not paused.get() and not sim.done:
        accumulator+=.03*speed.get()
        while accumulator>=.05:sim.step(); accumulator-=.05
    canvas.delete('all'); w=canvas.winfo_width(); h=canvas.winfo_height(); dy=(h-55)/max(1,max(fs)-min(fs)+1); y=lambda f:h-25-(f-min(fs))*dy; shaft=min(90,(w*.55)/len(sim.cars)); left=55
    for f in fs:
        yy=y(f); canvas.create_line(40,yy,w-15,yy,fill='#cbd5e1'); canvas.create_text(20,yy-dy/2,text=str(f))
    for j,c in enumerate(sim.cars):
        x=left+j*shaft; color=colors[j%len(colors)]; canvas.create_rectangle(x,10,x+shaft-8,h-15,outline='#94a3b8'); yy=y(c.pos); canvas.create_rectangle(x+3,yy-dy+2,x+shaft-11,yy-2,fill=color,outline=''); canvas.create_text(x+shaft/2,yy-dy/2,text=f'{c.id}: {len(c.on)}',fill='white'); canvas.create_text(x+shaft/2,10,text=c.id,anchor='n')
    counts={}
    for r,i in sim.waiting.values():
        f=r['src']; n=counts.get(f,0); counts[f]=n+1; x=left+len(sim.cars)*shaft+10+n*25
        if x<w-20:
            yy=y(f)-dy/2; canvas.create_oval(x,yy-4,x+8,yy+4,fill='#64748b',outline=''); canvas.create_text(x+15,yy,text=str(r['dst']),font=('Arial',8))
    status.config(text=f'Time {sim.t:.1f}s | Waiting {len(sim.waiting)} | Onboard {sum(len(c.on) for c in sim.cars)} | '+('Finished: output.csv saved' if sim.done else 'Generating' if sim.generator.active else 'Draining'))
    root.after(30,tick)
def close():
    sim.stop()
    if not sim.done: sim.algorithm.close()
    root.destroy()
root.protocol("WM_DELETE_WINDOW",close)
tick(); root.mainloop()
