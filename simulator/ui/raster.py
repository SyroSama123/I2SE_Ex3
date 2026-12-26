"""Optional supersampled scene backend with cached, incremental rendering.

The whole static structure is filtered once when the camera or lighting
changes. Moving geometry is collected into screen-space tiles; only tiles
whose content changed are redrawn, filtered and uploaded to Tk. Text remains
native Tk text at the actual window resolution.
"""

from collections import defaultdict
from dataclasses import dataclass

from simulator.ui import theme
from simulator.ui.geometry import Renderer

try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:
    # A base/headless installation still runs the simulator normally.
    Image = ImageDraw = ImageTk = None


ANTIALIAS_AVAILABLE = Image is not None and hasattr(Image, 'Resampling')
SUPERSAMPLE = 2
TILE_SIZE = 128
# Lanczos has a radius of three output pixels. A slightly larger overlap
# ensures that independently filtered tiles blend seamlessly at their edges.
FILTER_MARGIN = 4


@dataclass(frozen=True)
class Primitive:
    kind: str
    pixels: tuple[tuple[int, int], ...]
    color: str
    outline: str = ''
    width: int = 1

    def draw(self, target, origin_x=0, origin_y=0):
        points = [(x - origin_x, y - origin_y) for x, y in self.pixels]
        if self.kind == 'polygon':
            target.polygon(points, fill=self.color)
            if self.outline:
                target.line(
                    points + [points[0]], fill=self.outline, width=SUPERSAMPLE,
                )
        else:
            target.line(points, fill=self.color, width=self.width)


class RasterRenderer(Renderer):
    """Project drawing commands into supersampled screen coordinates."""

    def __init__(self, canvas, camera, tag, image=None, shading=False):
        super().__init__(canvas, camera, tag, shading=shading)
        self.target = ImageDraw.Draw(image) if image is not None else None

    def pixels(self, points):
        return tuple(
            (round(x * SUPERSAMPLE), round(y * SUPERSAMPLE))
            for x, y in (self.camera.project(point) for point in points)
        )

    def emit(self, primitive):
        primitive.draw(self.target)

    def polygon(self, points, color, outline=''):
        self.emit(Primitive('polygon', self.pixels(points), color, outline))

    def line(self, points, color, width=1):
        self.emit(Primitive(
            'line', self.pixels(points), color, width=max(1, round(width * SUPERSAMPLE)),
        ))


class TileRenderer(RasterRenderer):
    """Collect live primitives into the tiles they can affect.

    Each tile preserves the original drawing order. Including the filter
    margin ensures a primitive just outside a tile still contributes to
    its antialiased edge.
    """

    def __init__(self, canvas, camera, shading):
        super().__init__(canvas, camera, 'live', shading=shading)
        self.tiles = defaultdict(list)

    def emit(self, primitive):
        padding = FILTER_MARGIN + max(primitive.width, SUPERSAMPLE) / SUPERSAMPLE
        left = min(x for x, _ in primitive.pixels) / SUPERSAMPLE - padding
        top = min(y for _, y in primitive.pixels) / SUPERSAMPLE - padding
        right = max(x for x, _ in primitive.pixels) / SUPERSAMPLE + padding
        bottom = max(y for _, y in primitive.pixels) / SUPERSAMPLE + padding

        # Clamp to the visible viewport before iterating tile indices.
        if right < 0 or bottom < 0 or left >= self.camera.width or top >= self.camera.height:
            return
        first_col = max(0, int(left // TILE_SIZE))
        last_col = min((self.camera.width - 1) // TILE_SIZE, int(right // TILE_SIZE))
        first_row = max(0, int(top // TILE_SIZE))
        last_row = min((self.camera.height - 1) // TILE_SIZE, int(bottom // TILE_SIZE))
        for row in range(first_row, last_row + 1):
            for col in range(first_col, last_col + 1):
                self.tiles[(col, row)].append(primitive)


@dataclass
class DisplayTile:
    item: int
    photo: object
    primitives: tuple[Primitive, ...]


class AntialiasedScene:
    """Own the cached structure, live tile images and native Tk image items."""

    def __init__(self, canvas, camera):
        self.canvas = canvas
        self.camera = camera
        self.structure = None
        self.frame = None
        self.base_photo = None
        self.base_item = None
        self.tiles = {}

    def begin_structure(self, shading):
        self.clear()
        width = self.camera.width * SUPERSAMPLE
        height = self.camera.height * SUPERSAMPLE
        self.structure = Image.new('RGB', (width, height), theme.BACKGROUND)
        return RasterRenderer(
            self.canvas, self.camera, 'structure', self.structure, shading,
        )

    def _present_structure(self):
        if self.base_item is not None:
            return
        size = (self.camera.width, self.camera.height)
        filtered = self.structure.resize(size, Image.Resampling.LANCZOS)
        self.base_photo = ImageTk.PhotoImage(filtered, master=self.canvas)
        self.base_item = self.canvas.create_image(
            0, 0, anchor='nw', image=self.base_photo, tags=('aa_structure',),
        )
        self.canvas.tag_lower(self.base_item)

    def begin_frame(self, shading):
        self._present_structure()
        self.frame = TileRenderer(self.canvas, self.camera, shading)
        return self.frame

    def _tile_image(self, key, primitives):
        """Composite and filter a small padded region of the static scene."""
        col, row = key
        x0, y0 = col * TILE_SIZE, row * TILE_SIZE
        x1 = min(x0 + TILE_SIZE, self.camera.width)
        y1 = min(y0 + TILE_SIZE, self.camera.height)
        px0 = max(0, x0 - FILTER_MARGIN)
        py0 = max(0, y0 - FILTER_MARGIN)
        px1 = min(self.camera.width, x1 + FILTER_MARGIN)
        py1 = min(self.camera.height, y1 + FILTER_MARGIN)

        padded = self.structure.crop((
            px0 * SUPERSAMPLE, py0 * SUPERSAMPLE,
            px1 * SUPERSAMPLE, py1 * SUPERSAMPLE,
        ))
        draw = ImageDraw.Draw(padded)
        for primitive in primitives:
            primitive.draw(draw, px0 * SUPERSAMPLE, py0 * SUPERSAMPLE)

        filtered = padded.resize((px1 - px0, py1 - py0), Image.Resampling.LANCZOS)
        tile = filtered.crop((x0 - px0, y0 - py0, x1 - px0, y1 - py0))
        return x0, y0, ImageTk.PhotoImage(tile, master=self.canvas)

    def present(self):
        current = self.frame.tiles
        # Where live geometry has moved away, the unchanged base is revealed.
        for key in self.tiles.keys() - current.keys():
            self.canvas.delete(self.tiles.pop(key).item)

        for key, commands in current.items():
            primitives = tuple(commands)
            cached = self.tiles.get(key)
            if cached is not None and cached.primitives == primitives:
                continue
            x, y, photo = self._tile_image(key, primitives)
            if cached is None:
                item = self.canvas.create_image(
                    x, y, anchor='nw', image=photo, tags=('aa_tile',),
                )
            else:
                item = cached.item
                self.canvas.itemconfigure(item, image=photo)
            # Place all tiles above the base, but underneath native labels.
            self.canvas.tag_raise(item, self.base_item)
            self.tiles[key] = DisplayTile(item, photo, primitives)
        self.frame = None

    def clear(self):
        """Release raster memory when AA is off or the view changes."""
        for tile in self.tiles.values():
            self.canvas.delete(tile.item)
        self.tiles.clear()
        if self.base_item is not None:
            self.canvas.delete(self.base_item)
        self.base_item = None
        self.base_photo = None
        self.structure = None
        self.frame = None
