"""Optional supersampled scene backend.

Rasterize geometry at two times the viewport's width and height, then
downsample with a Lanczos filter. The structural layer is cached until
the camera, viewport or lighting changes. Labels still use Tk's native
text rendering at the actual window resolution.
"""

from simulator.ui import theme
from simulator.ui.geometry import Renderer

try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:
    # A base/headless installation still runs the simulator normally.
    Image = ImageDraw = ImageTk = None


ANTIALIAS_AVAILABLE = Image is not None and hasattr(Image, 'Resampling')
SUPERSAMPLE = 2


class RasterRenderer(Renderer):
    """Draw the same projected geometry as Renderer, but to a larger image."""

    def __init__(self, canvas, camera, tag, image, shading=False):
        super().__init__(canvas, camera, tag, shading=shading)
        self.draw = ImageDraw.Draw(image)

    def pixels(self, points):
        return [
            (round(x * SUPERSAMPLE), round(y * SUPERSAMPLE))
            for x, y in (self.camera.project(point) for point in points)
        ]

    def polygon(self, points, color, outline=''):
        pixels = self.pixels(points)
        self.draw.polygon(pixels, fill=color)
        if outline:
            self.draw.line(
                pixels + [pixels[0]], fill=outline, width=SUPERSAMPLE,
            )

    def line(self, points, color, width=1):
        self.draw.line(
            self.pixels(points), fill=color,
            width=max(1, round(width * SUPERSAMPLE)),
        )


class AntialiasedScene:
    """Own the cached background, current frame, and displayed Tk image."""

    def __init__(self, canvas, camera):
        self.canvas = canvas
        self.camera = camera
        self.structure = None
        self.frame = None
        self.photo = None
        self.item = None

    def begin_structure(self, shading):
        width = self.camera.width * SUPERSAMPLE
        height = self.camera.height * SUPERSAMPLE
        self.structure = Image.new('RGB', (width, height), theme.BACKGROUND)
        return RasterRenderer(
            self.canvas, self.camera, 'structure', self.structure, shading,
        )

    def begin_frame(self, shading):
        # Keep the static geometry intact while drawing moving cabins and people.
        self.frame = self.structure.copy()
        return RasterRenderer(
            self.canvas, self.camera, 'live', self.frame, shading,
        )

    def present(self):
        size = (self.camera.width, self.camera.height)
        filtered = self.frame.resize(size, Image.Resampling.LANCZOS)
        photo = ImageTk.PhotoImage(filtered, master=self.canvas)
        if self.item is None:
            self.item = self.canvas.create_image(
                0, 0, anchor='nw', image=photo, tags=('aa_frame',),
            )
        else:
            self.canvas.itemconfigure(self.item, image=photo)

        # Keep a reference to the Tk image and place it below the native text.
        self.photo = photo
        self.canvas.tag_lower(self.item)
        self.frame = None

    def clear(self):
        """Release raster memory when AA is off or the camera is straight-on."""
        if self.item is not None:
            self.canvas.delete(self.item)
        self.item = None
        self.photo = None
        self.structure = None
        self.frame = None
