from typing import Any, Callable

from core.utils.callbacks import callback_definition, CallbackContainer, Callback
from core.utils.dict_utils import update_dict
from core.utils.logging_utils import Logger
from extensions.gui.src.lib.objects.objects import Widget, Widget_Callbacks
import dataclasses
from extensions.gui.src.lib.objects.config import ConfigBase, WidgetConfig


# === BUTTON ===========================================================================================================
@callback_definition
class ButtonCallbacks(Widget_Callbacks):
    click: CallbackContainer
    doubleClick: CallbackContainer
    longClick: CallbackContainer
    rightClick: CallbackContainer


@dataclasses.dataclass
class ButtonConfig(WidgetConfig):
    text: str = ''
    color: Any = dataclasses.field(default_factory=lambda: [0.2, 0.2, 0.2])
    text_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.8])
    font_size: int | float = 10

    # Options declared only by the frontend (ButtonWidget in src/lib/objects/js/buttons.js). None: the frontend default applies.
    visible: Any = None
    text_position: Any = None
    icon: Any = None
    icon_size: Any = None
    top_icon: Any = None
    top_icon_alignment: Any = None
    top_icon_size: Any = None
    adjust_icon_size: Any = None
    image: Any = None
    image_width: Any = None
    image_height: Any = None
    image_opacity: Any = None

    _optional = WidgetConfig._optional + ('visible', 'text_position', 'icon', 'icon_size', 'top_icon', 'top_icon_alignment', 'top_icon_size', 'adjust_icon_size', 'image', 'image_width', 'image_height', 'image_opacity',)


class Button(Widget):
    type = 'button'
    Config = ButtonConfig  # subclasses with more options set their own config class here
    text: str
    config: ButtonConfig

    callbacks: ButtonCallbacks

    # === INIT =========================================================================================================
    def __init__(self, widget_id: str | None = None, text=None, callback: Callable | Callback | None = None, **kwargs):
        super().__init__(widget_id)

        self.text = text if text is not None else widget_id

        self.logger = Logger(f"Button {self.id}", 'DEBUG')
        self.callbacks = ButtonCallbacks()

        # self.config = {**default_config, **kwargs}
        self.config = self.Config.from_kwargs(kwargs, owner=self, base=self.config)

        if text is not None:
            self.config['text'] = text

        if callback is not None:
            self.callbacks.click.register(callback, discard_inputs=True)

    # === METHODS ======================================================================================================
    def getConfiguration(self) -> dict:
        config = {
            'type': self.type,
            'id': self.id,
            **self.config,
        }

        return config

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> Any:
        if message['event'] == 'click':
            self.logger.debug(f"Button {self.id} clicked")
            for callback in self.callbacks.click:
                callback(button=self, sender=sender)
        elif message['event'] == 'doubleClick':
            self.logger.debug(f"Button {self.id} double clicked")
            for callback in self.callbacks.doubleClick:
                callback(button=self, sender=sender)
        elif message['event'] == 'longClick':
            self.logger.debug(f"Button {self.id} long clicked")
            for callback in self.callbacks.longClick:
                callback(button=self, sender=sender)
        elif message['event'] == 'rightClick':
            self.logger.debug(f"Button {self.id} right clicked")
            for callback in self.callbacks.rightClick:
                callback(button=self, sender=sender)

    # ------------------------------------------------------------------------------------------------------------------
    def init(self, *args, **kwargs):
        pass


# === MULTI-STATE BUTTON ===============================================================================================
@callback_definition
class MultiStateButtonCallbacks(Widget_Callbacks):
    click: CallbackContainer
    doubleClick: CallbackContainer
    longClick: CallbackContainer
    rightClick: CallbackContainer
    indicatorClick: CallbackContainer
    state: CallbackContainer


@dataclasses.dataclass
class MultiStateButtonConfig(WidgetConfig):
    color: Any = dataclasses.field(default_factory=lambda: [0.2, 0.2, 0.2])

    # Options declared only by the frontend (MultiStateButtonWidget in src/lib/objects/js/buttons.js). None: the frontend default applies.
    visible: Any = None
    text_color: Any = None
    states: Any = None
    state_index: Any = None
    text: Any = None
    title: Any = None
    font_size: Any = None
    title_font_size: Any = None

    _optional = WidgetConfig._optional + ('visible', 'text_color', 'states', 'state_index', 'text', 'title', 'font_size', 'title_font_size',)
    _aliases = {'textColor': 'text_color', 'fontSize': 'font_size'}


