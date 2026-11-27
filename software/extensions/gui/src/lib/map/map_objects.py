from __future__ import annotations

import abc
import math
from typing import Any

from core.utils.dict_utils import update_dict
from core.utils.logging_utils import Logger
from extensions.gui.src.lib.utilities import split_path
import dataclasses
from extensions.gui.src.lib.objects.config import ConfigBase, WidgetConfig


# === MAP OBJECT =======================================================================================================
@dataclasses.dataclass
class MapObjectConfig(ConfigBase):
    """Options every map object has."""
    name: Any = None  # None: the object id
    highlight: bool = False
    visible: bool = True
    dim: bool = False
    show_trail: bool = False
    show_name: bool = True
    show_coordinates: bool = False
    tooltip: Any = None


class MapObject(abc.ABC):
    Config = MapObjectConfig  # subclasses set their own config class here
    data_keys: tuple = ()  # keyword arguments that are data (position etc.), not options
    config: dict
    data: dict
    id: str

    type: str
    parent: Any | None = None

    # === INIT =========================================================================================================
    def __init__(self, id, **kwargs):

        self.id = id
        # kwargs hold options and data (position etc.) side by side; the data keys are not options
        options = {key: value for key, value in kwargs.items() if key not in self.data_keys}
        self.config = self.Config.from_kwargs(options, owner=self)
        if self.config.name is None:
            self.config.name = id
        self.data = {}
        self.logger = Logger(f"Map Object {id}", 'DEBUG')

    # === PROPERTIES ===================================================================================================
    @property
    def uid(self):
        if self.parent:
            return f"{self.parent.uid}/{self.id}"
        else:
            return self.id

    # === METHODS ======================================================================================================
    def update(self, data=None, **kwargs):
        if data is None:
            data = {}

        self.data = update_dict(self.data, data, kwargs)
        self._sendUpdate()

    # ------------------------------------------------------------------------------------------------------------------
    def updateConfig(self, **kwargs):
        self.config = update_dict(self.config, kwargs)
        self._sendUpdateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    def getMap(self):
        if self.parent:
            return self.parent.getMap()
        else:
            return None

    # ------------------------------------------------------------------------------------------------------------------
    def getConfig(self):
        return self.config.to_dict()

    # ------------------------------------------------------------------------------------------------------------------
    def getData(self):
        return self.data

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self):
        payload = {
            'id': self.uid,
            'type': self.type,
            'data': self.data,
            'config': self.config.to_dict(),
        }
        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def highlight(self, highlight: bool):
        self.config['highlight'] = highlight
        self.updateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    def dim(self, dim: bool):
        self.config['dim'] = dim
        self.updateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    def visible(self, visible: bool):
        self.config['visible'] = visible
        self.updateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    def clearHistory(self):
        ...

    # === PRIVATE METHODS ==============================================================================================
    def _sendMessage(self):
        ...

    # ------------------------------------------------------------------------------------------------------------------
    def _sendUpdateConfig(self):
        map = self.getMap()
        if map is not None:
            map.updateConfig(self)

    # ------------------------------------------------------------------------------------------------------------------
    def _sendUpdate(self):
        map = self.getMap()
        if map is not None:
            map.update(self)


# === MAP OBJECT GROUP =================================================================================================
@dataclasses.dataclass
class MapObjectGroupConfig(ConfigBase):
    name: Any = None  # None: the group id
    visible: bool = True
    dim: bool = False


