"""Desktop controls and synchronized simulation windows.

The renderer reads the simulator's public state only. The controller retains
the fixed 0.05-second step and shared session controls. Camera and floor
selection remain local to each view.
"""
from collections import Counter
from time import monotonic
import tkinter as tk
from tkinter import messagebox, ttk

from shared.common import floors
from simulator.ui import theme
from simulator.ui.building_view import BuildingCanvas
from simulator.ui.clock import SimulationClock
from simulator.ui.raster import ANTIALIAS_AVAILABLE


FONT = ('Segoe UI', 10)
SMALL = ('Segoe UI', 9)
BOLD = ('Segoe UI', 10, 'bold')


def label(parent, text='', *, background=theme.PANEL, color=theme.TEXT, font=FONT, **kwargs):
    return tk.Label(parent, text=text, bg=background, fg=color, font=font, **kwargs)


def button(parent, text, command, *, primary=False):
    return tk.Button(
        parent, text=text, command=command, font=BOLD if primary else SMALL,
        bg='#344e63' if primary else theme.SURFACE, fg=theme.TEXT,
        activebackground='#426078', activeforeground=theme.TEXT,
        disabledforeground=theme.MUTED, relief='flat', bd=0,
        padx=11, pady=7, cursor='hand2',
    )


def configure_style(root):
    """Use a consistent dark theme for Tk's native dropdowns and scrollbars."""
    style = ttk.Style(root)
    style.theme_use('clam')
    style.configure(
        'Dark.TCombobox', fieldbackground=theme.SURFACE, background=theme.SURFACE,
        foreground=theme.TEXT, arrowcolor=theme.TEXT, bordercolor=theme.BORDER,
        lightcolor=theme.SURFACE, darkcolor=theme.SURFACE, padding=5,
    )
    style.map(
        'Dark.TCombobox',
        fieldbackground=[('readonly', theme.SURFACE)],
        foreground=[('readonly', theme.TEXT)],
        selectbackground=[('readonly', theme.SURFACE)],
        selectforeground=[('readonly', theme.TEXT)],
    )
    style.configure(
        'Dark.Vertical.TScrollbar', background=theme.SURFACE,
        troughcolor=theme.BACKGROUND, bordercolor=theme.PANEL,
        arrowcolor=theme.MUTED, lightcolor=theme.SURFACE, darkcolor=theme.SURFACE,
    )
    root.option_add('*TCombobox*Listbox.background', theme.SURFACE)
    root.option_add('*TCombobox*Listbox.foreground', theme.TEXT)
    root.option_add('*TCombobox*Listbox.selectBackground', '#344e63')
    root.option_add('*TCombobox*Listbox.selectForeground', theme.TEXT)


