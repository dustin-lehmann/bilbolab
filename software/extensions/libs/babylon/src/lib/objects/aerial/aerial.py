"""Babylon objects for aerial demos: quadrotor (Crazyflie-like), ring gate on a pole, 3D path (tube)."""
from __future__ import annotations

import math

import numpy as np

from core.utils.dict_utils import update_dict
from extensions.libs.babylon.src.babylon import BabylonObject


class Quadrotor(BabylonObject):
    """Small X-quadrotor. Position = body center (z-up world), orientation quaternion [w, x, y, z]."""
    type = 'quadrotor'

    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, **kwargs)
        default_config = {
            'color': [0.9, 0.2, 0.2],
            'arm_length': 0.046,  # Crazyflie 2.x: 92 mm motor-to-motor diagonal
            'scale': 2.2,  # drawn enlarged so it stays visible in a 4 m testbed
        }
        self.config = update_dict(self.config, default_config, kwargs, allow_add=True)
        self._pos = [0.0, 0.0, 0.0]
        self._quat = [1.0, 0.0, 0.0, 0.0]
        self._armed = False

    def set_state(self, x: float, y: float, z: float, quat=None, armed: bool | None = None):
        self._pos = [float(x), float(y), float(z)]
        if quat is not None:
            self._quat = [float(q) for q in quat]
        if armed is not None:
            self._armed = bool(armed)
        self.update()

    def getConfig(self) -> dict:
        return {**self.config}

    def getData(self) -> dict:
        return {'position': {'x': self._pos[0], 'y': self._pos[1], 'z': self._pos[2]},
                'orientation': self._quat, 'armed': self._armed}


class RingGate(BabylonObject):
    """Round gate on a pole. Position = ring center; yaw = passing direction (arrow) about world z."""
    type = 'ring_gate'

    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, **kwargs)
        default_config = {
            'color': [1.0, 0.55, 0.0],
            'radius': 0.3,  # ring center line radius [m]
            'tube': 0.015,  # ring tube radius [m]
            'pole_radius': 0.02,
            'label': '1',
        }
        self.config = update_dict(self.config, default_config, kwargs, allow_add=True)
        self._pos = [0.0, 0.0, 1.0]
        self._yaw = 0.0

    def set_pose(self, x: float, y: float, z: float, yaw: float):
        self._pos = [float(x), float(y), float(z)]
        self._yaw = float(yaw)
        self.update()

    def getConfig(self) -> dict:
        return {**self.config}

    def getData(self) -> dict:
        h = 0.5 * self._yaw
        return {'position': {'x': self._pos[0], 'y': self._pos[1], 'z': self._pos[2]},
                'orientation': [math.cos(h), 0.0, 0.0, math.sin(h)]}


class Path3D(BabylonObject):
    """Polyline in 3D drawn as a thin glowing tube. Points [[x, y, z], ...] in world (z-up)."""
    type = 'path3d'

    def __init__(self, object_id: str, **kwargs):
        super().__init__(object_id, **kwargs)
        default_config = {'color': [1, 1, 1], 'radius': 0.006, 'alpha': 0.9}
        self.config = update_dict(self.config, default_config, kwargs, allow_add=True)
        self._points: list[list[float]] = []

    def set_points(self, points):
        pts = np.asarray(points, float).reshape(-1, 3) if len(points) else np.zeros((0, 3))
        self._points = np.round(pts, 4).tolist()
        self.update()

    def getConfig(self) -> dict:
        return {**self.config}

    def getData(self) -> dict:
        return {'points': self._points}