class MapObjectGroup:
    id: str

    objects: dict[str, MapObject]
    groups: dict[str, MapObjectGroup]
    parent: Any | None = None

    config: dict

    # === INIT =========================================================================================================
    def __init__(self, id, **kwargs):

        self.id = id
        self.logger = Logger(f"Group {id}", 'DEBUG')

        self.config = MapObjectGroupConfig.from_kwargs(kwargs, owner=self)
        if self.config.name is None:
            self.config.name = id

        self.objects = {}
        self.groups = {}

    # === PROPERTIES ===================================================================================================
    @property
    def uid(self):
        if self.parent:
            return f"{self.parent.uid}/{self.id}"
        else:
            return self.id

    # === METHODS ======================================================================================================
    def addObject(self, obj: MapObject) -> MapObject | None:

        if obj.id in self.objects:
            self.logger.error(f"Object with id {obj.id} already exists in group {self.id}")
            return None

        obj.parent = self
        self.objects[obj.id] = obj

        message = {
            'type': 'add',
            'parent': self.uid,
            'payload': obj.getPayload()
        }

        self._sendMessage(message)

        return obj

    # ------------------------------------------------------------------------------------------------------------------
    def removeObject(self, obj: MapObject):

        if obj.parent is not self:
            self.logger.error(
                f"Object with id '{obj.id}' does not belong to group '{self.id}'. Cannot remove.")
            return

        del self.objects[obj.id]
        message = {
            'type': 'remove',
            'parent': self.uid,
            'id': obj.uid
        }
        self._sendMessage(message)

    # ------------------------------------------------------------------------------------------------------------------
    def addGroup(self, group: MapObjectGroup) -> MapObjectGroup | None:
        if group.id in self.groups:
            self.logger.error(f"Group with id '{group.id}' already exists in group '{self.id}'.")
            return None

        group.parent = self
        self.groups[group.id] = group
        message = {
            'type': 'add',
            'parent': self.uid,
            'payload': group.getPayload()
        }
        self._sendMessage(message)
        return group

    # ------------------------------------------------------------------------------------------------------------------
    def removeGroup(self, group: MapObjectGroup):
        if group.parent is not self:
            self.logger.error(
                f"Group with id '{group.id}' does not belong to group '{self.id}'. Cannot remove.")
            return

        del self.groups[group.id]
        message = {
            'type': 'remove',
            'parent': self.uid,
            'id': group.uid
        }
        self._sendMessage(message)

    # ------------------------------------------------------------------------------------------------------------------
    def getObjectByPath(self, path) -> MapObject | MapObjectGroup | None:

        key, remainder = split_path(path)

        if key in self.groups:
            if not remainder:
                return self.groups[key]
            else:
                return self.groups[key].getObjectByPath(remainder)

        if key in self.objects:
            return self.objects[key]

        return None

    # ------------------------------------------------------------------------------------------------------------------
    def getMap(self):
        if self.parent:
            return self.parent.getMap()
        else:
            return None

    # ------------------------------------------------------------------------------------------------------------------
    def getConfig(self):
        return self.config.to_dict()

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self):
        payload = {
            'id': self.uid,
            'type': 'group',
            'config': self.config.to_dict(),
            'objects': {k: v.getPayload() for k, v in self.objects.items()},
            'groups': {k: v.getPayload() for k, v in self.groups.items()}
        }
        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def visible(self, visible: bool):
        self.config['visible'] = visible
        self.updateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    def highlight(self, highlight: bool):
        self.config['highlight'] = highlight
        self.updateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    def dim(self, dim: bool):
        self.config['dim'] = dim
        self.updateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    def updateConfig(self, **kwargs):
        self.config = update_dict(self.config, kwargs)
        self._sendUpdateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    def objectInGroup(self, element_id: str) -> bool:
        if element_id in self.objects:
            return True
        elif element_id in self.groups:
            return True
        else:
            return False

    # === PRIVATE METHODS ==============================================================================================
    def _sendMessage(self, message):
        map = self.getMap()
        if map is not None:
            map.sendMessage(message)

    # ------------------------------------------------------------------------------------------------------------------
    def _sendUpdateConfig(self):
        map = self.getMap()
        if map is not None:
            map.updateConfig(self)
    # ------------------------------------------------------------------------------------------------------------------


# === POINT ============================================================================================================
@dataclasses.dataclass
class PointConfig(MapObjectConfig):
    size: float = 0.05  # radius; units depend on size_mode
    size_mode: str = "meter"  # 'pixel' | 'meter'
    color: Any = dataclasses.field(default_factory=lambda: [255 / 255, 134 / 255, 125 / 255, 1])  # RGBA 0..1
    border_width: int | float = 1  # in px
    border_color: Any = dataclasses.field(default_factory=lambda: [0, 0, 0, 1])  # RGBA 0..1
    shape: str = "circle"  # 'circle' | 'square' | 'triangle' | 'diamond'

    # Options declared only by the frontend (Point in src/lib/map/map_objects.js). None: the frontend default applies.
    highlight_margin_px: Any = None
    label_px: Any = None
    layer: Any = None

    _optional = MapObjectConfig._optional + ('highlight_margin_px', 'label_px', 'layer',)