def choose_algorithm(root, algorithms):
    """Return (algorithm, ESP32 address or None), or None if cancelled."""
    configure_style(root)
    dialog = tk.Toplevel(root, bg=theme.PANEL)
    dialog.title('Select allocation algorithm')
    dialog.resizable(False, False)
    dialog.protocol('WM_DELETE_WINDOW', dialog.destroy)
    content = tk.Frame(dialog, bg=theme.PANEL, padx=24, pady=22)
    content.pack(fill='both', expand=True)

    label(content, 'Start a simulation', font=('Segoe UI', 16, 'bold')).pack(anchor='w', pady=(0, 18))
    label(content, 'Allocation platform', color=theme.MUTED).pack(anchor='w')
    platform = tk.StringVar(dialog, value='PC')
    platform_picker = ttk.Combobox(
        content, textvariable=platform, values=('PC', 'ESP32'),
        style='Dark.TCombobox', state='readonly', width=32,
    )
    platform_picker.pack(fill='x', pady=(5, 12))
    label(content, 'ESP32 IP address', color=theme.MUTED).pack(anchor='w')
    ip = tk.StringVar(dialog)
    entry = tk.Entry(
        content, textvariable=ip, bg=theme.SURFACE, fg=theme.TEXT,
        insertbackground=theme.TEXT, disabledbackground=theme.BACKGROUND,
        disabledforeground=theme.MUTED, relief='flat', font=FONT,
    )
    entry.pack(fill='x', ipady=7, pady=(5, 12))

    def update_platform(_event=None):
        entry.configure(state='normal' if platform.get() == 'ESP32' else 'disabled')

    platform_picker.bind('<<ComboboxSelected>>', update_platform)
    update_platform()
    label(content, 'Algorithm', color=theme.MUTED).pack(anchor='w')
    selected = tk.StringVar(dialog, value=algorithms[0])
    ttk.Combobox(
        content, textvariable=selected, values=algorithms, style='Dark.TCombobox',
        state='readonly', width=32,
    ).pack(fill='x', pady=(5, 18))

    result = None

    def start():
        nonlocal result
        address = ip.get().strip() if platform.get() == 'ESP32' else None
        if platform.get() == 'ESP32' and not address:
            messagebox.showerror('ESP32', 'Enter the ESP32 IP address.', parent=dialog)
            return
        result = (selected.get(), address)
        dialog.destroy()

    button(content, 'Start simulation', start, primary=True).pack(fill='x')
    dialog.bind('<Return>', lambda _event: start())
    dialog.bind('<Escape>', lambda _event: dialog.destroy())
    dialog.wait_visibility()
    dialog.grab_set()
    root.wait_window(dialog)
    return result


class Metric:
    """A single live value in the metrics row."""

    def __init__(self, parent, title):
        frame = tk.Frame(parent, bg=theme.PANEL, padx=12, pady=8)
        frame.pack(side='left', fill='both', expand=True, padx=(0, 2))
        label(frame, title, color=theme.MUTED, font=SMALL, anchor='w').pack(fill='x')
        self.value = label(frame, '—', font=('Segoe UI', 15, 'bold'), anchor='w')
        self.value.pack(fill='x')

    def set(self, value, color=theme.TEXT):
        self.value.configure(text=value, fg=color)


class CarCard:
    """Keep capacity and motion information legible at any building zoom."""

    def __init__(self, parent, car, index):
        self.car = car
        self.frame = tk.Frame(parent, bg=theme.SURFACE, padx=10, pady=8)
        self.frame.pack(fill='x', padx=1, pady=(0, 7))
        heading = tk.Frame(self.frame, bg=theme.SURFACE)
        heading.pack(fill='x')
        label(
            heading, car.id, background=theme.SURFACE,
            color=theme.CAR_COLORS[index % len(theme.CAR_COLORS)], font=BOLD,
        ).pack(side='left')
        self.occupancy = label(heading, background=theme.SURFACE, font=BOLD)
        self.occupancy.pack(side='right')
        self.bar = tk.Canvas(
            self.frame, height=5, bg=theme.BACKGROUND, highlightthickness=0,
        )
        self.bar.pack(fill='x', pady=(6, 5))
        self.bar.bind('<Configure>', self._draw_bar)
        self.status = label(
            self.frame, background=theme.SURFACE, color=theme.MUTED,
            font=SMALL, anchor='w', justify='left',
        )
        self.status.pack(fill='x')
        self.service = label(
            self.frame, self._service_description(), background=theme.SURFACE,
            color=theme.MUTED, font=SMALL, anchor='w', justify='left', wraplength=200,
        )
        self.service.pack(fill='x')
        self.update()

    def _service_description(self):
        served = floors(self.car.e['floors'])
        # Compress contiguous runs without misrepresenting express zones.
        groups = []
        first = previous = served[0]
        for floor in served[1:]:
            if floor == previous + 1:
                previous = floor
                continue
            groups.append(str(first) if first == previous else f'{first}–{previous}')
            first = previous = floor
        groups.append(str(first) if first == previous else f'{first}–{previous}')
        return 'Serves ' + ', '.join(groups)

    def _draw_bar(self, _event=None):
        _, _, ratio, color = theme.capacity(self.car)
        self.bar.delete('all')
        width = self.bar.winfo_width()
        if ratio > 0:
            self.bar.create_rectangle(
                0, 0, width * min(1, ratio), 5, fill=color, outline='',
            )

    def update(self):
        car = self.car
        count, limit, _, color = theme.capacity(car)
        self.occupancy.configure(text=f'{count}/{limit}', fg=color)
        self._draw_bar()
        if car.phase == 'moving':
            direction = '↑' if car.target > car.start else '↓'
            state = f'{direction} Moving to {car.target}'
        elif car.phase == 'boarding':
            state = 'Boarding / unloading'
        elif car.phase == 'opening':
            state = 'Doors opening'
        elif car.phase == 'closing':
            state = 'Doors closing'
        else:
            state = 'Idle'
        position = f'{0.0 if abs(car.pos) < 0.05 else car.pos:.1f}'.rstrip('0').rstrip('.')
        self.status.configure(text=f'Floor {position}  ·  {state}')


