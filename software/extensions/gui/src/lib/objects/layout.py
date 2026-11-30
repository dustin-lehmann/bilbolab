"""
Layout nodes: one family of containers that can be nested in any combination.

    Grid         cells addressed by row/column, exactly like a page          grid.add(widget, row=1, column=1, width=4, height=2)
    Stack        children in a row or a column                               stack.add(widget, size=120)  /  stack.add(widget, grow=1)
    Tabs         one child visible at a time, with a tab bar                 tabs.add(widget, title='Control')
    Collapsible  a header that folds its single child away                   collapsible.add(widget)

Every node is a widget, so a node goes wherever a widget goes: on a page, in a grid cell, in a stack, in a tab,
inside a collapsible. A page itself behaves like a Grid.

    page.add(Stack('side', direction='vertical'), row=1, column=1, width=12, height=18)

The older classes (Widget_Group, GroupPageWidget, ContainerWrapper, GUI_Container, GUI_Container_Stack,
GUI_CollapsibleContainer) still work and can be mixed with these.
"""
from __future__ import annotations

import dataclasses
from typing import Any

from core.utils.callbacks import callback_definition, CallbackContainer
from core.utils.uuid_utils import generate_uuid
from extensions.gui.src.lib.messages import AddMessage, AddMessageData, RemoveMessage, RemoveMessageData
from extensions.gui.src.lib.objects.config import WidgetConfig
from extensions.gui.src.lib.objects.objects import Widget, Widget_Group, Widget_Callbacks, as_widget


# === NODE =============================================================================================================
@dataclasses.dataclass
class NodeConfig(WidgetConfig):
    background_color: Any = 'transparent'
    border_color: Any = None  # None: the theme decides


class Node(Widget):
    """
    A widget that holds other widgets. Subclasses decide how the children are laid out and which placement options
    `add()` takes.
    """
    type: str = 'node'
    Config = NodeConfig
    config: NodeConfig
    children: dict[str, Widget]

    # === INIT =========================================================================================================
    def __init__(self, node_id: str | None = None, **kwargs):
        if node_id is None:
            node_id = generate_uuid(prefix=f'{self.type}_')
        super().__init__(node_id)
        self.config = self.Config.from_kwargs(kwargs, owner=self)
        self.children = {}

    # === METHODS ======================================================================================================
    def add(self, child, **placement) -> Widget:
        """Add a child. The keyword arguments are the placement options of this kind of node."""
        child = as_widget(child)
        if child.id in self.children:
            raise ValueError(f"{type(self).__name__} '{self.id}' already has a child with the id '{child.id}'")

        child.parent_config = self._placement(child, **placement)
        child.parent = self
        self.children[child.id] = child

        if self.getGUI() is not None:
            self.sendObjectMessage(AddMessage(data=AddMessageData(
                type=child.type,
                parent=self.uid,
                id=child.uid,
                config=self._childPayload(child),
            )))
        return child

    # ------------------------------------------------------------------------------------------------------------------
    def remove(self, child: Widget | str):
        child_id = child if isinstance(child, str) else child.id
        if child_id not in self.children:
            raise ValueError(f"{type(self).__name__} '{self.id}' has no child with the id '{child_id}'")
        child = self.children[child_id]

        if self.getGUI() is not None:
            self.sendObjectMessage(RemoveMessage(data=RemoveMessageData(
                type='object',
                parent=self.uid,
                id=child.uid,
            )))
        child.onDelete()
        child.parent = None
        del self.children[child_id]

    # ------------------------------------------------------------------------------------------------------------------
    def clear(self):
        for child in list(self.children.values()):
            self.remove(child)

    # ------------------------------------------------------------------------------------------------------------------
    def getChildren(self) -> dict:
        return self.children

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        return {'id': self.uid, 'type': self.type, **self.config.to_dict()}

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        payload = super().getPayload()
        payload['children'] = [self._childPayload(child) for child in self.children.values()]
        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def updateConfig(self, **kwargs):
        for key, value in kwargs.items():
            self.config[key] = value
        self.sendConfigUpdate(self.getConfiguration())

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> None:
        pass

    # ------------------------------------------------------------------------------------------------------------------
    def onDelete(self):
        for child in self.children.values():
            child.onDelete()

    # === PRIVATE METHODS ==============================================================================================
    def _placement(self, child: Widget, **placement) -> dict:
        """Validate the placement options for a child and return them as a dict. Overridden by subclasses."""
        if placement:
            raise TypeError(f"{type(self).__name__}.add() got unexpected placement options: {', '.join(placement)}")
        return {}

    # ------------------------------------------------------------------------------------------------------------------
    def _childPayload(self, child: Widget) -> dict:
        return {**child.getPayload(), 'placement': dict(child.parent_config)}