class Point(MapObject):
    Config = PointConfig
    data_keys = ('x', 'y',)
    type = 'point'

    # === INIT =========================================================================================================
    def __init__(self, id, **kwargs):
        super().__init__(id, **kwargs)

        default_data = {
            'x': 0,
            'y': 0,
        }

        self.data = update_dict(default_data, kwargs, allow_add=False)

    # === METHODS ======================================================================================================


# === LINE =============================================================================================================
@dataclasses.dataclass
class LineConfig(MapObjectConfig):
    visible: bool = True
    color: Any = dataclasses.field(default_factory=lambda: [0.9, 0.9, 0.9, 0.6])  # RGBA 0..1
    width: int | float = 2  # px
    style: str = 'dashed'  # 'solid' | 'dashed' | 'dotted'
    dash_px: Any = dataclasses.field(default_factory=lambda: [6, 4])  # used when style='dashed'
    dot_px: Any = dataclasses.field(default_factory=lambda: [2, 3])  # used when style='dotted' (dot, gap)
    show_name: bool = True
    label_px: int | float = 12
    label_offset_px: int | float = 8  # px offset along normal
    layer: int | float = 2  # default below points


class Line(MapObject):
    Config = LineConfig
    data_keys = ('start', 'end',)
    type = 'line'

    def __init__(self, id, start, end, **kwargs):
        super().__init__(id, **kwargs)

        if isinstance(start, MapObject):
            if start.parent is None:
                self.logger.warning(f"Object with id '{start.id}' has no parent. This will not work")

            start = start.uid

        if isinstance(end, MapObject):
            if end.parent is None:
                self.logger.warning(f"Object with id '{end.id}' has no parent. This will not work")

            end = end.uid

        default_data = {
            'start': start,
            'end': end,
        }

        self.data = update_dict(default_data, kwargs, allow_add=False)


# === CIRCLE ===========================================================================================================
@dataclasses.dataclass
class CircleConfig(MapObjectConfig):
    color: Any = dataclasses.field(default_factory=lambda: [1, 0, 0, 1])  # fill RGBA
    border_color: Any = dataclasses.field(default_factory=lambda: [0, 0, 0, 1])  # stroke RGBA
    border_width: int | float = 1  # px
    show_name: bool = False
    label_px: int | float = 12
    layer: int | float = 1
    opacity: int | float = 1


class Circle(MapObject):
    Config = CircleConfig
    data_keys = ('x', 'y', 'radius',)
    type = 'circle'

    def __init__(self, id, **kwargs):
        super().__init__(id, **kwargs)

        default_data = {
            'x': 0,
            'y': 0,
            'radius': 1,  # meters (world units)
        }

        self.data = update_dict(default_data, kwargs, allow_add=False)


# === ELLIPSE ==========================================================================================================
@dataclasses.dataclass
class EllipseConfig(MapObjectConfig):
    color: Any = dataclasses.field(default_factory=lambda: [1, 0, 0, 0.35])  # fill RGBA
    border_color: Any = dataclasses.field(default_factory=lambda: [0, 0, 0, 1])  # stroke RGBA
    border_width: int | float = 1  # px
    show_name: bool = False
    label_px: int | float = 12
    layer: int | float = 1
    opacity: int | float = 1


class Ellipse(MapObject):
    Config = EllipseConfig
    data_keys = ('x', 'y', 'rx', 'ry', 'psi',)
    type = 'ellipse'

    def __init__(self, id, **kwargs):
        super().__init__(id, **kwargs)

        # Visual config mirrors JS: fill/border RGBA, px-accurate border, label opts, layer, opacity
        # Geometry in meters (world units), with rotation in radians (CCW from +x)
        default_data = {
            'x': 0.0,
            'y': 0.0,
            'rx': 1.0,  # x-radius (semi-major/minor; no ordering enforced)
            'ry': 0.5,  # y-radius
            'psi': 0.0,  # rotation [rad], CCW from +x
        }

        self.data = update_dict(default_data, kwargs, allow_add=False)


