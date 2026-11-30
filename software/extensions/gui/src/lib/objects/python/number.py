import time
from datetime import datetime
from typing import Any

from core.utils.dict_utils import update_dict
from extensions.gui.src.lib.objects.objects import Widget
import dataclasses
from extensions.gui.src.lib.objects.config import ConfigBase, WidgetConfig


@dataclasses.dataclass
class DigitalNumberWidgetConfig(WidgetConfig):
    title: Any = None
    title_position: str = 'left'  # 'left' or 'top'
    show_unused_digits: bool = True
    unit: str = ''  # shown small behind the value, e.g. 'deg' or 'm/s'
    color: Any = dataclasses.field(default_factory=lambda: [0.5, 0.5, 0.5, 0.0])
    text_color: Any = dataclasses.field(default_factory=lambda: [1.0, 1.0, 1.0])
    value_color: Any = dataclasses.field(default_factory=lambda: [1.0, 1.0, 1.0])
    color_ranges: Any = dataclasses.field(default_factory=lambda: [])

    # Options declared only by the frontend (DigitalNumberWidget in src/lib/objects/js/text.js). None: the frontend default applies.
    visible: Any = None
    min_value: Any = None
    max_value: Any = None
    value: Any = None
    increment: Any = None
    title_is_latex: Any = None

    _optional = WidgetConfig._optional + ('visible', 'min_value', 'max_value', 'value', 'increment', 'title_is_latex',)


class DigitalNumberWidget(Widget):
    """
    A number shown in a fixed-width digital display.

    Values are always clamped to [min_value, max_value]: the display width is derived from the bounds, so a value
    outside them would not fit. With `warn_on_out_of_bounds` a warning is logged when a value has to be clamped
    (once per excursion, not on every update). `min_value`, `max_value` and `increment` can be changed at any time,
    by assignment or with updateConfig(); the change is sent to the browser and the current value is clamped to the
    new bounds.
    """
    Config = DigitalNumberWidgetConfig  # subclasses with more options set their own config class here
    type: str = "digital_number"
    value: int | float

    _BOUND_KEYS = ('min_value', 'max_value', 'increment', 'value')

    def __init__(self, widget_id: str = None,
                 value: int | float = 0,
                 min_value: int | float = 0,
                 max_value: int | float = 100,
                 increment: int | float = 1,
                 warn_on_out_of_bounds: bool = True,
                 **kwargs):
        super().__init__(widget_id)

        # Default configuration

        self.config = self.Config.from_kwargs(kwargs, owner=self)

        self.warn_on_out_of_bounds = warn_on_out_of_bounds
        self._out_of_bounds = False

        self._min_value = min_value
        self._max_value = max_value
        self._increment = increment

        self.value = value

        if self.config['title'] is None:
            self.config['title'] = widget_id

    # ------------------------------------------------------------------------------------------------------
    @property
    def value(self) -> int | float:
        return self._value

    @value.setter
    def value(self, new_value: int | float):
        self._value = self._clamp(new_value)
        self._sendValueToFrontend(self._value)

    # ------------------------------------------------------------------------------------------------------
    @property
    def min_value(self) -> int | float:
        return self._min_value

    @min_value.setter
    def min_value(self, new_value: int | float):
        self.updateConfig(min_value=new_value)

    @property
    def max_value(self) -> int | float:
        return self._max_value

    @max_value.setter
    def max_value(self, new_value: int | float):
        self.updateConfig(max_value=new_value)

    @property
    def increment(self) -> int | float:
        return self._increment

    @increment.setter
    def increment(self, new_value: int | float):
        self.updateConfig(increment=new_value)

    # ------------------------------------------------------------------------------------------------------
    def updateConfig(self, **kwargs):
        # bounds, increment and value are kept on the widget, not in the config: route them here and re-clamp
        own = {key: kwargs.pop(key) for key in self._BOUND_KEYS if key in kwargs}
        for key in ('min_value', 'max_value', 'increment'):
            if key in own:
                if not isinstance(own[key], (int, float)):
                    raise ValueError(f"{key} must be an integer or float.")
                setattr(self, f'_{key}', own[key])
        if 'value' in own:
            self._value = self._clamp(own['value'])
        elif own and hasattr(self, '_value'):
            self._value = self._clamp(self._value, warn=False)
        super().updateConfig(**kwargs)

    # ------------------------------------------------------------------------------------------------------
    def _clamp(self, value, warn: bool = True):
        if not isinstance(value, (int, float)):
            raise ValueError("Value must be an integer or float.")
        lo, hi = self._min_value, self._max_value
        if lo is not None and hi is not None and lo > hi:
            lo, hi = hi, lo
        clamped = value
        if lo is not None and clamped < lo:
            clamped = lo
        if hi is not None and clamped > hi:
            clamped = hi
        out = clamped != value
        if out and warn and self.warn_on_out_of_bounds and not self._out_of_bounds:
            self.logger.warning(f"Value {value} is outside [{lo}, {hi}] and was clamped to {clamped}")
        self._out_of_bounds = out
        return clamped

    # ------------------------------------------------------------------------------------------------------
    def _sendValueToFrontend(self, value):
        self.sendUpdate(value)

    # ------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        config = {
            **self.config,
            'value': self.value,
            'min_value': self.min_value,
            'max_value': self.max_value,
            'increment': self.increment,
        }
        return config

    def handleEvent(self, message, sender=None) -> Any:
        self.logger.error(f"DigitalNumberWidget does not support handleEvent: {message}")

    def init(self, *args, **kwargs):
        pass