# === GRID =============================================================================================================
class Grid(Widget_Group):
    """
    A grid of cells, placed like on a page: `grid.add(widget, row=, column=, width=, height=)`.
    Without row/column the first free spot is used.
    """

    def add(self, child, row: int | None = None, column: int | None = None, width: int = 1,
            height: int = 1) -> Widget:
        return self.addWidget(child, row=row, column=column, width=width, height=height)

    def remove(self, child: Widget | str):
        child_id = child if isinstance(child, str) else child.id
        if child_id not in self.objects:
            raise ValueError(f"Grid '{self.id}' has no child with the id '{child_id}'")
        child = self.objects[child_id]
        self.removeWidget(child)
        child.onDelete()

    def clear(self):
        for child in list(self.objects.values()):
            self.remove(child)


# === STACK ============================================================================================================
@dataclasses.dataclass
class StackConfig(NodeConfig):
    direction: str = 'vertical'  # 'vertical' | 'horizontal'
    gap: int = 4  # px between children
    padding: int = 0  # px around the children
    scroll: bool = False  # scroll along the stack direction instead of squeezing the children
    border: bool = False


class Stack(Node):
    """
    Children one after the other, in a column ('vertical') or a row ('horizontal').

        stack.add(widget, size=120)   # fixed: 120 px along the stack direction
        stack.add(widget, grow=2)     # flexible: takes two shares of the space that is left
        stack.add(widget)             # same as grow=1
    """
    type = 'stack'
    Config = StackConfig
    config: StackConfig

    def _placement(self, child, size: int | None = None, grow: float | None = None) -> dict:
        if size is not None and grow is not None:
            raise ValueError("Give either size or grow for a stack child, not both")
        if size is None and grow is None:
            grow = 1
        return {'size': size, 'grow': grow}


# === COLLAPSIBLE ======================================================================================================
@dataclasses.dataclass
class CollapsibleConfig(NodeConfig):
    title: str = ''
    collapsed: bool = False
    header_height: int = 28  # px


@callback_definition
class CollapsibleCallbacks(Widget_Callbacks):
    toggled: CallbackContainer  # toggled(collapsed: bool), when the user clicks the header


class Collapsible(Node):
    """
    A header bar that shows or hides its single child. Use a Stack or Grid as the child to hold more.

    In a Stack a collapsed node shrinks to its header. In a Grid the cell keeps its size (grid rows are fixed).

        collapsible.callbacks.toggled.register(lambda collapsed: ...)
    """
    type = 'collapsible'
    Config = CollapsibleConfig
    config: CollapsibleConfig
    callbacks: CollapsibleCallbacks

    def __init__(self, node_id: str | None = None, child=None, **kwargs):
        super().__init__(node_id, **kwargs)
        self.callbacks = CollapsibleCallbacks()
        if not self.config.title:
            self.config.title = self.id
        if child is not None:
            self.add(child)

    def add(self, child, **placement) -> Widget:
        if self.children:
            raise ValueError(f"Collapsible '{self.id}' already has a child. Put a Stack or Grid inside to hold more.")
        return super().add(child, **placement)

    def collapse(self, collapsed: bool = True):
        self.config.collapsed = collapsed
        self.function('setCollapsed', collapsed)

    def expand(self):
        self.collapse(False)

    def handleEvent(self, message, sender=None) -> None:
        if message.get('event') == 'toggle':
            collapsed = bool((message.get('data') or {}).get('collapsed', False))
            self.config.collapsed = collapsed
            self.callbacks.toggled.call(collapsed)


# === TABS =============================================================================================================
@dataclasses.dataclass
class TabsConfig(NodeConfig):
    bar_position: str = 'top'  # 'top' | 'bottom'
    bar_style: str = 'buttons'  # 'buttons' (titles) | 'icons'
    show_bar: bool = True
    active: str | None = None  # id of the child that is shown first; None: the first one


@callback_definition
class TabsCallbacks(Widget_Callbacks):
    changed: CallbackContainer  # changed(child: Widget, title: str), when the user selects another tab


class Tabs(Node):
    """
    One child visible at a time, chosen with a tab bar. A tab can hold any widget or node.

        tabs.add(grid, title='Control', icon='🎮')
        tabs.callbacks.changed.register(lambda child, title: ...)
    """
    type = 'tabs'
    Config = TabsConfig
    config: TabsConfig
    callbacks: TabsCallbacks

    def __init__(self, node_id: str | None = None, **kwargs):
        super().__init__(node_id, **kwargs)
        self.callbacks = TabsCallbacks()

    @property
    def active_child(self) -> Widget | None:
        """The child that is shown (the first one when none was selected yet)."""
        if self.config.active in self.children:
            return self.children[self.config.active]
        return next(iter(self.children.values()), None)

    def _placement(self, child, title: str | None = None, icon: str | None = None) -> dict:
        return {'title': title if title is not None else child.id, 'icon': icon}

    def select(self, child: Widget | str):
        child_id = child if isinstance(child, str) else child.id
        if child_id not in self.children:
            raise ValueError(f"Tabs '{self.id}' has no child with the id '{child_id}'")
        self.config.active = child_id
        self.function('showTab', child_id)

    def handleEvent(self, message, sender=None) -> None:
        if message.get('event') == 'tab_selected':
            child_id = (message.get('data') or {}).get('id')
            previous = self.active_child
            self.config.active = child_id
            child = self.children.get(child_id)
            if child is not None and child is not previous:
                self.callbacks.changed.call(child, child.parent_config.get('title', child.id))
