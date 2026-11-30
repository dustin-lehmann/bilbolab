from __future__ import annotations

import abc
import copy
import dataclasses
from typing import Any
import re

# === CUSTOM MODULES ===================================================================================================
from core.utils.callbacks import callback_definition, CallbackContainer
from core.utils.dict_utils import replaceField, update_dict, ObservableDict, replaceStringInDict
from core.utils.logging_utils import Logger
from core.utils.uuid_utils import generate_uuid
from extensions.gui.src.lib.messages import AddMessage, AddMessageData, RemoveMessage, RemoveMessageData
from extensions.gui.src.lib.utilities import check_for_spaces, split_path, check_id
from extensions.gui.src.lib.objects import grid
from extensions.gui.src.lib.objects.bindings import Binding
from extensions.gui.src.lib.objects.config import ConfigBase, WidgetConfig


def resolve_path(children: dict, path: str):
    """
    Look up "child/grandchild/..." below a set of children (keyed by their id).
    Every object that has children resolves paths through this one function.
    """
    first, remainder = split_path(path)
    if not first or first not in children:
        return None
    child = children[first]
    if not remainder:
        return child
    resolver = getattr(child, 'getObjectByPath', None)
    return resolver(remainder) if resolver is not None else None


def as_widget(obj):
    """
    Make any layout object placeable on a grid.

    Widgets and groups are returned unchanged. Containers and stacks are not widgets themselves; they are wrapped
    in a ContainerWrapper, so `page.addWidget(stack, ...)` works without building the wrapper by hand.
    """
    if isinstance(obj, GUI_Container_Stack):
        wrapper = ContainerWrapper(f"{obj.id}_wrapper", height_mode='auto')
        wrapper.container.addObject(obj)
        return wrapper
    if isinstance(obj, GUI_Container):
        wrapper = ContainerWrapper(f"{obj.id}_wrapper")
        wrapper.container.addObject(obj)
        return wrapper
    return obj


_logger = Logger('GUI objects', 'DEBUG')


@dataclasses.dataclass
class ObjectMessage:
    id: str
    data: dict  # Data to send to the widget
    type: str = 'object_message'  # Type of message


@dataclasses.dataclass
class UpdateMessage:
    id: str  # Object ID
    important: bool  # Whether this update is important and needs to be sent
    data: dict  # Data to update the object with
    type: str = 'update'  # Type of message


@dataclasses.dataclass
class UpdateConfigMessage:
    id: str  # Object ID
    config: dict  # Configuration to update the object with
    type: str = 'update_config'  # Type of message


@dataclasses.dataclass
class FunctionMessage:
    function_name: str  # Name of the function to call
    args: dict  # Arguments to pass to the function
    spread_args: bool = True  # Whether to spread the args or not
    type: str = 'function'  # Type of message


# ======================================================================================================================
class GUI_Object(abc.ABC):
    type: str
    id: str
    parent: GUI_Object | None | Any = None
    config: dict
    payload: dict
    parent_config: dict  # A place for the parent to store data in

    # ------------------------------------------------------------------------------------------------------------------
    def __init__(self, id, **kwargs):
        self.id = id

        self.parent_config = {}

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def uid(self):
        if self.parent:
            return f"{self.parent.uid}/{self.id}"
        else:
            return self.id

    # ------------------------------------------------------------------------------------------------------------------
    def getGUI(self):
        if self.parent:
            return self.parent.getGUI()
        else:
            return None

    # ------------------------------------------------------------------------------------------------------------------
    def getChildren(self) -> dict:
        """The direct children of this object, keyed by their id. Objects with children override this."""
        return {}

    # ------------------------------------------------------------------------------------------------------------------
    def getObjectByPath(self, path: str):
        """Look up a descendant by its path relative to this object, e.g. "group1/button1"."""
        return resolve_path(self.getChildren(), path)

    # ------------------------------------------------------------------------------------------------------------------
    def sendMessage(self, message, client=None):
        gui = self.getGUI()
        if gui is None:
            return
        gui.send(message, client=client)

    # ------------------------------------------------------------------------------------------------------------------
    def sendObjectMessage(self, message, client=None):
        message = ObjectMessage(
            id=self.uid,
            data=message,
        )
        self.sendMessage(message, client=client)

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self):
        config = {
            **self.config
        }
        return config

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self):
        payload = {
            'id': self.uid,
            'type': self.type,
            'config': self.getConfiguration(),
        }
        return payload


# # ======================================================================================================================
# class WidgetInstance(GUI_Object):
#     id: str
#     widget: Widget
#     parent: Any
#     override_configuration: dict
#
#     parent_config: dict
#
#     # === INIT =========================================================================================================
#     def __init__(self, id: str, widget: Widget, **kwargs):
#         super().__init__(id, **kwargs)
#         self.id = id
#         self.widget = widget
#         if kwargs is None:
#             kwargs = {}
#
#         self.override_configuration = kwargs
#         self.parent_config = {}
#
#     # ------------------------------------------------------------------------------------------------------------------
#     def getPayload(self) -> dict:
#         payload = self.widget.getPayload()
#         payload['config'].update(self.override_configuration or {})
#         # replaceField(payload, str, 'id', self.uid)
#         replaceStringInDict(data=payload,
#                             key='id',
#                             new_value=self.uid,
#                             regex=fr"^{re.escape(self.id)}$")
#         return payload
#

