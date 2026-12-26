"""Small orthographic 3D renderer for the open-front building diagram.

World coordinates are (x, depth, floor). All geometry uses these coordinates;
the camera projects them to the selected renderer. Opaque solids use visible
face selection and painter ordering. Lighting is optional and independent
of the canvas or supersampled raster backend.
"""
from dataclasses import dataclass
from math import cos, radians, sin, sqrt

from simulator.ui.theme import shade


Point = tuple[float, float, float]


@dataclass(frozen=True)
class Face:
    points: tuple[Point, ...]
    color: str
    normal: Point
    outline: str = ''


# A fixed light above, in front of and slightly to the left of the model.
# Keeping it in world space makes illumination consistent while orbiting.
_light = (-0.45, -0.52, 0.73)
_light_length = sqrt(sum(component ** 2 for component in _light))
LIGHT_DIRECTION = tuple(component / _light_length for component in _light)
AMBIENT_LIGHT = 0.60
DIFFUSE_LIGHT = 0.82


def surface_color(color, normal, enabled):
    """Ambient plus Lambertian directional lighting for a solid face."""
    if not enabled:
        return color
    diffuse = max(0.0, sum(a * b for a, b in zip(normal, LIGHT_DIRECTION)))
    return shade(color, AMBIENT_LIGHT + DIFFUSE_LIGHT * diffuse)


def clamp(value, low, high):
    return max(low, min(high, value))


class Camera:
    """An orbit camera with automatic fit, independent pan and zoom."""

    DEFAULT_YAW = 24.0
    DEFAULT_PITCH = 18.0

    def __init__(self, bounds):
        self.bounds = bounds
        self.width = 1
        self.height = 1
        self.reset()

    def reset(self, front=False):
        self.yaw = 0.0 if front else self.DEFAULT_YAW
        self.pitch = 0.0 if front else self.DEFAULT_PITCH
        self.zoom = 1.0
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.update()

    def resize(self, width, height):
        self.width = width
        self.height = height
        self.update()

    def orbit(self, dx, dy):
        # Limit the orbit to the open side of the cutaway. There is no rear wall.
        self.yaw = clamp(self.yaw + dx * 0.35, -48, 48)
        self.pitch = clamp(self.pitch - dy * 0.25, 0, 34)
        self.update()

    def pan(self, dx, dy):
        self.pan_x += dx
        self.pan_y += dy

    def zoom_at(self, factor, x, y):
        old_zoom = self.zoom
        self.zoom = clamp(old_zoom * factor, 0.65, 8.0)
        ratio = self.zoom / old_zoom
        # Preserve the world point under the mouse.
        self.pan_x = x - self.center_x - ratio * (x - self.center_x - self.pan_x)
        self.pan_y = y - self.center_y - ratio * (y - self.center_y - self.pan_y)

    def update(self):
        yaw, pitch = radians(self.yaw), radians(self.pitch)
        self.cy, self.sy = cos(yaw), sin(yaw)
        self.cp, self.sp = cos(pitch), sin(pitch)
        x0, x1, y0, y1, z0, z1 = self.bounds
        corners = [
            self.view((x, y, z))
            for x in (x0, x1)
            for y in (y0, y1)
            for z in (z0, z1)
        ]
        left, right = min(v[0] for v in corners), max(v[0] for v in corners)
        bottom, top = min(v[1] for v in corners), max(v[1] for v in corners)
        self.world_x = (left + right) / 2
        self.world_y = (bottom + top) / 2
        # Leave room for the floor numbers and passenger-count labels.
        self.center_x = self.width / 2
        self.center_y = self.height / 2
        self.fit_scale = max(0.05, min(
            max(1, self.width - 100) / max(0.1, right - left),
            max(1, self.height - 72) / max(0.1, top - bottom),
        ))

    @property
    def is_3d(self):
        return abs(self.yaw) > 1e-6 or abs(self.pitch) > 1e-6

    @property
    def scale(self):
        return self.fit_scale * self.zoom

    @property
    def floor_spacing(self):
        return self.cp * self.scale

    def view(self, point):
        x, y, z = point
        horizontal = self.cy * x + self.sy * y
        depth = -self.sy * x + self.cy * y
        vertical = self.sp * depth + self.cp * z
        # Larger depth is farther from the viewer.
        distance = self.cp * depth - self.sp * z
        return horizontal, vertical, distance

    def project(self, point):
        x, y, _ = self.view(point)
        return (
            self.center_x + self.pan_x + (x - self.world_x) * self.scale,
            self.center_y + self.pan_y - (y - self.world_y) * self.scale,
        )

    def depth(self, points):
        return sum(self.view(point)[2] for point in points) / len(points)

    def visible(self, points, margin=24):
        """Cull groups wholly outside the viewport when zoomed or panned."""
        projected = [self.project(point) for point in points]
        return (
            max(x for x, _ in projected) >= -margin
            and min(x for x, _ in projected) <= self.width + margin
            and max(y for _, y in projected) >= -margin
            and min(y for _, y in projected) <= self.height + margin
        )


def box_faces(camera, x0, x1, y0, y1, z0, z1, color, outline=''):
    """Return the visible surfaces of a rectangular solid.

    The camera always faces the open front, so the rear and underside are
    hidden. The visible side depends on the sign of the camera's yaw.
    """
    front = (
        (x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)
    )
    faces = [Face(front, color, (0, -1, 0), outline)]
    if camera.pitch > 0:
        top = (
            (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)
        )
        faces.append(Face(top, color, (0, 0, 1), outline))
    if camera.yaw > 0:
        side = (
            (x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)
        )
        faces.append(Face(side, color, (1, 0, 0), outline))
    elif camera.yaw < 0:
        side = (
            (x0, y0, z0), (x0, y1, z0), (x0, y1, z1), (x0, y0, z1)
        )
        faces.append(Face(side, color, (-1, 0, 0), outline))
    return faces


class Renderer:
    """Canvas drawing helpers. Scene layers share the same 3D camera."""

    def __init__(self, canvas, camera, tag, shading=False):
        self.canvas = canvas
        self.camera = camera
        self.tag = tag
        self.shading = shading

    def surface_color(self, color, normal):
        return surface_color(color, normal, self.shading)

    def coordinates(self, points):
        return [coordinate for point in points for coordinate in self.camera.project(point)]

    def polygon(self, points, color, outline=''):
        self.canvas.create_polygon(
            *self.coordinates(points), fill=color, outline=outline, tags=(self.tag,)
        )

    def faces(self, faces):
        for face in sorted(faces, key=lambda item: self.camera.depth(item.points), reverse=True):
            color = self.surface_color(face.color, face.normal)
            self.polygon(face.points, color, face.outline)

    def line(self, points, color, width=1):
        self.canvas.create_line(
            *self.coordinates(points), fill=color, width=width, tags=(self.tag,)
        )

    def text(self, point, text, color, size=9, anchor='center', bold=False):
        x, y = self.camera.project(point)
        font = ('Segoe UI', size, 'bold' if bold else 'normal')
        self.canvas.create_text(
            x, y, text=text, fill=color, font=font, anchor=anchor, tags=(self.tag,)
        )