# === RECTANGLE ========================================================================================================
@dataclasses.dataclass
class RectangleConfig(MapObjectConfig):
    color: Any = dataclasses.field(default_factory=lambda: [1, 0, 0, 0.35])  # fill RGBA
    border_color: Any = dataclasses.field(default_factory=lambda: [0, 0, 0, 1])  # stroke RGBA
    border_width: int | float = 1  # px
    show_name: bool = False
    label_px: int | float = 12
    layer: int | float = 1


class Rectangle(MapObject):
    Config = RectangleConfig
    data_keys = ('x', 'y', 'width', 'height', 'psi',)
    type = 'rectangle'

    def __init__(self, id, **kwargs):
        super().__init__(id, **kwargs)

        default_data = {
            'x': 0,
            'y': 0,
            'width': 1,
            'height': 1,  # meters (world units)
            'psi': 0,  # rotation angle in radians (counter-clockwise)
        }

        self.data = update_dict(default_data, kwargs, allow_add=False)


# === AGENT ============================================================================================================
@dataclasses.dataclass
class AgentConfig(MapObjectConfig):
    size: float = 0.05
    size_mode: str = 'meter'  # 'meter' | 'pixel'
    color: Any = dataclasses.field(default_factory=lambda: [0, 0.7, 0.7, 1])
    border_color: Any = dataclasses.field(default_factory=lambda: [0, 0, 0, 1])
    border_width: int | float = 1  # px
    arrow_length: float = 0.2
    arrow_length_mode: str = 'meter'
    arrow_width: float = 0.02
    arrow_width_mode: str = 'meter'
    arrow_color: Any = 'inherit'  # 'inherit' | RGBA array
    highlight: bool = False
    highlight_margin_px: int | float = 4
    label_px: int | float = 12
    layer: int | float = 4


class Agent(MapObject):
    Config = AgentConfig
    data_keys = ('x', 'y', 'psi',)
    type = 'agent'

    def __init__(self, id, **kwargs):
        super().__init__(id, **kwargs)

        default_data = {
            'x': 0,
            'y': 0,
            'psi': 0,  # radians (CCW from +x)
        }

        self.data = update_dict(default_data, kwargs, allow_add=False)


# === VISION AGENT =====================================================================================================
@dataclasses.dataclass
class VisionAgentConfig(AgentConfig):
    arrow_length: int | float = 0.25
    arrow_width: int | float = 0.03
    fov: float = math.pi / 2  # radians
    vision_radius: int | float = 0.5  # world units
    vision_opacity: int | float = 0.3  # 0..1


class VisionAgent(Agent):
    type = 'vision_agent'
    Config = VisionAgentConfig


# === COORDINATE SYSTEM ================================================================================================
@dataclasses.dataclass
class CoordinateSystemConfig(MapObjectConfig):
    x_color: Any = dataclasses.field(default_factory=lambda: [1, 0, 0, 1])
    y_color: Any = dataclasses.field(default_factory=lambda: [0, 1, 0, 1])
    origin_color: Any = dataclasses.field(default_factory=lambda: [0.8, 0.8, 1, 1])
    length: float = 0.25  # meters
    width: float = 0.02  # meters (shaft width)
    opacity: int | float = 1
    show_name: bool = False
    show_coordinates: bool = False
    label_color: Any = dataclasses.field(default_factory=lambda: [0.9, 0.9, 0.9, 1])
    label_px: int | float = 12
    layer: int | float = 2


class CoordinateSystem(MapObject):
    Config = CoordinateSystemConfig
    data_keys = ('x', 'y', 'psi',)
    type = 'coordinate_system'

    def __init__(self, id, **kwargs):
        super().__init__(id, **kwargs)

        default_data = {
            'x': 0,
            'y': 0,
            'psi': 0,  # radians
        }

        self.data = update_dict(default_data, kwargs, allow_add=False)
