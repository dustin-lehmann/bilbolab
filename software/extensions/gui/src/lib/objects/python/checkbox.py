from core.utils.callbacks import CallbackContainer, callback_definition
from core.utils.events import Event, event_definition
from extensions.gui.src.lib.objects.objects import Widget, Widget_Callbacks
import dataclasses
from typing import Any
from extensions.gui.src.lib.objects.config import ConfigBase, WidgetConfig


@callback_definition
class CheckboxWidgetCallbacks(Widget_Callbacks):
    changed: CallbackContainer


@event_definition
class CheckboxWidgetEvents:
    changed: Event


@dataclasses.dataclass
class CheckboxWidgetConfig(WidgetConfig):
    color: Any = dataclasses.field(default_factory=lambda: [0, 0, 0, 0])
    text_color: Any = dataclasses.field(default_factory=lambda: [0.8, 0.8, 0.8, 1])
    title: str = 'Checkbox:'
    title_position: str = 'left'  # 'top' or 'left'
    tooltip: Any = None
    checkbox_border_color: Any = '#999'
    checkbox_background_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.1])
    checkbox_check_color: Any = dataclasses.field(default_factory=lambda: [0, 1, 0, 1])
    checkbox_size: str = '16pt'
    margin_right: str = '10px'


class CheckboxWidget(Widget):
    type = 'checkbox'
    callbacks: CheckboxWidgetCallbacks
    value: bool

    config: CheckboxWidgetConfig

    # === INIT =========================================================================================================
    def __init__(self, widget_id: str, value: bool, config: dict = None, **kwargs):
        super().__init__(widget_id, **kwargs)

        self.config = CheckboxWidgetConfig.from_kwargs({**(config or {}), **kwargs}, owner=self, base=self.config, base_wins=True)
        self.callbacks = CheckboxWidgetCallbacks()
        self.events = CheckboxWidgetEvents()

        self.value = value

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def value(self) -> bool:
        return self._value

    @value.setter
    def value(self, new_value: bool):
        self._value = new_value
        self._sendValueToFrontend(new_value)
        self.callbacks.changed.call(new_value)

    # ------------------------------------------------------------------------------------------------------------------
    def _sendValueToFrontend(self, value):
        self.function(
            function_name='setValue',
            args=value
        )

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        """
        Returns a dictionary describing this widget’s state for front-end rendering.
        """
        config = {
            'type': 'checkbox',
            'id': self.id,
            'value': self.value,
            **self.config,
        }

        return config

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message: dict, sender=None) -> None:
        self.logger.debug(f"Received message: {message}")

        if 'event' not in message:
            self.logger.warning(f"Unknown message received: {message}")
            return
        event = message['event']

        match event:
            case 'checkbox_change':
                self.value = message['data']['value']
                self.accept(True, sender)
            case _:
                self.logger.warning(f"Unknown event message received: {message}")
                return

    # ------------------------------------------------------------------------------------------------------------------
    def init(self, *args, **kwargs):
        pass