# ======================================================================================================================

def _is_option(config, key: str) -> bool:
    """True if key is an option of this config, also when it is declared but still unset (None)."""
    if key in config:
        return True
    return isinstance(config, ConfigBase) and type(config)._aliases.get(key, key) in type(config).field_names()

@callback_definition
class Widget_Callbacks:
    first_built: CallbackContainer


class Widget(GUI_Object):
    id: str
    type: str

    config: dict
    data: dict

    context_menu: WidgetContextMenu

    callbacks: Widget_Callbacks

    # ------------------------------------------------------------------------------------------------------------------
    def __init__(self, widget_id: str | None = None, **kwargs):

        if widget_id is None:
            widget_id = generate_uuid(prefix='widget_')

        check_id(widget_id)

        super().__init__(widget_id)
        default_config = {
            'padding_left': 0,
            'padding_right': 0,
            'padding_top': 0,
            'padding_bottom': 0,
            'tooltip': '',
            'border_width': 1,
            'border_style': 'solid',
            'border': True,
            'disabled': False,
            'dim': False
        }

        self.config = ObservableDict()

        self.config = update_dict(default_config, kwargs)

        self.id = widget_id
        self.logger = Logger(self.id, 'DEBUG')

        self.callbacks = Widget_Callbacks()

        if 'context_menu' in kwargs and isinstance(kwargs['context_menu'], dict):
            context_menu_data = kwargs['context_menu']
        else:
            context_menu_data = {}

        self.context_menu = WidgetContextMenu(id=f"{self.id}_context_menu", object=self, **context_menu_data)

    # ------------------------------------------------------------------------------------------------------------------
    def function(self, function_name, args, spread_args=True, client=None):

        message = FunctionMessage(
            function_name=function_name,
            args=args,
            spread_args=spread_args,
        )
        self.sendObjectMessage(message, client=client)

    # ------------------------------------------------------------------------------------------------------------------
    def sendConfigUpdate(self, config: dict):
        message = UpdateConfigMessage(
            id=self.uid,
            config=self.getConfiguration(),
        )
        self.sendObjectMessage(message)

    # ------------------------------------------------------------------------------------------------------------------
    def sendUpdate(self, data, important=False):
        gui = self.getGUI()
        if gui is None:
            return

        message = UpdateMessage(
            id=self.uid,
            important=important,  # Assuming updates are important by default
            data=data)

        try:
            gui.sendUpdate(self.uid, message)
        except Exception as e:
            self.logger.error(f"Error sending update: {e}")

    # ------------------------------------------------------------------------------------------------------------------
    @abc.abstractmethod
    def getConfiguration(self) -> dict:
        config = super().getConfiguration()
        config['context_menu'] = self.context_menu.getPayload()
        return config

    # ------------------------------------------------------------------------------------------------------------------
    def onEvent(self, message, sender=None):
        if 'event' not in message:
            self.logger.warning(f"Message {message} has no event type")
            return

        # Catch general messages
        match message.get('event'):
            case 'context_menu':
                self.context_menu.handleEvent(message, sender)
            case 'first_built':
                # the browser showed the widget for the first time
                first_built = getattr(self.callbacks, 'first_built', None)
                if first_built is not None:
                    first_built.call()
                self.onFirstBuilt()
                return

        self.handleEvent(message, sender)

    # ------------------------------------------------------------------------------------------------------------------
    @abc.abstractmethod
    def handleEvent(self, message, sender=None) -> None:
        pass

    # ------------------------------------------------------------------------------------------------------------------
    def updateConfig(self, **kwargs):
        # Go through all kwargs and update the config if the key is in the config
        for key, value in kwargs.items():
            if _is_option(self.config, key):
                self.config[key] = value
            elif hasattr(self, key):
                setattr(self, key, value)
            else:
                self.logger.warning(f"updateConfig: '{key}' is not an option of {type(self).__name__}; ignored")

        self.sendConfigUpdate(self.getConfiguration())

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self):
        payload = super().getPayload()
        payload['context_menu'] = self.context_menu.getPayload()
        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def accept(self, accept=True, client=None):
        self.function(
            function_name='accept',
            args=accept,
            client=client,
        )

    # ------------------------------------------------------------------------------------------------------------------
    def enable(self, enable=True, disable_opacity=None):
        self.function(
            function_name='enable',
            args={'enable': enable, 'disable_opacity': disable_opacity},
            spread_args=True
        )
        self.config['disabled'] = not enable

    # ------------------------------------------------------------------------------------------------------------------
    def disable(self):
        self.enable(False)

    # ------------------------------------------------------------------------------------------------------------------
    def dim(self, dim: bool = True):
        self.function(
            function_name='dim',
            args=dim,
            spread_args=True
        )

        self.config['dim'] = dim

    # ------------------------------------------------------------------------------------------------------------------
    def bind(self, target, name: str | None = None, *, direction: str = 'both', rate: float = 10,
             to_widget=None, to_target=None) -> Binding:
        """
        Keep this widget in sync with a value in your program (see bindings.py).

            slider.bind(robot.control, 'max_speed')                   # both ways
            number.bind(robot.state, 'pitch', direction='to_widget')  # show only
            number.bind(lambda: battery.voltage())                    # a function as a read-only source

        :param target: an object, a dict, or a function that returns the value
        :param name: attribute name or dict key (not used with a function)
        :param direction: 'both', 'to_widget' (show only) or 'to_target' (write only)
        :param rate: how often the target is checked for changes, in Hz
        :param to_widget: optional function that converts the target value for the widget
        :param to_target: optional function that converts the widget value for the target
        """
        return Binding(self, target, name, direction=direction, rate=rate, to_widget=to_widget,
                       to_target=to_target)

    # ------------------------------------------------------------------------------------------------------------------
    def onFirstBuilt(self):
        ...

    # ------------------------------------------------------------------------------------------------------------------
    def onDelete(self):
        ...
    # === PRIVATE METHODS ==============================================================================================