@dataclasses.dataclass
class DigitalClockWidgetConfig(WidgetConfig):
    visible: bool = True
    color: Any = dataclasses.field(default_factory=lambda: [0, 0, 0, 0])
    text_color: Any = dataclasses.field(default_factory=lambda: [1.0, 1.0, 1.0, 0.8])
    display_format: str = "HH:mm:ss.SS"
    running: bool = False
    increment: float = 0.1  # discrete step size in seconds
    allow_negative: bool = False
    value: Any = None


class DigitalClockWidget(Widget):
    type: str = "digital_clock"

    _start_time: float | None = None  # monotonic start time when running
    _stopped_time: float | None = None  # accumulated seconds when stopped; None => placeholder
    _running: bool = False

    # === INIT =====================================================================================================
    def __init__(self, widget_id: str = None, **kwargs):
        super().__init__(widget_id)

        self.config = DigitalClockWidgetConfig.from_kwargs(kwargs, owner=self)

        self._running = bool(self.config.get("running", False))
        cfg_value = self.config.get("value", None)
        self._stopped_time = None if cfg_value is None else float(cfg_value)

        # Cannot be running with None value
        if self._running and self._stopped_time is None:
            self._running = False
            self.config["running"] = False

        self._start_time = time.monotonic() if self._running else None

    # === INTERNAL ===================================================================================================
    def _inc_safe(self) -> float:
        inc = float(self.config.get("increment", 0.1) or 0.1)
        return inc if inc > 0 else 0.1

    def _quantize(self, v: float) -> float:
        inc = self._inc_safe()
        q = round(v / inc) * inc
        return float(f"{q:.9f}")

    # === PROPERTIES ===================================================================================================
    @property
    def value(self) -> float | None:
        """
        Current clock value in seconds, or None => placeholder.
        Uses discrete stepping based on increment:
            base + floor(elapsed/inc)*inc
        """
        if self._stopped_time is None:
            return None

        base = float(self._stopped_time)

        if not self._running or self._start_time is None:
            return self._quantize(base)

        inc = self._inc_safe()
        elapsed = time.monotonic() - self._start_time
        steps = int(elapsed // inc) * inc
        v = base + steps

        if not self.config.get("allow_negative", False):
            v = max(0.0, v)

        return self._quantize(v)

    # === CONFIG ===================================================================================================
    def getConfiguration(self) -> dict:
        return {
            **self.config,
            "running": self._running,
            "value": self.value,
        }

    # === FRONTEND CONTROL =========================================================================================
    def start(self):
        """
        Start the relative clock.
        If value is None, start from 0.0 (or keep whatever was set).
        """
        if self._running:
            self.config["running"] = True
            return self.function(function_name="start", args=None)

        if self._stopped_time is None:
            self._stopped_time = 0.0
            self.config["value"] = 0.0

        self._running = True
        self.config["running"] = True
        self._start_time = time.monotonic()

        self.function(function_name="set", args=self.value)
        self.function(function_name="start", args=None)

    def stop(self):
        """
        Stop the relative clock and freeze the value.
        """
        if not self._running:
            self._running = False
            self.config["running"] = False
            self.config["value"] = self._stopped_time if self._stopped_time is not None else None
            return self.function(function_name="stop", args=None)

        frozen = self.value  # quantized float (not None)
        self._stopped_time = float(frozen) if frozen is not None else None

        self._running = False
        self.config["running"] = False
        self.config["value"] = self._stopped_time
        self._start_time = None

        self.function(function_name="stop", args=None)
        self.function(function_name="set", args=self.value)

    def set(self, seconds: float | None):
        """
        Set the clock to seconds, or None => placeholder.
        - If None: stops and shows placeholder
        - If float: sets base; if running, continues from that base
        """
        if seconds is None:
            self._running = False
            self.config["running"] = False
            self._start_time = None
            self._stopped_time = None
            self.config["value"] = None
            # JS set() treats null/undefined as placeholder
            return self.function(function_name="set", args=None)

        v = float(seconds)
        if not self.config.get("allow_negative", False):
            v = max(0.0, v)

        v = self._quantize(v)

        self._stopped_time = v
        self.config["value"] = v

        if self._running:
            self._start_time = time.monotonic()

        self.function(function_name="set", args=v)

    def reset(self):
        """
        Stop the clock and show the placeholder ("--:--:--"), i.e. "no time yet". The browser's reset() does the
        same. To show zero instead, call set(0); start() after reset() begins at 0.
        """
        self.stop()
        self.set(None)

    def set_to_wall_clock_now(self):
        """
        Set to current wall clock time-of-day (seconds since midnight).
        """
        now = datetime.now()
        seconds = (
                now.hour * 3600
                + now.minute * 60
                + now.second
                + now.microsecond / 1_000_000.0
        )
        self.set(seconds)
        self.function(function_name="setToWallClockNow", args=None)

    # === EVENTS ===================================================================================================
    def handleEvent(self, message, sender=None) -> Any:
        self.logger.error(f"DigitalClockWidget does not support handleEvent: {message}")

    def init(self, *args, **kwargs):
        pass


# === SPARKLINE NUMBER =================================================================================================
@dataclasses.dataclass
class SparklineNumberConfig(DigitalNumberWidgetConfig):
    history: int = 120  # number of samples in the trace
    sample_period: int = 250  # ms between two samples; history * sample_period is the time span shown
    sparkline_color: Any = None  # None: the theme's accent color
    sparkline_fill: bool = True  # shade the area under the trace
    title_position: str = 'top'


class SparklineNumber(DigitalNumberWidget):
    """
    A digital number with a small trace of its recent values behind it, for when the trend matters but a full
    plot would be too much. The trace is scaled between `min_value` and `max_value`. Used like a
    DigitalNumberWidget: set `.value` or bind it.
    """
    type = 'sparkline_number'
    Config = SparklineNumberConfig
