import json
from typing import Any

from core.utils.callbacks import callback_definition, CallbackContainer
from core.utils.logging_utils import Logger
from extensions.gui.src.lib.objects.objects import Widget
import dataclasses
from extensions.gui.src.lib.objects.config import ConfigBase, WidgetConfig


_INVALID = object()  # marker: no option with this key


@callback_definition
class MultiSelectWidgetCallbacks:
    """
    Defines callbacks for MultiSelectWidget:
      - selection_changed: fired when the user picks a new option
      - long_click: fired when the user long-presses on the widget
    """
    selection_changed: CallbackContainer
    long_click: CallbackContainer


@dataclasses.dataclass
class MultiSelectWidgetConfig(WidgetConfig):
    lockable: bool = False
    locked: bool = False
    title: Any = None
    title_position: str = 'top'  # 'top' or 'left'
    titleStyle: str = 'bold'
    color: Any = dataclasses.field(default_factory=lambda: [0.2, 0.2, 0.2])
    text_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1])
    visible: bool = True

    # Options declared only by the frontend (MultiSelectWidget in src/lib/objects/js/select.js). None: the frontend default applies.
    options: Any = None
    value: Any = None

    _optional = WidgetConfig._optional + ('options', 'value',)
    _aliases = {'titlePosition': 'title_position'}


class MultiSelectWidget(Widget):
    """
    A drop-down (multi-select) widget that shows a list of options, displays the current selection,
    and optionally can be locked to prevent changes.
    """

    type = "multi_select"
    callbacks: MultiSelectWidgetCallbacks

    # === INIT =========================================================================================================
    def __init__(
            self,
            widget_id: str,
            *,
            options: dict = None,
            value=None,
            config: dict | None = None,
            **kwargs
    ):
        super().__init__(widget_id)

        self.logger = Logger(f"MultiSelectWidget {self.id}", "DEBUG")
        self.callbacks = MultiSelectWidgetCallbacks()

        if config is None:
            config = {}

        # Default configuration values
        # Merge defaults, caller args, and any extra kwargs
        self.config = MultiSelectWidgetConfig.from_kwargs({**config, **kwargs}, owner=self)

        if self.config['title'] is None:
            self.config['title'] = self.id

        self.options = options

        # Check if options is looking correct
        if not isinstance(options, dict):
            raise TypeError("options must be a dict")

        # Without a value the first option is selected, like a drop-down in a browser does
        if value is None and self.options:
            value = next(iter(self.options))
        if value is not None and value not in self.options:
            raise ValueError(f"Value {value} is not a valid option")
        self._value = value

        # Validate that if color is a list, its length matches options
        col = self.config["color"]
        opts = self.options
        if isinstance(col, list) and len(col) != len(opts) and not (
                isinstance(col, list) and all(isinstance(c, (str, list)) for c in col)
        ):
            # If it’s a list of colors, expect length == len(options).
            self.logger.debug("Color list length does not match number of options; ignoring per-option mapping.")

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def value(self) -> Any:
        return self._value

    @value.setter
    def value(self, value: Any):
        key = self._resolveKey(value)
        if key is _INVALID:
            self.logger.error(f"Value {value} is not a valid option")
        else:
            self._value = key
        self._sendValueToFrontend(self.value)

    # ------------------------------------------------------------------------------------------------------------------
    def _resolveKey(self, value: Any) -> Any:
        """
        The option key for `value`. The browser sends keys back as strings (JSON object keys always are), so a
        string is mapped back to the original key, e.g. '2' -> 2. Returns _INVALID if there is no such option.
        """
        options = self.options or {}
        try:
            if value in options:
                return value
        except TypeError:  # unhashable
            return _INVALID
        if isinstance(value, str):
            for key in options:
                # str(): 2 -> '2'; json: True -> 'true', None -> 'null' (how the key was sent)
                if str(key) == value or (not isinstance(key, str) and json.dumps(key) == value):
                    return key
        return _INVALID

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        """
        Returns a dictionary describing this widget’s state for front-end rendering.
        """
        config = {
            'type': 'multi_select',
            'id': self.id,
            'options': self.options,
            'value': self.value,
            **self.config,
        }

        return config

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message: dict, sender=None) -> Any:
        """
        Handle incoming messages from the front-end. Expected message shapes:
          { "event": "multi_select_change", "data": { "value": new_value } }
          { "event": "multi_select_long_click" }
        """
        self.logger.debug(f"Received message: {message}")

        if 'event' not in message:
            self.logger.warning(f"Unknown message received: {message}")
            return

        match message['event']:
            case 'multi_select_change':
                new_value = message.get('data', {}).get('value')
                key = self._resolveKey(new_value)
                if key is _INVALID:
                    self.logger.error(f"Value {new_value} is not a valid option")
                    self._sendValueToFrontend(self.value)  # show the valid selection again
                    return
                self.value = key
                self.callbacks.selection_changed.call(self.value)
            case 'multi_select_long_click':
                self.callbacks.long_click.call()

    # ------------------------------------------------------------------------------------------------------------------
    def _sendValueToFrontend(self, value):
        self.function(
            function_name='setValue',
            args=value
        )

    # ------------------------------------------------------------------------------------------------------------------
    # ------------------------------------------------------------------------------------------------------------------
    # ------------------------------------------------------------------------------------------------------------------
    def init(self, *args, **kwargs):
        """
        Called once when the GUI is first constructed.
        You may push the initial state to the front-end here if needed.
        """
        pass