class MultiStateButton(Widget):
    type: str = 'multi_state_button'

    callbacks: MultiStateButtonCallbacks

    config: MultiStateButtonConfig
    states: list[str]
    state: str

    _state_index: int

    # === INIT =========================================================================================================
    def __init__(self, id, states, current_state=None, config=None, **kwargs):
        super().__init__(id)

        self.config = MultiStateButtonConfig.from_kwargs(kwargs, owner=self)

        # self.config = {**default_config, **(config or {}), **kwargs}

        # Check the color array. It can be an array of arrays, but then it has to have the same length as the states
        if isinstance(self.config['color'], list) and all(isinstance(color, list) for color in self.config['color']):
            if not len([color for color in self.config['color']]) == len(states):
                raise ValueError("The color array has to have the same length as the states")

        self.logger = Logger(f"MultiStateButton {self.id}", 'DEBUG')
        self.callbacks = MultiStateButtonCallbacks()

        self.states = states

        # Check if all states are strings and different from each other
        if not all(isinstance(state, str) for state in states):
            raise ValueError("All states must be strings")
        if len(states) != len(set(states)):
            raise ValueError("All states must be unique")

        if isinstance(current_state, int):
            self._state_index = current_state
        elif isinstance(current_state, str):
            self._state_index = self.states.index(current_state)
        else:
            self._state_index = 0

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def state(self):
        return self.states[self._state_index]

    # ------------------------------------------------------------------------------------------------------------------
    @state.setter
    def state(self, value):
        if value not in self.states:
            raise ValueError(f"State '{value}' not found in states")

        if value == self.state:
            return

        self._state_index = self.states.index(value)
        self.logger.debug(f"Setting state to {value}")
        for callback in self.callbacks.state:
            callback(button=self, state=value, index=self.state_index)
        self.updateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def state_index(self):
        return self._state_index

    # ------------------------------------------------------------------------------------------------------------------
    @state_index.setter
    def state_index(self, value):
        value = value % len(self.states)

        if value == self.state_index:
            return

        self._state_index = value
        self.logger.debug(f"Setting state index to {value}")
        for callback in self.callbacks.state:
            callback(button=self, state=self.state, index=self.state_index)

        self.updateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    def getStateByIndex(self, index):

        # Normalize index
        index = index % len(self.states)
        return self.states[index]

    # ------------------------------------------------------------------------------------------------------------------
    def increaseIndex(self):
        self.state_index = self.state_index + 1

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        configuration = {
            'type': self.type,
            'id': self.id,
            'states': self.states,
            'state': self.state,
            'state_index': self.state_index,
            **self.config,
        }
        return configuration

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> Any:
        match message['event']:
            case 'click':
                # self.state_index = (self.state_index + 1) % len(self.states)
                for callback in self.callbacks.click:
                    callback(button=self, state=self.state, index=self.state_index)
            case 'rightClick':
                # self.state_index = (self.state_index - 1) % len(self.states)
                for callback in self.callbacks.rightClick:
                    callback(button=self, state=self.state, index=self.state_index)
            case 'doubleClick':
                for callback in self.callbacks.doubleClick:
                    callback(button=self, state=self.state, index=self.state_index)
            case 'longClick':
                for callback in self.callbacks.longClick:
                    callback(button=self, state=self.state, index=self.state_index)
            case 'indicatorClick':
                index = message['data']['index']
                # self.state_index = index % len(self.states)
                for callback in self.callbacks.indicatorClick:
                    callback(button=self, state=self.state, index=self.state_index)

    # ------------------------------------------------------------------------------------------------------------------
    def init(self, *args, **kwargs):
        pass


# === CONFIRM BUTTON ===================================================================================================
@dataclasses.dataclass
class ConfirmButtonConfig(ButtonConfig):
    confirm_text: str = 'Click again to confirm'  # shown while the button waits for the second click
    confirm_time: float = 3.0  # seconds the button waits before it falls back to its normal state


class ConfirmButton(Button):
    """
    A button for actions that should not happen by accident (calibrate, flash firmware, reset the estimator).
    The first click only arms it; the click callback fires on a second click within `confirm_time` seconds.
    Everything else works like a normal Button.
    """
    type = 'confirm_button'
    Config = ConfirmButtonConfig
