from typing import Any, Optional

from core.utils.callbacks import callback_definition, CallbackContainer
from extensions.gui.src.lib.objects.objects import Widget
import dataclasses
from extensions.gui.src.lib.objects.config import ConfigBase, WidgetConfig


# ======================================================================================================================
@callback_definition
class SliderWidgetCallbacks:
    value_changed: CallbackContainer
    click: CallbackContainer


@dataclasses.dataclass
class SliderWidgetConfig(WidgetConfig):
    title: Any = None
    color: Any = dataclasses.field(default_factory=lambda: [0.7, 0.7, 0.7])
    text_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1])
    fontSize: int | float = 12
    direction: str = 'horizontal'
    continuousUpdates: bool = False
    ticks: Any = None
    snapToTicks: bool = False

    # Options declared only by the frontend (SliderWidget in src/lib/objects/js/sliders.js). None: the frontend default applies.
    visible: Any = None
    min_value: Any = None
    max_value: Any = None
    value: Any = None
    increment: Any = None
    maxContinuousUpdatesPerSecond: Any = None
    automaticReset: Any = None

    _optional = WidgetConfig._optional + ('visible', 'min_value', 'max_value', 'value', 'increment', 'maxContinuousUpdatesPerSecond', 'automaticReset',)
    _aliases = {'automaticResetValue': 'automaticReset'}


class SliderWidget(Widget):
    type = 'slider'
    callbacks: SliderWidgetCallbacks

    def __init__(self, widget_id, min_value=0, max_value=10, increment=1, value=0, config=None, **kwargs):
        super().__init__(widget_id)

        if config is None:
            config = {}

        self.config = SliderWidgetConfig.from_kwargs({**config, **kwargs}, owner=self)

        self.callbacks = SliderWidgetCallbacks()

        if self.config['title'] is None:
            self.config['title'] = self.id

        self.increment = increment
        self.min_value = self._parseValue(min_value, increment=self.increment)
        self.max_value = self._parseValue(max_value, increment=self.increment)
        self.value = value
        if self.config['ticks'] is not None:
            if not isinstance(self.config['ticks'], list):
                raise ValueError('ticks must be a list')

            for i, tick in enumerate(self.config['ticks']):
                self.config['ticks'][i] = self._parseValue(tick, increment=self.increment)

    # ==================================================================================================================
    def getConfiguration(self) -> dict:
        config = {
            'value': self.value,
            'min_value': self.min_value,
            'max_value': self.max_value,
            'increment': self.increment,
            **self.config
        }
        return config

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, value):
        self._value = self._parseValue(value, self.min_value, self.max_value, self.increment)
        self._sendValueToFrontend(self.value)
        self.callbacks.value_changed.call(self.value)

    # ------------------------------------------------------------------------------------------------------------------
    def _sendValueToFrontend(self, value):
        self.sendUpdate(value)

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> Any:
        if 'event' not in message:
            self.logger.warning(f"Got unknown message: {message}")

        match message['event']:
            case 'slider_change':
                try:
                    self.value = float(message['data']['value'])
                except TypeError:
                    self.logger.warning(f"Got invalid value: {message['data']['value']}")
            case 'slider_click':
                self.callbacks.click.call(self.value)
            case _:
                self.logger.warning(f"Got unknown message: {message}")

    # ------------------------------------------------------------------------------------------------------------------
    def init(self, *args, **kwargs):
        pass

    # ------------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _parseValue(value, min_value=None, max_value=None, increment=1):
        if increment <= 0:
            raise ValueError("Increment must be greater than 0")

        # Round to the nearest increment
        rounded = round(value / increment) * increment

        # Clamp to min and max if they are not None
        if min_value is not None:
            rounded = max(rounded, min_value)
        if max_value is not None:
            rounded = min(rounded, max_value)
        return rounded


# ======================================================================================================================
@callback_definition
class ClassicSliderWidgetCallbacks:
    value_changed: CallbackContainer
    click: CallbackContainer


