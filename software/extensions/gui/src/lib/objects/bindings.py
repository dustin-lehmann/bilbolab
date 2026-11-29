"""
Bindings connect a widget to a value in your program, so the two stay in sync without hand-written glue.

    speed_slider.bind(robot.control, 'max_speed')                    # both ways
    pitch_number.bind(robot.state, 'pitch', direction='to_widget')   # the widget only shows the value
    gain_input.bind(settings, 'gain', direction='to_target')         # the widget only writes the value
    voltage_number.bind(lambda: battery.read_voltage())              # any function as a read-only source

The target is an object and an attribute name, a dict and a key, or a function that returns the value.

Callbacks are not replaced by this: a bound widget still calls its callbacks as before, and you can use both on
the same widget.

How it works: values going to the widget are polled at `rate` Hz and only sent when they change. Values coming
from the widget are written to the target the moment the widget reports a change.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable

from core.utils.logging_utils import Logger

_logger = Logger('GUI bindings', 'DEBUG')

# Names of the callbacks through which widgets report a change made by the user, in the order they are tried
CHANGE_CALLBACKS = ('value_changed', 'changed', 'selection_changed')

_UNSET = object()


class Binding:
    """One connection between a widget and a target value. Created by `Widget.bind()`."""

    def __init__(self, widget, target: Any, name: str | None = None, *, direction: str = 'both',
                 rate: float = 10, to_widget: Callable | None = None, to_target: Callable | None = None):
        if direction not in ('both', 'to_widget', 'to_target'):
            raise ValueError("direction must be 'both', 'to_widget' or 'to_target'")
        if name is None:
            if not callable(target):
                raise ValueError("Give an attribute name or key, or pass a function as the target")
            if direction == 'to_target':
                raise ValueError("A function target can only be read, so direction cannot be 'to_target'")
            direction = 'to_widget'
        if rate <= 0:
            raise ValueError('rate must be positive')

        self.widget = widget
        self.target = target
        self.name = name
        self.direction = direction
        self.period = 1.0 / rate
        self.to_widget = to_widget  # converts a target value into a widget value
        self.to_target = to_target  # converts a widget value into a target value
        self.active = True

        self._last = _UNSET  # last target value that was sent to the widget
        self._applying = False  # True while this binding itself sets the widget value
        self._next_poll = 0.0
        self._change_callback = None

        if direction in ('both', 'to_target'):
            self._listenToWidget()
        if direction in ('both', 'to_widget'):
            _poller.add(self)

    # === METHODS ======================================================================================================
    def release(self):
        """Stop keeping the widget and the target in sync."""
        self.active = False
        _poller.remove(self)

    # ------------------------------------------------------------------------------------------------------------------
    def read(self) -> Any:
        if self.name is None:
            return self.target()
        if isinstance(self.target, dict):
            return self.target[self.name]
        return getattr(self.target, self.name)

    # ------------------------------------------------------------------------------------------------------------------
    def write(self, value: Any):
        if isinstance(self.target, dict):
            self.target[self.name] = value
        else:
            setattr(self.target, self.name, value)

    # ------------------------------------------------------------------------------------------------------------------
    def poll(self):
        """Send the target value to the widget if it changed. Called by the poller thread."""
        value = self.read()
        if self._last is not _UNSET and value == self._last:
            return
        self._last = value
        shown = self.to_widget(value) if self.to_widget is not None else value
        if getattr(self.widget, 'value', _UNSET) == shown:
            return  # the widget already shows it; setting it again would only make the widget report a change
        self._applying = True
        try:
            self.widget.value = shown
        finally:
            self._applying = False

    # === PRIVATE METHODS ==============================================================================================
    def _listenToWidget(self):
        callbacks = getattr(self.widget, 'callbacks', None)
        container = next((getattr(callbacks, name) for name in CHANGE_CALLBACKS if hasattr(callbacks, name)), None)
        if container is None:
            raise TypeError(f"{type(self.widget).__name__} does not report changes, so it can only be bound with "
                            f"direction='to_widget'")
        container.register(self._onWidgetChange)

    # ------------------------------------------------------------------------------------------------------------------
    def _onWidgetChange(self, value=_UNSET, *args, **kwargs):
        if not self.active or self._applying:
            return
        if value is _UNSET:
            value = self.widget.value
        stored = self.to_target(value) if self.to_target is not None else value
        try:
            self.write(stored)
        except Exception as e:
            _logger.error(f"Binding of '{getattr(self.widget, 'id', '?')}': could not write {stored!r}: {e}")
            return
        # the poller must not send this value straight back to the widget
        try:
            self._last = self.read()
        except Exception:
            self._last = stored


class _Poller:
    """One background thread for all bindings that send values to widgets."""

    def __init__(self):
        self._bindings: list[Binding] = []
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None

    def add(self, binding: Binding):
        with self._lock:
            self._bindings.append(binding)
            if self._thread is None:
                self._thread = threading.Thread(target=self._run, name='gui-bindings', daemon=True)
                self._thread.start()

    def remove(self, binding: Binding):
        with self._lock:
            if binding in self._bindings:
                self._bindings.remove(binding)

    def _run(self):
        while True:
            now = time.monotonic()
            with self._lock:
                due = [b for b in self._bindings if b.active and now >= b._next_poll]
            for binding in due:
                binding._next_poll = now + binding.period
                try:
                    binding.poll()
                except Exception as e:
                    _logger.error(f"Binding of '{getattr(binding.widget, 'id', '?')}' failed and was released: {e}")
                    binding.release()
            time.sleep(0.01)


_poller = _Poller()