# ======================================================================================================================
@dataclasses.dataclass
class Widget_GroupConfig(WidgetConfig):
    rows: int | float = 10
    columns: int | float = 10
    fit: bool = True
    show_scrollbar: bool = False
    scrollbar_handle_color: Any = '#888'
    title: str = ''
    title_font_size: int | float = 10
    title_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.8])
    title_position: str = 'center'
    show_title: bool = False
    background_color: Any = 'transparent'
    border_color: Any = '#444'
    border_width: int | float = 1
    fill_empty: bool = True

    # Options declared only by the frontend (WidgetGroup in src/lib/objects/group.js). None: the frontend default applies.
    non_fit_aspect_ratio: Any = None
    title_on_hover: Any = None
    tabs: Any = None
    gap: Any = None
    title_bottom_border: Any = None

    _optional = WidgetConfig._optional + ('non_fit_aspect_ratio', 'title_on_hover', 'tabs', 'gap', 'title_bottom_border',)


class Widget_Group(Widget):
    Config = Widget_GroupConfig  # subclasses with more options set their own config class here
    type: str = 'group'
    parent: Any | Widget_Group = None  # Parent can be another GUI_Object_Group or None

    parent_config: dict

    def __init__(self, group_id: str | None = None, **kwargs):
        """
        :param group_id: unique ID of this group (no spaces, slashes or colons)
        :param config: any of the JS defaults for ObjectGroup
        """
        # --- base checks + setup ---

        if group_id is None:
            group_id = generate_uuid(prefix='group_')

        super().__init__(group_id)
        # merge in any overrides
        self.config = self.Config.from_kwargs(kwargs, owner=self)

        self.parent_config = {}

        self.objects: dict[str, Widget] = {}

        # logger
        self.logger = Logger(f"Group {self.id}", 'DEBUG')

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def widget(self):
        return self

    # ------------------------------------------------------------------------------------------------------------------
    def addWidget(
            self,
            widget: Widget,
            row: int | None = None,
            column: int | None = None,
            width: int = 1,
            height: int = 1,
            **kwargs
    ) -> Widget:
        """
        Place a child widget into this group at the given grid cell.
        If row or column is None, auto‐find the first spot that fits.
        Containers and stacks are wrapped automatically (see as_widget).
        """
        widget = as_widget(widget)
        # 2) find or check placement
        if row is None or column is None:
            row, column = self._placeObject(row, column, width, height)
        else:
            self._checkSpace(row, column, width, height)

        # 3) remember its layout
        self.objects[widget.id] = widget
        widget.parent_config['row'] = row
        widget.parent_config['column'] = column
        widget.parent_config['width'] = width
        widget.parent_config['height'] = height

        widget.parent = self

        # 4) send the AddMessage to front‐end
        payload = {
            'row': row,
            'column': column,
            'width': width,
            'height': height,
            **widget.getPayload()
        }
        message = AddMessage(
            data=AddMessageData(
                type=widget.type,
                id=widget.uid,
                config=payload,
                parent=self.uid,
            )
        )
        self.sendObjectMessage(message)
        return widget

    # ------------------------------------------------------------------------------------------------------------------
    def removeWidget(self, widget: Widget):
        if widget.id not in self.objects:
            raise ValueError(f"Object with id {widget.id} does not exist on page {self.id}")

        message = RemoveMessage(
            data=RemoveMessageData(
                type='object',
                parent=self.uid,
                id=widget.uid,
            )
        )

        self.sendObjectMessage(message)

        widget.parent = None
        del self.objects[widget.id]

    # ------------------------------------------------------------------------------------------------------------------
    def _checkSpace(self, row: int, column: int, width: int, height: int):
        """Raise if the specified rect is out of bounds or overlaps existing children."""
        grid.check_space(self.config['rows'], self.config['columns'],
                         [child.parent_config for child in self.objects.values()],
                         row, column, width, height, name='group')

    # ------------------------------------------------------------------------------------------------------------------
    def _placeObject(self, row: int | None, column: int | None, width: int, height: int) -> tuple[int, int]:
        """Find the first free position for an object of the given size (see grid.find_space)."""
        return grid.find_space(self.config['rows'], self.config['columns'],
                               [child.parent_config for child in self.objects.values()],
                               row, column, width, height)

    def _markSpace(self, row: int, column: int, width: int, height: int):
        """
        (Optionally) record occupancy. Since we rebuild occupancy
        on each placement from self.objects, this can be a no-op.
        """
        pass

    # -------------------------------------------------------------------------------------------------------------
    def getChildren(self) -> dict:
        return self.objects

    # -------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        config = {
            'id': self.uid,
            'type': self.type,
            **self.config
        }

        return config

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        """
        For a full‐front‐end refresh you might send the layout of every child:
        { uid: { row, column, width, height, id, type, config }, … }
        """

        objs = {}
        for uid, obj in self.objects.items():
            inst = obj
            object_payload = inst.getPayload()
            object_payload.update({
                'row': obj.parent_config['row'],
                'column': obj.parent_config['column'],
                'width': obj.parent_config['width'],
                'height': obj.parent_config['height'],
            })
            objs[inst.uid] = object_payload

        payload = {
            'id': self.uid,
            'type': self.type,
            'config': self.getConfiguration(),
            'objects': objs,
        }

        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def init(self, *args, **kwargs):
        """
        Called once, after this group is added to a page, to push
        its initial configuration and children to the front‐end.
        """
        # 1) send our own config
        self.sendConfigUpdate(self.getConfiguration())

        # 2) send all of our children in one shot
        #    so front‐end will re-populate its gridDiv
        self.sendUpdate(self.getPayload(), important=True)

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> Any:
        """
        Handle a message coming *from* the front‐end.
        If it names a sub-path, forward it there; otherwise log it.
        """
        # if it's a config‐update or function‐call, let the base handle it
        mtype = message.get('type')
        if mtype in ('update_config', 'function'):
            # e.g. update_config → calls our updateConfig
            #       function → calls GUI_Object.function()
            return super().handleEvent(message)

        # if it's a straight data‐update for us:
        if mtype == 'update':
            return super().handleEvent(message)

        # anything else we'll try to forward by path:
        target = message.get('id', '')
        rest = message.get('data', {})
        child = self.getObjectByPath(target)
        if child is not None:
            return child.handleEvent(rest)

        self.logger.warning(f"Group {self.id} got an unhandled message: {message}")
        return None

    # ------------------------------------------------------------------------------------------------------------------
    # Options that change the grid geometry. Only these rebuild the children in the browser; everything else
    # (gap, title, colors, border, ...) only restyles the group, so the children keep their frontend state.
    _relayout_options = ('rows', 'columns', 'fit', 'non_fit_aspect_ratio')

    def updateConfig(self, **kwargs):
        """
        Merge in new config‐values (e.g. columns=3, gap=4). The group is restyled in the browser; the children are
        only rebuilt when the grid geometry changed (see _relayout_options).
        """
        # 1) merge into our local dict
        relayout = False
        for k, v in kwargs.items():
            if _is_option(self.config, k):
                if k in self._relayout_options and self.config[k] != v:
                    relayout = True
                self.config[k] = v
            else:
                self.logger.warning(f"updateConfig: '{k}' is not an option of {type(self).__name__}; ignored")

        # 2) broadcast just our config change
        self.sendConfigUpdate(self.getConfiguration())

        # 3) the geometry changed: broadcast a full children‐layout update
        if relayout:
            self.sendUpdate(self.getPayload(), important=True)

    # ------------------------------------------------------------------------------------------------------------------
    def getGUI(self):
        if self.parent:
            return self.parent.getGUI()
        return None

    # ------------------------------------------------------------------------------------------------------------------
    def getData(self):
        payload = super().getPayload()
        payload['id'] = self.uid
        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def onDelete(self):
        for obj in self.objects.values():
            obj.onDelete()