@dataclasses.dataclass
class ClassicSliderWidgetConfig(WidgetConfig):
    title: Any = None
    title_position: str = 'top'  # 'top' | 'bottom' | 'left' | 'right'
    valuePosition: str = 'center'  # 'top' | 'bottom' | 'left' | 'right' | 'center'
    visible: bool = True
    backgroundColor: Any = '#444'
    stemColor: Any = '#888'
    handleColor: Any = '#ccc'
    text_color: Any = '#fff'
    direction: str = 'horizontal'  # 'horizontal' | 'vertical'
    continuousUpdates: bool = False
    snapToTicks: bool = False
    ticks: Any = dataclasses.field(default_factory=lambda: [])  # List[float]

    # Options declared only by the frontend (ClassicSliderWidget in src/lib/objects/js/sliders.js). None: the frontend default applies.
    valueFontSize: Any = None
    titleFontSize: Any = None
    min_value: Any = None
    max_value: Any = None
    value: Any = None
    increment: Any = None
    maxContinuousUpdatesPerSecond: Any = None
    automaticReset: Any = None

    _optional = WidgetConfig._optional + ('valueFontSize', 'titleFontSize', 'min_value', 'max_value', 'value', 'increment', 'maxContinuousUpdatesPerSecond', 'automaticReset',)
    _aliases = {'titlePosition': 'title_position', 'automaticResetValue': 'automaticReset'}


class ClassicSliderWidget(Widget):
    """
    A “classic” slider widget with configurable title, colors, tick marks, snapping, and automatic reset.
    """

    type = 'classic_slider'

    callbacks: ClassicSliderWidgetCallbacks

    # === INIT =========================================================================================================
    def __init__(
            self,
            widget_id: str,
            min_value: float = 0,
            max_value: float = 100,
            increment: float = 1,
            value: float = 0,
            config: Optional[dict] = None,
            **kwargs
    ):
        super().__init__(widget_id)

        if config is None:
            config = {}

        # Default configuration parameters
        # Merge defaults, config dict, and any extra kwargs
        self.config = ClassicSliderWidgetConfig.from_kwargs({**(config or {}), **kwargs}, owner=self)

        self.callbacks = ClassicSliderWidgetCallbacks()

        # If title was not provided, default to the widget ID
        if self.config.get('title') is None:
            self.config['title'] = self.id

        # Store numeric slider metadata
        self.increment = increment
        self.min_value = self._parseValue(min_value, increment=self.increment)
        self.max_value = self._parseValue(max_value, increment=self.increment)

        # Initialize current value (will be clamped and rounded by setter)
        self._value = 0.0
        self.value = value  # invokes the setter

        # Validate and normalize tick marks, if any
        if self.config.get('ticks') is not None:
            if not isinstance(self.config['ticks'], list):
                raise ValueError('`ticks` must be a list of numbers.')
            normalized_ticks: list[float] = []
            for tick in self.config['ticks']:
                # Round each tick to the nearest increment and clamp
                normalized_ticks.append(self._parseValue(tick, self.min_value, self.max_value, self.increment))
            self.config['ticks'] = normalized_ticks

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def value(self) -> float:
        return self._value

    @value.setter
    def value(self, new_value: float):
        """
        Parse, round, and clamp the new_value to [min_value, max_value] in steps of increment.
        """
        self._value = self._parseValue(
            new_value,
            self.min_value,
            self.max_value,
            self.increment
        )

        self._sendValueToFrontend(self.value)
        self.callbacks.value_changed.call(self.value)

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        """
        Return a dictionary of all parameters that the front-end needs to render/update this classic slider.
        """
        return {
            'min_value': self.min_value,
            'max_value': self.max_value,
            'value': self.value,
            'increment': self.increment,
            **self.config,
        }

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> Any:
        if 'event' not in message:
            self.logger.warning(f"Got unknown message: {message}")

        match message['event']:
            case 'slider_change':
                self.value = float(message['data']['value'])
            case 'slider_click':
                self.callbacks.click.call(self.value)

    # ------------------------------------------------------------------------------------------------------------------
    def init(self, *args, **kwargs):
        """
        Called once when the GUI is first being constructed. You could push the initial configuration
        to the front-end here if that’s how your framework works.
        """
        pass

    # ------------------------------------------------------------------------------------------------------------------
    @staticmethod
    def _parseValue(
            value: float,
            min_value: Optional[float] = None,
            max_value: Optional[float] = None,
            increment: float = 1
    ) -> float:
        """
        Round `value` to the nearest multiple of `increment`, then clamp it into [min_value, max_value].
        """
        if increment <= 0:
            raise ValueError("Increment must be greater than 0.")

        # Round to the nearest increment
        rounded = round(value / increment) * increment

        # Clamp to [min_value, max_value] if provided
        if min_value is not None:
            rounded = max(rounded, min_value)
        if max_value is not None:
            rounded = min(rounded, max_value)

        return rounded

    # ------------------------------------------------------------------------------------------------------------------
    def _sendValueToFrontend(self, value):
        self.sendUpdate(value)