class ScrollPanel(tk.Frame):
    """A scrollable sidebar so large elevator banks fit in smaller windows."""

    def __init__(self, parent):
        super().__init__(parent, bg=theme.PANEL)
        self.canvas = tk.Canvas(self, bg=theme.PANEL, highlightthickness=0, width=234)
        scrollbar = ttk.Scrollbar(
            self, orient='vertical', command=self.canvas.yview, style='Dark.Vertical.TScrollbar',
        )
        scrollbar.pack(side='right', fill='y')
        self.canvas.pack(side='left', fill='both', expand=True)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.content = tk.Frame(self.canvas, bg=theme.PANEL, padx=11, pady=12)
        self.content_id = self.canvas.create_window(0, 0, window=self.content, anchor='nw')
        self.canvas.bind('<Configure>', self._resize)
        self.content.bind('<Configure>', self._scroll_region)

    def _resize(self, event):
        self.canvas.itemconfigure(self.content_id, width=event.width)

    def _scroll_region(self, _event):
        self.canvas.configure(scrollregion=self.canvas.bbox('all'))

    def enable_wheel(self):
        """Scroll the sidebar locally, without hijacking the 3D camera wheel."""
        def scroll(event):
            if event.num == 4 or event.delta > 0:
                self.canvas.yview_scroll(-3, 'units')
            else:
                self.canvas.yview_scroll(3, 'units')
            return 'break'

        def bind_children(widget):
            # Native listboxes and comboboxes keep their own wheel handling.
            if isinstance(widget, (tk.Listbox, ttk.Combobox, ttk.Scrollbar)):
                return
            widget.bind('<MouseWheel>', scroll, add='+')
            widget.bind('<Button-4>', scroll, add='+')
            widget.bind('<Button-5>', scroll, add='+')
            for child in widget.winfo_children():
                bind_children(child)

        bind_children(self)