# ----------------------------------------------------------------------------------------------------------------------
@dataclasses.dataclass
class PagedWidgetGroupConfig(Widget_GroupConfig):
    icon: Any = None  # shown in the tab bar when the bar style is 'icons'

    _optional = Widget_GroupConfig._optional + ('icon',)


class PagedWidgetGroup(Widget_Group):
    Config = PagedWidgetGroupConfig
    position = None
    hidden = False
    type: str = 'group'

    def __init__(self, group_id, hidden: bool = False, **kwargs):
        super().__init__(group_id, **kwargs)
        self.hidden = hidden

    def getConfiguration(self) -> dict:
        config = super().getConfiguration()
        config['hidden'] = self.hidden
        return config


# ----------------------------------------------------------------------------------------------------------------------
@dataclasses.dataclass
class GroupPageWidgetConfig(WidgetConfig):
    show_group_bar: bool = True
    group_bar_position: str = 'top'
    group_bar_style: str = 'buttons'  # Can be 'buttons', 'icons' or 'dots'
    background_color: Any = dataclasses.field(default_factory=lambda: [0, 0, 0, 0])
    border_color: Any = '#444'
    border_width: int | float = 1

    # Options declared only by the frontend (PagedGroupsWidget in src/lib/objects/group.js). None: the frontend default applies.
    button_style: Any = None

    _optional = WidgetConfig._optional + ('button_style',)


