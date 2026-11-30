"""
Timeline: a strip that shows what happened when — single events as markers and phases as bars — scrolling with
time. Meant for experiments: "trajectory started here, fault there".
"""
from __future__ import annotations

import dataclasses
import time
from typing import Any

from core.utils.uuid_utils import generate_uuid
from extensions.gui.src.lib.objects.config import WidgetConfig
from extensions.gui.src.lib.objects.objects import Widget


@dataclasses.dataclass
class TimelineConfig(WidgetConfig):
    title: str = ''
    window: float = 60.0  # seconds shown from the left edge to "now" at the right edge
    max_items: int = 200  # older events and phases are dropped
    event_color: Any = dataclasses.field(default_factory=lambda: [0.85, 0.85, 0.9])
    phase_color: Any = dataclasses.field(default_factory=lambda: [0.36, 0.61, 0.86])


class Timeline(Widget):
    """
        timeline = Timeline('timeline', window=60)
        timeline.event('Fault', color=[0.9, 0.3, 0.3])
        timeline.start_phase('Trajectory', color=[0.3, 0.7, 0.4])
        ...
        timeline.end_phase()
    """
    type = 'timeline'
    config: TimelineConfig

    def __init__(self, widget_id: str | None = None, **kwargs):
        super().__init__(widget_id)
        self.config = TimelineConfig.from_kwargs(kwargs, owner=self)
        self.items: list[dict] = []
        self._open_phase: dict | None = None

    # === METHODS ======================================================================================================
    def event(self, label: str, color=None, at: float | None = None) -> dict:
        """Mark a moment. `at` is a time.time() value; default: now."""
        item = {'id': generate_uuid(prefix='ev_'), 'kind': 'event', 'label': str(label), 'color': color,
                'start': time.time() if at is None else at, 'end': None}
        self._add(item)
        return item

    # ------------------------------------------------------------------------------------------------------------------
    def start_phase(self, label: str, color=None) -> dict:
        """Start a phase that lasts until end_phase() (or until the next start_phase())."""
        self.end_phase()
        item = {'id': generate_uuid(prefix='ph_'), 'kind': 'phase', 'label': str(label), 'color': color,
                'start': time.time(), 'end': None}
        self._open_phase = item
        self._add(item)
        return item

    # ------------------------------------------------------------------------------------------------------------------
    def end_phase(self):
        if self._open_phase is None:
            return
        self._open_phase['end'] = time.time()
        self.function('updateItem', {**self._open_phase, 'now': time.time()}, spread_args=False)
        self._open_phase = None

    # ------------------------------------------------------------------------------------------------------------------
    def clear(self):
        self.items.clear()
        self._open_phase = None
        self.function('clearItems', None, spread_args=False)

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        return {'id': self.uid, 'type': self.type, **self.config.to_dict()}

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        payload = super().getPayload()
        self._prune()
        payload['items'] = list(self.items)
        payload['now'] = time.time()  # lets the frontend correct for a different clock
        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> None:
        pass

    # === PRIVATE METHODS ==============================================================================================
    def _add(self, item: dict):
        self._prune()
        self.items.append(item)
        del self.items[:-self.config.max_items]
        self.function('addItem', {**item, 'now': time.time()}, spread_args=False)

    # ------------------------------------------------------------------------------------------------------------------
    def _prune(self, now: float | None = None):
        """Drop what scrolled out on the left: events and finished phases that ended before now - window
        (the browser removes them at the same point)."""
        left = (time.time() if now is None else now) - float(self.config.window)

        def visible(item: dict) -> bool:
            if item['kind'] == 'event':
                return item['start'] >= left
            return item['end'] is None or item['end'] >= left

        self.items[:] = [item for item in self.items if visible(item)]