class SimulationWindow:
    def __init__(self, window, sim, building, controls, is_root):
        self.window = window
        self.sim = sim
        self.controls = controls
        self.is_root = is_root
        self.floor_numbers = floors(building['floors'])
        self.selected_floor = building.get('metadata', {}).get('lobby_floor', self.floor_numbers[0])
        self.last_state = None
        self.last_draw_at = 0.0

        window.title(f'{sim.algorithm_name} simulation')
        window.geometry('1160x800')
        window.minsize(850, 560)
        window.configure(bg=theme.BACKGROUND)

        header = tk.Frame(window, bg=theme.PANEL, padx=16, pady=12)
        header.pack(fill='x')
        building_info = tk.Frame(header, bg=theme.PANEL)
        building_info.pack(side='left', fill='x', expand=True)
        label(
            building_info, building.get('name', 'Building'),
            font=('Segoe UI', 15, 'bold'), anchor='w',
        ).pack(fill='x')
        label(
            building_info,
            f'{len(self.floor_numbers)} floors  ·  {len(sim.cars)} elevators',
            color=theme.MUTED, font=SMALL, anchor='w',
        ).pack(fill='x')
        label(
            header, sim.algorithm_name, color=theme.ACCENT,
            font=('Segoe UI', 12, 'bold'),
        ).pack(side='right', padx=(12, 0))

        self._make_controls(window)

        metrics = tk.Frame(window, bg=theme.BACKGROUND, padx=10, pady=6)
        metrics.pack(fill='x')
        self.awt = Metric(metrics, 'Average waiting time')
        self.clock = Metric(metrics, 'Simulation time')
        self.waiting = Metric(metrics, 'Waiting')
        self.onboard = Metric(metrics, 'Onboard')
        self.picked_up = Metric(metrics, 'Picked up')
        self.dropped_off = Metric(metrics, 'Dropped off')

        footer = tk.Frame(window, bg=theme.PANEL, padx=14, pady=7)
        footer.pack(side='bottom', fill='x')
        self.status = label(footer, color=theme.GREEN, font=BOLD, anchor='w')
        self.status.pack(side='left')
        label(
            footer, f'Results: {sim.folder}', color=theme.MUTED, font=SMALL, anchor='e',
        ).pack(side='right', fill='x', expand=True)

        body = tk.Frame(window, bg=theme.BACKGROUND, padx=10, pady=8)
        body.pack(fill='both', expand=True)
        sidebar = ScrollPanel(body)
        sidebar.pack(side='right', fill='y', padx=(9, 0))
        self._make_sidebar(sidebar.content)
        sidebar.enable_wheel()

        view_area = tk.Frame(body, bg=theme.PANEL)
        view_area.pack(side='left', fill='both', expand=True)
        toolbar = tk.Frame(view_area, bg=theme.PANEL, padx=8, pady=5)
        toolbar.pack(fill='x')
        self.scene = BuildingCanvas(view_area, building, sim, self.select_floor)
        label(toolbar, 'Building view', font=BOLD).pack(side='left', padx=3)
        button(toolbar, 'Fit 3D', self.scene.reset_view).pack(side='right', padx=(4, 0))
        button(toolbar, 'Front view', self.scene.front_view).pack(side='right')
        self._make_graphics_controls(toolbar)
        self.scene.pack(fill='both', expand=True)
        legend = tk.Frame(view_area, bg=theme.PANEL, padx=10, pady=6)
        legend.pack(fill='x')
        label(legend, '●  Up', color=theme.UP, font=SMALL).pack(side='left', padx=(0, 10))
        label(legend, '●  Down', color=theme.DOWN, font=SMALL).pack(side='left')
        label(
            legend, 'Drag: orbit  ·  Right-drag: pan  ·  Wheel: zoom  ·  Click: select floor',
            color=theme.MUTED, font=SMALL,
        ).pack(side='right')

        window.protocol('WM_DELETE_WINDOW', self._close_requested)
        window.bind('<Map>', self._mapped, add='+')
        self.update(force=True)

    def _make_graphics_controls(self, parent):
        """Bind the toolbar to the comparison's shared graphics preferences."""

        def checkbox(text, variable):
            control = tk.Checkbutton(
                parent, text=text, variable=variable, command=self.controls.apply_graphics_settings,
                bg=theme.PANEL, fg=theme.TEXT, selectcolor=theme.BACKGROUND,
                activebackground=theme.PANEL, activeforeground=theme.TEXT,
                disabledforeground=theme.MUTED, highlightthickness=0, font=SMALL,
            )
            control.pack(side='left', padx=(6, 0))
            return control

        aa_text = 'AA 2×' if self.scene.antialias_available else 'AA (install Pillow)'
        self.aa_checkbox = checkbox(aa_text, self.controls.antialias)
        self.shading_checkbox = checkbox('Shading', self.controls.shading)
        self.scene.on_view_changed = self._refresh_graphics_controls
        self._refresh_graphics_controls()

    def _refresh_graphics_controls(self):
        # Straight-on mode deliberately uses the inexpensive flat renderer.
        # Preferences remain checked/unchecked as chosen for the next 3D view.
        is_3d = self.scene.camera.is_3d
        self.aa_checkbox.configure(
            state='normal' if is_3d and self.scene.antialias_available else 'disabled',
        )
        self.shading_checkbox.configure(state='normal' if is_3d else 'disabled')

    def _make_controls(self, parent):
        bar = tk.Frame(parent, bg=theme.PANEL, padx=16, pady=5)
        bar.pack(fill='x')
        label(bar, 'Speed', color=theme.MUTED).pack(side='left')
        tk.Scale(
            bar, from_=0.25, to=16, resolution=0.25, orient='horizontal',
            variable=self.controls.speed, bg=theme.PANEL, fg=theme.TEXT,
            troughcolor=theme.BACKGROUND, activebackground=theme.ACCENT,
            highlightthickness=0, relief='flat', length=170, showvalue=False,
        ).pack(side='left', padx=(6, 0))
        speed_label = label(bar, '1×', font=BOLD, width=6)
        speed_label.pack(side='left', padx=(2, 10))

        def refresh_speed(*_args):
            speed_label.configure(text=f'{self.controls.speed.get():g}×')

        # Remove the shared variable trace when this individual window closes.
        trace = self.controls.speed.trace_add('write', refresh_speed)

        def remove_trace(event):
            if event.widget is self.window:
                self.controls.speed.trace_remove('write', trace)

        self.window.bind('<Destroy>', remove_trace, add='+')
        refresh_speed()
        label(
            bar, color=theme.MUTED, font=SMALL,
            textvariable=self.controls.actual_speed,
        ).pack(side='left', padx=(0, 4))

        self.pause = tk.Checkbutton(
            bar, text='Pause', variable=self.controls.paused,
            command=self.controls.refresh_views, bg=theme.PANEL, fg=theme.TEXT,
            selectcolor=theme.BACKGROUND, activebackground=theme.PANEL,
            activeforeground=theme.TEXT, disabledforeground=theme.MUTED,
            highlightthickness=0, font=FONT,
        )
        self.pause.pack(side='left', padx=8)
        self.stop = button(bar, 'Stop requests & drain', self.controls.stop_all, primary=True)
        self.stop.pack(side='right')
        if len(self.controls.comparison.simulators) > 1:
            label(bar, 'Shared controls', color=theme.MUTED, font=SMALL).pack(side='right', padx=10)

    def _make_sidebar(self, parent):
        label(parent, 'Elevators', font=BOLD, anchor='w').pack(fill='x', pady=(0, 8))
        self.car_cards = [CarCard(parent, car, i) for i, car in enumerate(self.sim.cars)]
        label(parent, 'Waiting passengers', font=BOLD, anchor='w').pack(fill='x', pady=(10, 6))
        self.floor_choice = tk.StringVar(parent, value=str(self.selected_floor))
        floor_row = tk.Frame(parent, bg=theme.PANEL)
        floor_row.pack(fill='x')
        label(floor_row, 'Floor', color=theme.MUTED).pack(side='left')
        picker = ttk.Combobox(
            floor_row, values=[str(floor) for floor in self.floor_numbers],
            textvariable=self.floor_choice, style='Dark.TCombobox', width=8, state='readonly',
        )
        picker.pack(side='right', fill='x', expand=True, padx=(8, 0))
        picker.bind('<<ComboboxSelected>>', lambda _event: self.select_floor(int(self.floor_choice.get())))
        self.floor_summary = label(parent, color=theme.MUTED, anchor='w', font=SMALL)
        self.floor_summary.pack(fill='x', pady=(8, 3))

        destination_panel = tk.Frame(parent, bg=theme.SURFACE)
        destination_panel.pack(fill='x')
        self.destinations = tk.Listbox(
            destination_panel, height=7, bg=theme.SURFACE, fg=theme.TEXT,
            selectbackground='#344e63', selectforeground=theme.TEXT,
            relief='flat', bd=0, highlightthickness=0, font=SMALL, exportselection=False,
        )
        scrollbar = ttk.Scrollbar(
            destination_panel, orient='vertical', command=self.destinations.yview,
            style='Dark.Vertical.TScrollbar',
        )
        scrollbar.pack(side='right', fill='y')
        self.destinations.pack(side='left', fill='both', expand=True, padx=5, pady=4)
        self.destinations.configure(yscrollcommand=scrollbar.set)
        self.last_destinations = None

    def select_floor(self, floor):
        self.selected_floor = floor
        self.floor_choice.set(str(floor))
        self.scene.select_floor(floor)
        self._update_destinations()

    def _update_destinations(self):
        counts = Counter(
            request['dst'] for request, _elevator in self.sim.waiting.values()
            if request['src'] == self.selected_floor
        )
        signature = (self.selected_floor, tuple(sorted(counts.items())))
        if signature == self.last_destinations:
            return
        self.last_destinations = signature
        count = sum(counts.values())
        self.floor_summary.configure(text=f'{count} waiting on floor {self.selected_floor}')
        previous_scroll = self.destinations.yview()[0] if self.destinations.size() else 0
        self.destinations.delete(0, 'end')
        if not counts:
            self.destinations.insert('end', 'No waiting passengers')
        else:
            for destination, total in sorted(counts.items()):
                up = destination > self.selected_floor
                arrow = '↑' if up else '↓'
                self.destinations.insert('end', f'{arrow}  Floor {destination}   × {total}')
                self.destinations.itemconfigure(self.destinations.size() - 1, foreground=theme.UP if up else theme.DOWN)
            self.destinations.yview_moveto(previous_scroll)

    def _close_requested(self):
        # Until every parallel run has drained, closing any window stops the
        # shared generator instead of silently discarding that simulation.
        if not self.controls.comparison.done:
            self.controls.stop_all()
            return
        if self.is_root:
            self.controls.root.destroy()
        else:
            self.controls.views.remove(self)
            self.window.destroy()

    def _mapped(self, event):
        if event.widget is self.window:
            self.update(force=True)

    def update(self, force=False):
        sim = self.sim
        state = (sim.t, sim.done, sim.generator.active, self.controls.paused.get())
        if not force and state == self.last_state:
            return
        self.last_state = state
        self.awt.set(theme.waiting_time(sim.average_waiting_time), theme.GREEN)
        self.clock.set(f'{sim.t:.1f} s')
        self.waiting.set(str(len(sim.waiting)))
        self.onboard.set(str(sum(len(car.on) for car in sim.cars)))
        self.picked_up.set(str(sim.picked_up))
        self.dropped_off.set(str(len(sim.journey_samples)))
        for card in self.car_cards:
            card.update()
        self._update_destinations()
        self.scene.render(force=force)
        if sim.done:
            status, color = 'Completed · Results saved', theme.GREEN
        elif self.controls.paused.get():
            status, color = 'Paused', theme.AMBER
        elif not sim.generator.active:
            status, color = 'Draining remaining passengers', theme.AMBER
        else:
            status, color = 'Generating requests', theme.GREEN
        self.status.configure(text=status, fg=color)
        self.stop.configure(state='normal' if self.controls.comparison.source.active else 'disabled')
        self.pause.configure(state='disabled' if self.controls.comparison.done else 'normal')