class GroupPageWidget(Widget):
    type: str = 'group_container'
    groups: dict[str, PagedWidgetGroup]
    parent: Widget_Group | Any = None
    start_group: PagedWidgetGroup | None = None

    # === INIT =========================================================================================================
    def __init__(self, group_id, **kwargs):
        super().__init__(group_id, **kwargs)

        self.config = GroupPageWidgetConfig.from_kwargs(kwargs, owner=self)

        self.groups = {}

    # === METHODS ======================================================================================================
    def getConfiguration(self) -> dict:
        config = {
            'id': self.uid,
            'type': self.type,
            **self.config,
        }
        return config

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        payload = {
            'id': self.uid,
            'type': self.type,
            'config': self.getConfiguration(),
            'groups': {k: v.getPayload() for k, v in self.groups.items()},
            'start_group': self.start_group.uid if self.start_group else None,
        }
        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def getGroup(self, group_id: str) -> PagedWidgetGroup | None:
        if group_id in self.groups:
            return self.groups[group_id]
        else:
            return None

    # ------------------------------------------------------------------------------------------------------------------
    def getGroupByPosition(self, position: int) -> PagedWidgetGroup | None:
        for page_id, page in self.groups.items():
            if page.position == position:
                return page

        return None

    # ------------------------------------------------------------------------------------------------------------------
    def addGroup(self, group: PagedWidgetGroup) -> PagedWidgetGroup:

        # 1. Check if the page with this ID already exists
        if group.id in self.groups:
            raise ValueError(f"Group with ID '{group.id}' already exists")

        # 2. Add the page to the pages dict
        self.groups[group.id] = group
        group.parent = self

        # 3. Set the page's position if the page is user-selectable
        if not group.hidden:
            group.position = self._getNextFreePosition()

        # If the page is user-selectable and we do not have a start page, set the first page as the start page
        if not group.hidden and self.start_group is None:
            self.start_group = group

        # 4. Send a message to the front-end to add the page
        message = AddMessage(
            data=AddMessageData(
                type='group_page',
                parent=self.uid,
                id=group.uid,
                config=group.getPayload()
            )
        )

        self.sendObjectMessage(message)
        return group

    # ------------------------------------------------------------------------------------------------------------------
    def removeGroup(self, group: str | PagedWidgetGroup):
        if isinstance(group, str):
            group = self.getGroup(group)

        if group is None or group.id not in self.groups:
            raise ValueError(f"Page with ID '{getattr(group, 'page_id', group)}' does not exist")

        # Notify front-end first (so it can animate/clean DOM)
        message = RemoveMessage(
            data=RemoveMessageData(
                type='group_page',
                parent=self.uid,
                id=group.uid
            )
        )
        self.sendObjectMessage(message)

        # Local removal
        del self.groups[group.id]
        group.onDelete()
        group.parent = None

        # Repack positions for visible pages to keep them dense and sorted (optional but nice)
        pos = 0
        for p in sorted([p for p in self.groups.values() if not p.hidden], key=lambda x: (x.position or 0)):
            p.position = pos
            pos += 1

        # Adjust start_page if needed
        if self.start_group == group:
            self.start_group = None
            # pick next visible page as start page (if any)
            for p in sorted([p for p in self.groups.values() if not p.hidden], key=lambda x: (x.position or 0)):
                self.start_group = p
                break

    # ------------------------------------------------------------------------------------------------------------------
    def setGroup(self, group: str | PagedWidgetGroup):

        if isinstance(group, str):
            group = self.getGroup(group)

        if group is None:
            raise ValueError(f"Page {group} does not exist")

        if group.id not in self.groups:
            raise ValueError(f"Page with ID '{group.id}' does not exist")

        self.start_group = group

        # Send a function message
        self.function(
            function_name='showGroup',
            args=group.uid,
        )

    # ------------------------------------------------------------------------------------------------------------------
    def showGroupBar(self, show=True):
        self.config['show_group_bar'] = show
        if show:
            self.function(
                function_name='showGroupBar',
                args=None,
            )
        else:
            self.function(
                function_name='hideGroupBar',
                args=None,
            )

    # ------------------------------------------------------------------------------------------------------------------
    def hideGroupBar(self):
        self.showGroupBar(False)

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> None:
        self.logger.important(f"Group {self.id} got an event: {message}")

    # ------------------------------------------------------------------------------------------------------------------
    def getChildren(self) -> dict:
        return self.groups

    # ------------------------------------------------------------------------------------------------------------------
    def getGUI(self):
        if self.parent:
            return self.parent.getGUI()
        return None

    # === PRIVATE METHODS ==============================================================================================
    def _getNextFreePosition(self):
        current_position = 0

        while True:
            page = self.getGroupByPosition(current_position)
            if page is None:
                return current_position
            else:
                current_position += 1


