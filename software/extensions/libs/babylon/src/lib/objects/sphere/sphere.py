import dataclasses

import numpy as np

from core.utils.dataclass_utils import update_dataclass_from_dict
from core.utils.dict_utils import update_dict
from extensions.libs.babylon.src.babylon import BabylonObject


@dataclasses.dataclass
class SphereData:
    x: float = 0
    y: float = 0
    z: float = 0
    orientation: np.ndarray = dataclasses.field(default_factory=lambda: np.asarray([1, 0, 0, 0]))


class Sphere(BabylonObject):
    """A sphere primitive (e.g. a ball) for the Babylon visualization.

    Position is the sphere center in z-up world coordinates. With ``markers > 0`` small grey
    dots are placed on the surface (like reflective OptiTrack markers), which makes the
    rotation of a rolling ball visible.
    """
    type = 'sphere'

    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, **kwargs)

        default_config = {
            'color': [1.0, 0.85, 0.1],
            'diameter': 0.1,
            'segments': 24,
            'alpha': 1.0,
            'accept_shadows': True,
            'markers': 0,
            'marker_diameter': 0.018,
            'marker_color': [0.85, 0.85, 0.9],
        }
        self.config = update_dict(self.config, default_config, kwargs, allow_add=True)
        self.data = SphereData()
        update_dataclass_from_dict(self.data, kwargs)

    def setPosition(self, x=None, y=None, z=None):
        if x is not None:
            self.data.x = x
        if y is not None:
            self.data.y = y
        if z is not None:
            self.data.z = z
        self.update()

    def setOrientation(self, quat=None):
        if quat is not None:
            self.data.orientation = np.asarray(quat, dtype=float)
            self.update()

    def set_state(self, x: float, y: float, z: float, quat=None):
        """Set position and (optionally) orientation with a single update message."""
        self.data.x, self.data.y, self.data.z = x, y, z
        if quat is not None:
            self.data.orientation = np.asarray(quat, dtype=float)
        self.update()

    def getConfig(self) -> dict:
        return {**self.config}

    def getData(self) -> dict:
        return {
            'position': {
                'x': float(self.data.x),
                'y': float(self.data.y),
                'z': float(self.data.z),
            },
            'orientation': self.data.orientation.tolist(),
        }
