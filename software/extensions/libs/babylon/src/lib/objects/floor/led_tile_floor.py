from __future__ import annotations

import numpy as np

from core.utils.dict_utils import update_dict
from extensions.libs.babylon.src.babylon import BabylonObject


class LedTileFloor(BabylonObject):
    """Illuminated tile floor: every tile is framed by an LED strip, 4 edges x N segments.

    Mirrors the IdeenExpo 2026 floor (`extensions/hardware/led_tiles`): pixels are indexed
    [tile_y, tile_x, edge, segment, rgb] in the world frame, edges N=0, E=1, S=2, W=3, segments run
    along +x (N/S) and +y (E/W). Use `attach(controller)` to mirror a `TileController` directly.
    """
    type = 'led_tile_floor'

    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, **kwargs)
        default_config = {
            'tiles_x': 8,
            'tiles_y': 4,
            'tile_size': 0.5,
            'origin': [0.0, 0.0],  # world position of the tile grid's bottom-left corner
            'segments': 5,
            'inset': 0.02,  # strip distance from the tile border [m]
            'line_width': 0.026,  # glowing strip width [m]
            'glow_intensity': 1.3,
            'pixels_per_meter': 256,
        }
        self.config = update_dict(self.config, default_config, kwargs, allow_add=True)
        c = self.config
        self.pixels = np.zeros((c['tiles_y'], c['tiles_x'], 4, c['segments'], 3), dtype=np.uint8)
        self._dirty = True

    # === API ==========================================================================================================
    def set_pixels(self, pixels: np.ndarray, push: bool = True):
        self.pixels = np.asarray(pixels, dtype=np.uint8).copy()
        self._dirty = True
        if push:
            self.push()

    def attach(self, controller):
        """Mirror a TileController (marks dirty on every change; call `push()` at your viz rate)."""

        def _listener(frame):
            self.pixels = frame.composited()
            self._dirty = True

        controller.add_listener(_listener)
        _listener(controller.get_frame())

    def push(self, force: bool = False):
        """Send the pixels to the frontend if they changed."""
        if self._dirty or force:
            self._dirty = False
            self.update()

    # === BABYLON ======================================================================================================
    def getConfig(self) -> dict:
        return {**self.config}

    def getData(self) -> dict:
        # flat list of 0..255 ints, order [y][x][edge][segment][rgb]
        return {'pixels': self.pixels.reshape(-1).tolist()}