# === GUI CONTAINER ====================================================================================================
@dataclasses.dataclass
class GUI_ContainerConfig(ConfigBase):
    width_mode: str = "fill"  # 'fill' | 'fixed' | 'auto'
    width: int | float = 100
    height_mode: str = "fill"  # 'fill' | 'fixed' | 'auto'
    height: int | float = 100
    min_height: int | float = 0
    max_height: Any = None
    min_width: int | float = 0
    max_width: Any = None
    vertical_align: str = "top"  # 'top' | 'center' | 'bottom'
    horizontal_align: str = "center"  # 'left' | 'center' | 'right'
    overflow_y: str = "auto"
    overflow_x: str = "auto"
    padding: int | float = 4
    background_color: Any = dataclasses.field(default_factory=lambda: [0, 0, 0, 0])  # transparent by default
    border_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.12])
    border_width: int | float = 1
    border_style: str = "solid"
    border_radius: int | float = 6
    className: str = ""
    role: str = ""
    ariaLabel: str = ""


class GUI_Container(GUI_Object):
    Config = GUI_ContainerConfig  # subclasses with more options set their own config class here
    id: str
    parent: Any
    object: Widget | GUI_Container | None = None

    type = 'container'

    # === INIT =========================================================================================================
    def __init__(self, id, **kwargs):
        super().__init__(id, **kwargs)

        self.config = self.Config.from_kwargs(kwargs, owner=self)

    # === PROPERTIES ===================================================================================================
    @property
    def uid(self):
        if self.parent:
            return f"{self.parent.uid}/{self.id}"
        else:
            return self.id

    # === METHODS ======================================================================================================
    def addObject(self, obj: Widget | Widget_Group | GUI_Container | GUI_Container_Stack):
        if self.object is not None:
            raise ValueError(f"Container {self.id} already has an object")

        self.object = obj
        obj.parent = self

    # ------------------------------------------------------------------------------------------------------------------
    def getChildren(self) -> dict:
        return {self.object.id: self.object} if self.object is not None else {}

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        config = {
            'id': self.uid,
            'type': self.type,
            **self.config
        }
        return config

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        payload = {
            'id': self.uid,
            'type': self.type,
            'config': self.getConfiguration(),
            'object': self.object.getPayload() if self.object else None,
        }
        return payload
    # === PRIVATE METHODS ==============================================================================================


# === GUI COLLAPSIBLE CONTAINER ========================================================================================
@dataclasses.dataclass
class GUI_CollapsibleContainerConfig(GUI_ContainerConfig):
    title: Any = None  # None: the container id
    start_collapsed: bool = False
    headbar_height: int | float = 28
    headbar_background_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.1])
    headbar_border_width: int | float = 1
    headbar_border_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.12])
    headbar_radius: int | float = 6
    transition_ms: int | float = 160


class GUI_CollapsibleContainer(GUI_Container):
    Config = GUI_CollapsibleContainerConfig
    type = 'collapsible_container'

    def __init__(self, id, **kwargs):
        super().__init__(id, **kwargs)

        if self.config.title is None:
            self.config.title = self.id


# === GUI CONTAINER STACK ==============================================================================================
@dataclasses.dataclass
class GUI_Container_StackConfig(ConfigBase):
    pass

    # Options declared only by the frontend (GUI_Container_Stack in src/lib/objects/objects.js). None: the frontend default applies.
    direction: Any = None
    spacing: Any = None
    padding: Any = None
    background_color: Any = None
    border_color: Any = None
    border_radius: Any = None
    width_mode: Any = None
    height_mode: Any = None
    width: Any = None
    height: Any = None
    className: Any = None
    role: Any = None
    ariaLabel: Any = None

    _optional = ConfigBase._optional + ('direction', 'spacing', 'padding', 'background_color', 'border_color', 'border_radius', 'width_mode', 'height_mode', 'width', 'height', 'className', 'role', 'ariaLabel',)