class SimulationController:
    STEP = 0.05
    TICK_MS = 10
    STEP_BUDGET_S = 0.015
    MAX_STEPS_PER_TICK = 32
    RENDER_INTERVAL_S = 1 / 20
    RENDER_BUDGET_S = 0.010
    BACKLOG_RENDER_INTERVAL_S = 0.20

    def __init__(self, root, comparison, building):
        self.root = root
        self.comparison = comparison
        self.speed = tk.DoubleVar(root, value=1.0)
        self.paused = tk.BooleanVar(root, value=False)
        self.antialias = tk.BooleanVar(root, value=ANTIALIAS_AVAILABLE)
        self.shading = tk.BooleanVar(root, value=True)
        self.actual_speed = tk.StringVar(root, value='Actual —')
        self.clock = SimulationClock(self.STEP)
        self.views = []
        self.render_index = 0
        self.sample_wall = None
        self.sample_sim = comparison.time
        self.speed.trace_add('write', self._speed_changed)
        self.paused.trace_add('write', self._pause_changed)
        configure_style(root)

        for index, sim in enumerate(comparison.simulators):
            window = root if index == 0 else tk.Toplevel(root)
            self.views.append(SimulationWindow(
                window, sim, building, self, is_root=index == 0,
            ))
        root.deiconify()

    def _speed_changed(self, *_args):
        self.clock.set_speed(self.speed.get(), monotonic())

    def _pause_changed(self, *_args):
        now = monotonic()
        paused = self.paused.get()
        changed = paused != self.clock.paused
        self.clock.set_paused(paused, now)
        if changed:
            self.sample_wall = now
            self.sample_sim = self.comparison.time
            self.actual_speed.set('Actual 0.00×' if paused else 'Actual —')

    def _measure_speed(self, now):
        if self.clock.paused:
            return
        if self.sample_wall is None:
            self.sample_wall = now
            self.sample_sim = self.comparison.time
            return
        elapsed = now - self.sample_wall
        if elapsed >= 1.0:
            observed = (self.comparison.time - self.sample_sim) / elapsed
            self.actual_speed.set(f'Actual {observed:.2f}×')
            self.sample_wall = now
            self.sample_sim = self.comparison.time

    def stop_all(self):
        self.comparison.stop()
        self.paused.set(False)
        self.refresh_views()

    def apply_graphics_settings(self):
        """Apply the shared choices to every open view, including hidden ones."""
        antialias = self.antialias.get()
        shading = self.shading.get()
        for view in self.views:
            view.scene.set_render_options(antialias, shading)

    def refresh_views(self):
        for view in self.views:
            if view.window.winfo_viewable():
                view.update(force=True)
                view.last_draw_at = monotonic()

    def _advance_simulation(self):
        """Consume elapsed-time credit in bounded, fixed-size steps."""
        self.clock.observe(monotonic())
        deadline = monotonic() + self.STEP_BUDGET_S
        steps = 0
        while self.clock.step_due and not self.comparison.done:
            self.comparison.step(self.STEP)
            self.clock.consume_step()
            steps += 1
            if steps >= self.MAX_STEPS_PER_TICK or monotonic() >= deadline:
                break

    def _render_due_views(self):
        """Stagger drawing across windows instead of redrawing every view at once."""
        if not self.views:
            return
        started = monotonic()
        count = len(self.views)
        # If the simulation is behind its target, lower the visual frame rate
        # temporarily. Round-robin selection keeps every visible view updated.
        interval = (
            self.BACKLOG_RENDER_INTERVAL_S
            if self.clock.step_due else self.RENDER_INTERVAL_S
        )
        for _ in range(count):
            index = self.render_index % count
            self.render_index = (index + 1) % count
            view = self.views[index]
            now = monotonic()
            if not view.window.winfo_viewable() or now - view.last_draw_at < interval:
                continue
            view.update()
            view.last_draw_at = monotonic()
            if view.last_draw_at - started >= self.RENDER_BUDGET_S:
                break

    def tick(self):
        # Drawing and RPC calls can take longer than the callback interval.
        # The monotonic clock accounts for that real elapsed time, rather than
        # assuming a callback always advances exactly TICK_MS milliseconds.
        self._advance_simulation()
        now = monotonic()
        self._measure_speed(now)
        if self.comparison.done:
            self.actual_speed.set('Actual —')
            self.refresh_views()
            return
        if not self.clock.paused:
            self._render_due_views()
        delay = 1 if self.clock.step_due else self.TICK_MS
        self.root.after(delay, self.tick)

    def run(self):
        now = monotonic()
        self.clock.start(now)
        self.sample_wall = now
        self.sample_sim = self.comparison.time
        self.tick()
        self.root.mainloop()


def run_gui(root, comparison, building):
    """Start the optional desktop presentation; owns no simulator resources."""
    SimulationController(root, comparison, building).run()
