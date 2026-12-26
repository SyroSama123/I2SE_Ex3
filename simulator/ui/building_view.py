"""Read-only 3D view of a simulator state.

The cutaway omits the walls in front of the elevator shafts. Real floor
numbers are world heights, including basements and gaps in sparse buildings.
"""
from collections import defaultdict
from math import cos, pi, sin
import tkinter as tk

from shared.common import floors
from simulator.ui import theme
from simulator.ui.geometry import Camera, Renderer, box_faces, clamp
from simulator.ui.raster import ANTIALIAS_AVAILABLE, AntialiasedScene


class BuildingCanvas(tk.Canvas):
    SHAFT_WIDTH = 2.05
    LOBBY_WIDTH = 9.5
    DECK_DEPTH = 1.4

    def __init__(self, parent, building, sim, on_floor_selected):
        super().__init__(parent, bg=theme.BACKGROUND, highlightthickness=0)
        self.sim = sim
        self.on_floor_selected = on_floor_selected
        self.floors = floors(building['floors'])
        self.lobby_floor = building.get('metadata', {}).get('lobby_floor', self.floors[0])
        self.selected_floor = self.lobby_floor
        self.lobby_x = len(sim.cars) * self.SHAFT_WIDTH + 0.30
        self.right_x = self.lobby_x + self.LOBBY_WIDTH
        self.car_service = [frozenset(floors(car.e['floors'])) for car in sim.cars]
        self.camera = Camera((
            -0.4, self.right_x + 0.4, -0.2, self.DECK_DEPTH,
            self.floors[0] - 0.22, self.floors[-1] + 0.92,
        ))
        self.antialias = ANTIALIAS_AVAILABLE
        self.shading = True
        self.raster = AntialiasedScene(self, self.camera)
        self.on_view_changed = None
        self.structure_dirty = True
        self.last_state = None
        self.drag = None
        self.bind('<Configure>', self._resize)
        self.bind('<ButtonPress-1>', self._start_orbit)
        self.bind('<B1-Motion>', self._orbit)
        self.bind('<ButtonRelease-1>', self._end_orbit)
        self.bind('<ButtonPress-3>', self._start_pan)
        self.bind('<B3-Motion>', self._pan)
        self.bind('<ButtonRelease-3>', self._end_pan)
        self.bind('<MouseWheel>', self._wheel)
        self.bind('<Button-4>', lambda event: self._zoom(event, 1.15))
        self.bind('<Button-5>', lambda event: self._zoom(event, 1 / 1.15))

    def _resize(self, event):
        self.camera.resize(event.width, event.height)
        self._camera_changed()

    @property
    def antialias_available(self):
        return ANTIALIAS_AVAILABLE

    @property
    def antialias_active(self):
        return self.camera.is_3d and self.antialias and self.antialias_available

    @property
    def shading_active(self):
        return self.camera.is_3d and self.shading

    def set_render_options(self, antialias, shading):
        """Apply session preferences without changing this window's camera."""
        previous = (self.antialias_active, self.shading_active)
        self.antialias = bool(antialias) and self.antialias_available
        self.shading = bool(shading)
        if previous == (self.antialias_active, self.shading_active):
            return

        self.structure_dirty = True
        if not self.antialias_active:
            self.raster.clear()
        # Hidden windows keep their new settings and redraw when mapped.
        if self.winfo_viewable():
            self.render(force=True)

    def _camera_changed(self):
        self.structure_dirty = True
        if self.on_view_changed is not None:
            self.on_view_changed()
        self.render(force=True)

    def reset_view(self):
        self.camera.reset()
        self._camera_changed()

    def front_view(self):
        self.camera.reset(front=True)
        self._camera_changed()

    def select_floor(self, floor):
        self.selected_floor = floor
        self.render(force=True)

    def _start_orbit(self, event):
        self.drag = (event.x, event.y, event.x, event.y, False)

    def _orbit(self, event):
        if self.drag is None:
            return
        start_x, start_y, last_x, last_y, moved = self.drag
        moved = moved or abs(event.x - start_x) + abs(event.y - start_y) >= 4
        if moved:
            self.camera.orbit(event.x - last_x, event.y - last_y)
            self._camera_changed()
        self.drag = (start_x, start_y, event.x, event.y, moved)

    def _end_orbit(self, event):
        if self.drag is not None and not self.drag[-1]:
            floor = self._floor_at(event.x, event.y)
            if floor is not None:
                self.on_floor_selected(floor)
        self.drag = None

    def _start_pan(self, event):
        self.drag = (event.x, event.y)

    def _pan(self, event):
        if self.drag is None or len(self.drag) != 2:
            return
        x, y = self.drag
        self.camera.pan(event.x - x, event.y - y)
        self.drag = (event.x, event.y)
        self._camera_changed()

    def _end_pan(self, _event):
        self.drag = None

    def _wheel(self, event):
        factor = 1.15 if event.delta > 0 else 1 / 1.15
        if event.delta:
            self._zoom(event, factor)

    def _zoom(self, event, factor):
        self.camera.zoom_at(factor, event.x, event.y)
        self._camera_changed()

    def _floor_at(self, x, y):
        """Pick the nearest projected floor band, rather than a screen row."""
        best = None
        best_distance = max(8, self.camera.floor_spacing * 0.55)
        for floor in self.floors:
            ax, ay = self.camera.project((-0.65, -0.10, floor + 0.35))
            bx, by = self.camera.project((self.right_x + 0.6, -0.10, floor + 0.35))
            dx, dy = bx - ax, by - ay
            fraction = clamp(((x - ax) * dx + (y - ay) * dy) / max(1e-9, dx * dx + dy * dy), 0, 1)
            distance = ((x - ax - fraction * dx) ** 2 + (y - ay - fraction * dy) ** 2) ** 0.5
            if distance < best_distance:
                best, best_distance = floor, distance
        return best

    def _shaft_center(self, index):
        return (index + 0.5) * self.SHAFT_WIDTH

    def _deck_color(self, floor):
        return '#384c56' if floor == self.lobby_floor else '#273543'

    def _draw_structure(self):
        self.delete('structure')
        if self.antialias_active:
            renderer = self.raster.begin_structure(self.shading_active)
        else:
            renderer = Renderer(self, self.camera, 'structure', shading=self.shading_active)
        deck_faces = []
        for floor in self.floors:
            color = self._deck_color(floor)
            deck_faces.extend(box_faces(
                self.camera, self.lobby_x, self.right_x, 0, self.DECK_DEPTH,
                floor - 0.11, floor, color, '#344456',
            ))
        renderer.faces(deck_faces)

        # Rear columns visually connect the floor slabs while leaving the
        # elevator shafts and waiting area unobstructed from the front.
        for x in (self.lobby_x, self.right_x):
            renderer.line(
                ((x, self.DECK_DEPTH, self.floors[0] - 0.11),
                 (x, self.DECK_DEPTH, self.floors[-1])),
                '#425667', width=2,
            )

        for floor in self.floors:
            line_color = '#405767' if floor == self.lobby_floor else '#263442'
            renderer.line(
                ((0, self.DECK_DEPTH, floor), (self.lobby_x, self.DECK_DEPTH, floor)),
                line_color,
            )
        for index, served in enumerate(self.car_service):
            center = self._shaft_center(index)
            bottom, top = min(served) - 0.11, max(served) + 0.83
            # Two rear guide rails. Gaps between served floors remain visible.
            for x in (center - 0.71, center + 0.71):
                renderer.line(((x, 1.15, bottom), (x, 1.15, top)), '#3b4b5c')
            for floor in sorted(served):
                renderer.line(
                    ((center - 0.71, 1.15, floor), (center + 0.71, 1.15, floor)),
                    '#506477', width=2 if self.camera.scale >= 22 else 1,
                )
            renderer.text(
                (center, 0, top + 0.18), self.sim.cars[index].id,
                theme.CAR_COLORS[index % len(theme.CAR_COLORS)], bold=True,
            )

        # Avoid overlapping labels on very tall buildings at the fit zoom.
        previous_y = float('-inf')
        for floor in reversed(self.floors):
            point = (-0.30, -0.10, floor + 0.31)
            _, screen_y = self.camera.project(point)
            if screen_y - previous_y >= 11:
                renderer.text(point, str(floor), theme.MUTED, size=8, anchor='e')
                previous_y = screen_y
        self.tag_lower('structure')
        self.structure_dirty = False

    @staticmethod
    def _door_fraction(car, now):
        if car.phase == 'opening':
            return clamp(1 - (car.until - now) / max(1e-9, car.e['door_open_s']), 0, 1)
        if car.phase == 'boarding':
            return 1.0
        if car.phase == 'closing':
            return clamp((car.until - now) / max(1e-9, car.e['door_close_s']), 0, 1)
        return 0.0

    def _draw_car(self, renderer, index, car):
        center = self._shaft_center(index)
        x0, x1 = center - 0.75, center + 0.75
        z0, z1 = car.pos + 0.02, car.pos + 0.81
        color = theme.CAR_COLORS[index % len(theme.CAR_COLORS)]
        if not self.camera.visible((
            (x0, -0.07, z0), (x0, 0.91, z1),
            (x1, -0.07, z0), (x1, 0.91, z1),
        )):
            return
        renderer.faces(box_faces(
            self.camera, x0, x1, -0.07, 0.91, z0, z1,
            theme.shade(color, 0.66), outline=color,
        ))
        # An actual opening in the front plane, with two sliding door panels.
        door_y = -0.084
        left, right = x0 + 0.09, x1 - 0.09
        bottom, top = z0 + 0.08, z1 - 0.12

        def door_rect(a, b, c, d, fill):
            if b > a and d > c:
                renderer.polygon(
                    ((a, door_y, c), (b, door_y, c), (b, door_y, d), (a, door_y, d)),
                    fill,
                )

        opened = self._door_fraction(car, self.sim.t)
        door_rect(left, right, bottom, top, '#101b25')
        panel_width = (right - left) * (1 - opened) / 2
        panel_color = renderer.surface_color(theme.shade(color, 0.82), (0, -1, 0))
        door_rect(left, left + panel_width, bottom, top, panel_color)
        door_rect(right - panel_width, right, bottom, top, panel_color)
        if opened <= 0.02:
            renderer.line(
                ((center, door_y, bottom), (center, door_y, top)), '#24313e',
            )
        if opened > 0.02:
            # A small lit threshold indicates opening/boarding/closing.
            door_rect(left, right, bottom, bottom + 0.035, theme.GREEN)

        count, limit, ratio, capacity_color = theme.capacity(car)
        door_rect(left, right, z1 - 0.08, z1 - 0.035, '#0e1821')
        door_rect(left, left + (right - left) * min(ratio, 1), z1 - 0.08, z1 - 0.035, capacity_color)
        if self.camera.scale >= 19:
            renderer.text(
                (center, -0.11, z0 + 0.02), f'{count}/{limit}',
                theme.TEXT, size=8, anchor='s', bold=True,
            )

    def _passenger_shadow(self, renderer, x, floor):
        """A subtle directional contact shadow on the waiting-area slab."""
        if not renderer.shading:
            return
        base = renderer.surface_color(self._deck_color(floor), (0, 0, 1))
        # The light comes from the upper left/front, so shadows fall right/back.
        points = tuple(
            (
                x + 0.065 + 0.155 * cos(2 * pi * step / 16),
                0.17 + 0.135 * sin(2 * pi * step / 16),
                floor + 0.004,
            )
            for step in range(16)
        )
        renderer.polygon(points, theme.shade(base, 0.60))

    def _draw_passengers(self, renderer, waiting):
        # Keep individual destinations readable when space permits. The exact
        # counts and full destination breakdown remain available in the panel.
        pixels_per_slot = 29 if self.camera.floor_spacing >= 17 else 10
        usable = self.LOBBY_WIDTH - 1.2
        width = self.camera.scale * self.camera.cy * usable
        slots = max(1, min(32, int(width / pixels_per_slot)))
        spacing = usable / slots
        for floor, requests in waiting.items():
            if not self.camera.visible((
                (self.lobby_x, 0, floor), (self.right_x, 0, floor + 0.6),
                (self.lobby_x, 0, floor + 0.6), (self.right_x, 0, floor),
            )):
                continue
            visible = requests if len(requests) <= slots else requests[:max(1, slots - 1)]
            for index, request in enumerate(visible):
                x = self.lobby_x + 0.30 + (index + 0.5) * spacing
                z = floor + 0.025
                color = theme.UP if request['dst'] > floor else theme.DOWN
                # A standing 3D marker above the floor slab.
                self._passenger_shadow(renderer, x, floor)
                renderer.faces(box_faces(
                    self.camera, x - 0.105, x + 0.105, 0.02, 0.22,
                    z, z + 0.32, color,
                ))
                if self.camera.floor_spacing >= 17:
                    renderer.text(
                        (x, -0.12, z + 0.50), str(request['dst']), theme.TEXT, size=8,
                    )
            # Always expose the actual count, not only the visible markers.
            if len(requests) > len(visible):
                label = f'{len(requests)} (+{len(requests) - len(visible)})'
            else:
                label = str(len(requests))
            if self.camera.floor_spacing >= 11 or floor == self.selected_floor:
                renderer.text(
                    (self.right_x + 0.13, 0, floor + 0.32), label,
                    theme.ACCENT, size=8, anchor='w', bold=True,
                )

    def render(self, force=False):
        if self.winfo_width() < 50 or self.winfo_height() < 50:
            return
        # Do not redraw an idle building merely because simulation time moved.
        # A moving cabin or door, changed occupancy, waiting requests and floor
        # selection are the only simulation values used by this renderer.
        state = (
            self.selected_floor,
            tuple(self.sim.waiting),
            tuple(
                (car.pos, self._door_fraction(car, self.sim.t), len(car.on))
                for car in self.sim.cars
            ),
        )
        if not force and not self.structure_dirty and state == self.last_state:
            return
        if not self.antialias_active:
            self.raster.clear()
        if self.structure_dirty:
            self._draw_structure()
        self.delete('live')
        if self.antialias_active:
            renderer = self.raster.begin_frame(self.shading_active)
        else:
            renderer = Renderer(self, self.camera, 'live', shading=self.shading_active)

        # Selected floor outline is intentionally above the static model.
        floor = self.selected_floor
        renderer.line(
            ((self.lobby_x, -0.02, floor), (self.right_x, -0.02, floor)),
            theme.ACCENT, width=2,
        )
        renderer.text(
            (-0.30, -0.12, floor + 0.31), str(floor),
            theme.ACCENT, size=9, anchor='e', bold=True,
        )
        waiting = defaultdict(list)
        for request, _assigned_elevator in self.sim.waiting.values():
            waiting[request['src']].append(request)
        self._draw_passengers(renderer, waiting)
        # Draw farthest cabins first. Shaft walls are intentionally omitted so
        # an entire car remains visible even for a dense high-rise.
        order = sorted(
            enumerate(self.sim.cars),
            key=lambda entry: self.camera.depth((
                (self._shaft_center(entry[0]), 0.4, entry[1].pos + 0.4),
            )),
            reverse=True,
        )
        for index, car in order:
            self._draw_car(renderer, index, car)
        if self.antialias_active:
            self.raster.present()
        self.last_state = state