class GUI_Container_Stack(GUI_Object):
    type = 'container_stack'
    id: str
    containers: dict[str, GUI_Container]

    # === INIT =========================================================================================================
    def __init__(self, id, **kwargs):
        super().__init__(id, **kwargs)
        self.id = id

        self.config = GUI_Container_StackConfig.from_kwargs(kwargs, owner=self)

        self.containers = {}

    # === METHODS ======================================================================================================
    def addContainer(self, container: GUI_Container):
        if container.id in self.containers:
            raise ValueError(f"Container with ID '{container.id}' already exists")
        self.containers[container.id] = container
        container.parent = self

        if self.getGUI() is not None:
            _logger.warning(f"Stack '{self.id}': container '{container.id}' was added while the GUI is running. "
                            f"The frontend does not add containers live yet; it appears after a page reload.")

    # ------------------------------------------------------------------------------------------------------------------
    def removeContainer(self, container: str | GUI_Container):
        if isinstance(container, str):
            container = self.containers.get(container)

        if container is None:
            raise ValueError(f"Container {container} does not exist")

        del self.containers[container.id]
        container.parent = None

        if self.getGUI() is not None:
            _logger.warning(f"Stack '{self.id}': container '{container.id}' was removed while the GUI is running. "
                            f"The frontend does not remove containers live yet; it disappears after a page reload.")

    # ------------------------------------------------------------------------------------------------------------------
    def getChildren(self) -> dict:
        return self.containers

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        config = {
            'id': self.uid,
            'type': 'container_stack',
            **self.config
        }
        return config

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        payload = {
            'id': self.uid,
            'type': 'container_stack',
            'config': self.getConfiguration(),
            'containers': {k: v.getPayload() for k, v in self.containers.items()},
        }
        return payload
    # === PRIVATE METHODS ==============================================================================================


# === CONTAINER WRAPPER ================================================================================================
class ContainerWrapper(Widget):
    type: str = 'ContainerWrapper'

    container: GUI_Container | None = None

    # === INIT =========================================================================================================
    def __init__(self, widget_id, **kwargs):
        super().__init__(widget_id, **kwargs)

        self.container = GUI_Container(f"{widget_id}_container", **kwargs)
        self.container.parent = self

    # === METHODS ======================================================================================================

    # === PRIVATE METHODS ==============================================================================================
    def getChildren(self) -> dict:
        return {self.container.id: self.container}

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        payload = super().getPayload()
        payload['container'] = self.container.getPayload()
        return payload

    def getConfiguration(self) -> dict:
        return self.config

    def handleEvent(self, message, sender=None) -> None:
        pass


# ======================================================================================================================
# Context Menu
# ======================================================================================================================
@callback_definition
class ContextMenuItem_Callbacks:
    click: CallbackContainer


@dataclasses.dataclass
class ContextMenuItemConfig(ConfigBase):
    name: str = ''
    text_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.8])
    background_color: Any = dataclasses.field(default_factory=lambda: [0, 0, 0, 0])
    font_weight: str = 'normal'
    border: bool = False
    border_color: Any = dataclasses.field(default_factory=lambda: [0.5, 0.5, 0.5])
    front_icon: str = ''
    back_icon: str = ''


class ContextMenuItem:
    id: str

    parent: ContextMenuGroup | WidgetContextMenu | None = None

    # === INIT =========================================================================================================
    def __init__(self, id: str, **kwargs):
        self.id = id

        self.config = ContextMenuItemConfig.from_kwargs(kwargs, owner=self)
        self.callbacks = ContextMenuItem_Callbacks()

        if self.config['name'] == '':
            self.config['name'] = self.id

        self.logger = Logger(f"ContextMenuItem {self.id}", 'DEBUG')

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def uid(self):
        if self.parent:
            uid = f"{self.parent.uid}/{self.id}"
        else:
            uid = self.id
        return uid

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def name(self):
        return self.config['name']

    @name.setter
    def name(self, value):
        self.config['name'] = value
        self.updateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    def getContextMenu(self) -> WidgetContextMenu | None:
        if self.parent:
            if isinstance(self.parent, WidgetContextMenu):
                return self.parent
            else:
                return self.parent.getContextMenu()
        return None

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        config = {
            'item_id': self.uid,
            'type': 'item',
            **self.config
        }
        return config

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        payload = {
            'item_id': self.uid,
            'type': 'item',
            'config': self.getConfiguration(),
        }
        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> None:

        if message['data']['event'] == 'click':
            self.callbacks.click.call()
        else:
            self.logger.warning(f"ContextMenuItem {self.id} got an unhandled message: {message}")

    # ------------------------------------------------------------------------------------------------------------------
    def updateConfig(self, **kwargs):
        self.config.update(kwargs)

        menu = self.getContextMenu()
        if menu:
            menu.update()


# === CONTEXT MENU GROUP ===============================================================================================
@dataclasses.dataclass
class ContextMenuGroupConfig(ConfigBase):
    background_color: Any = 'inherit'
    name: str = ''
    text_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.8])
    show_inline_title: bool = True


class ContextMenuGroup:
    id: str
    items: dict[str, ContextMenuItem | ContextMenuGroup]
    type: str  # Can be 'inline' or 'open'

    parent: WidgetContextMenu | ContextMenuGroup | None = None

    # === INIT =========================================================================================================
    def __init__(self, id: str, type: str = 'inline', **kwargs):
        self.id = id

        self.type = type
        self.config = ContextMenuGroupConfig.from_kwargs(kwargs, owner=self)

        if self.config['name'] == '':
            self.config['name'] = self.id

        self.items = {}

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def uid(self):
        if self.parent:
            uid = f"{self.parent.uid}/{self.id}"
        else:
            uid = self.id
        return uid

    # ------------------------------------------------------------------------------------------------------------------
    def getContextMenu(self) -> WidgetContextMenu | None:
        if self.parent:
            if isinstance(self.parent, WidgetContextMenu):
                return self.parent
            else:
                return self.parent.getContextMenu()

        return None

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        config = {
            'item_id': self.uid,
            'type': self.type,
            **self.config
        }
        return config

    # ------------------------------------------------------------------------------------------------------------------
    def addItem(self, item: ContextMenuItem | ContextMenuGroup):
        if item.uid in self.items:
            raise ValueError(f"Item with id {item.uid} already exists")
        self.items[item.uid] = item
        item.parent = self

        menu = self.getContextMenu()
        if menu:
            menu.update()

    # ------------------------------------------------------------------------------------------------------------------
    def removeItem(self, item: ContextMenuItem | ContextMenuGroup | str):
        if isinstance(item, str):
            item = self.items[item]

        if not (isinstance(item, ContextMenuItem) or isinstance(item, ContextMenuGroup)):
            raise ValueError(f"Item {item} is not a ContextMenuItem or ContextMenuGroup")

        if item.id in self.items:
            self.items.pop(item.id)

        menu = self.getContextMenu()
        if menu:
            menu.update()

    # ------------------------------------------------------------------------------------------------------------------
    def getItemByID(self, item_id: str) -> ContextMenuItem | ContextMenuGroup | None:

        item_id, remainder = split_path(item_id)

        if not item_id in self.items:
            return None

        if not remainder:
            return self.items[item_id]
        else:
            return self.items[item_id].getItemByID(remainder)

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        payload = {
            'item_id': self.uid,
            'type': 'group',
            'config': self.getConfiguration(),
            'items': {k: v.getPayload() for k, v in self.items.items()}
        }
        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def updateConfig(self, **kwargs):
        self.config.update(kwargs)
        menu = self.getContextMenu()
        if menu:
            menu.update()

    # ------------------------------------------------------------------------------------------------------------------

    # ------------------------------------------------------------------------------------------------------------------

    # ------------------------------------------------------------------------------------------------------------------


@callback_definition
class ContextMenuCallbacks:
    ...


@dataclasses.dataclass
class WidgetContextMenuConfig(ConfigBase):
    background_color: Any = dataclasses.field(default_factory=lambda: [0.1, 0.1, 0.1, 0.9])
    text_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.8])


class WidgetContextMenu:
    type: str = 'context_menu'
    id: str
    config: WidgetContextMenuConfig

    items: dict[str, ContextMenuItem | ContextMenuGroup]

    object: Widget

    # === INIT =========================================================================================================
    def __init__(self, id: str, object: Widget, **kwargs):
        self.id = id
        self.object = object

        self.config = WidgetContextMenuConfig.from_kwargs(kwargs, owner=self)
        self.logger = Logger(f"ContextMenu of {self.object.id}", 'DEBUG')

        self.items = {}

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def uid(self):
        return self.id

    # ------------------------------------------------------------------------------------------------------------------
    def addItem(self, item: ContextMenuItem | ContextMenuGroup):
        if item.id in self.items:
            raise ValueError(f"Item with id {item.id} already exists")
        item.parent = self
        self.items[item.id] = item

        self.update()

    # ------------------------------------------------------------------------------------------------------------------
    def removeItem(self, item: ContextMenuItem | ContextMenuGroup | str):

        # If item is a string, check if it is items
        if isinstance(item, str):
            print(self.items)
            if item in self.items:
                item = self.items[item]

        if not (isinstance(item, ContextMenuItem) or isinstance(item, ContextMenuGroup)):
            raise ValueError(f"Item {item} is not a ContextMenuItem or ContextMenuGroup")

        # Check if item is in this.items
        if item.id not in self.items:
            self.logger.error(f"Item {item.id} not found in this context menu")
            return

        # Remove item from this.items
        self.items.pop(item.id)

        self.update()

    # ------------------------------------------------------------------------------------------------------------------
    def update(self):
        if self.object:
            self.object.function(
                function_name='update_context_menu',
                args=self.getPayload()
            )

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        config = {
            'menu_id': self.uid,
            'type': 'context_menu',
            **self.config
        }
        return config

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        payload = {
            'menu_id': self.uid,
            'type': 'context_menu',
            'config': self.getConfiguration(),
            'items': {k: v.getPayload() for k, v in self.items.items()}
        }

        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def getItemByID(self, item_id: str) -> ContextMenuItem | ContextMenuGroup | None:

        menu_id, remainder = split_path(item_id)

        if menu_id != self.uid:
            self.logger.warning(f"Item {item_id} not found in this context menu")
            return None

        item_id, remainder = split_path(remainder)

        if not item_id in self.items:
            self.logger.warning(f"Item {item_id} not found in this context menu")
            return None

        if not remainder:
            return self.items[item_id]
        else:
            return self.items[item_id].getItemByID(remainder)

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> None:
        item_id = message['data']['item_id']

        item = self.getItemByID(item_id)
        if item:
            item.handleEvent(message)
        else:
            self.logger.warning(f"Item {item_id} not found in this context menu")
