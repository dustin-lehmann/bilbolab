"""
LogViewer: a list of log entries with level filter and text search, so logs no longer have to share the
terminal with the commands.
"""
from __future__ import annotations

import collections
import dataclasses
import logging
import time
from typing import Any

from core.utils.logging_utils import enable_redirection, disable_redirection
from extensions.gui.src.lib.objects.config import WidgetConfig
from extensions.gui.src.lib.objects.objects import Widget

LEVELS = ('debug', 'info', 'warning', 'error')


@dataclasses.dataclass
class LogViewerConfig(WidgetConfig):
    title: str = 'Log'
    max_entries: int = 500  # older entries are dropped
    min_level: str = 'debug'  # lowest level that is shown when the page opens
    show_source: bool = True  # show the name of the logger
    newest_first: bool = False


class LogViewer(Widget):
    """
        log = LogViewer('log')
        log.add('Controller started', level='info', source='control')
        log.follow_loggers(minimum_level='INFO')    # show everything the BilboLab loggers print
    """
    type = 'log_viewer'
    config: LogViewerConfig

    def __init__(self, widget_id: str | None = None, **kwargs):
        super().__init__(widget_id)
        self.config = LogViewerConfig.from_kwargs(kwargs, owner=self)
        if self.config.min_level not in LEVELS:
            raise ValueError(f"min_level must be one of {LEVELS}")
        self.entries: collections.deque = collections.deque(maxlen=self.config.max_entries)
        self._following = False

    # === METHODS ======================================================================================================
    def add(self, text: Any, level: str = 'info', source: str = ''):
        """Add an entry. `level` is 'debug', 'info', 'warning' or 'error'."""
        level = str(level).lower()
        if level not in LEVELS:
            level = 'info'
        entry = {'time': time.time(), 'level': level, 'source': source, 'text': str(text)}
        self.entries.append(entry)
        self.function('addEntry', entry, spread_args=False)

    # ------------------------------------------------------------------------------------------------------------------
    def clear(self):
        self.entries.clear()
        self.function('clearEntries', None, spread_args=False)

    # ------------------------------------------------------------------------------------------------------------------
    def follow_loggers(self, minimum_level: str = 'INFO'):
        """Show what the BilboLab loggers (core.utils.logging_utils.Logger) print."""
        if not self._following:
            enable_redirection(self._onLog, minimum_level=minimum_level)
            self._following = True

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        return {'id': self.uid, 'type': self.type, **self.config.to_dict()}

    # ------------------------------------------------------------------------------------------------------------------
    def updateConfig(self, **kwargs):
        """A changed min_level also changes the active filter of open pages; max_entries resizes the history."""
        if 'min_level' in kwargs:
            kwargs['min_level'] = str(kwargs['min_level']).lower()
            if kwargs['min_level'] not in LEVELS:
                raise ValueError(f"min_level must be one of {LEVELS}")
        if 'max_entries' in kwargs and kwargs['max_entries'] != self.entries.maxlen:
            self.entries = collections.deque(self.entries, maxlen=kwargs['max_entries'])
        super().updateConfig(**kwargs)

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        payload = super().getPayload()
        payload['entries'] = list(self.entries)
        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> None:
        if message.get('event') == 'cleared':
            self.entries.clear()

    # ------------------------------------------------------------------------------------------------------------------
    def onDelete(self):
        if self._following:
            disable_redirection(self._onLog)
            self._following = False

    # === PRIVATE METHODS ==============================================================================================
    def _onLog(self, log_entry, log, logger, level):
        if isinstance(level, int):
            if level >= logging.ERROR:
                name = 'error'
            elif level >= logging.WARNING:
                name = 'warning'
            elif level >= logging.INFO:
                name = 'info'
            else:
                name = 'debug'
        else:
            name = str(level).lower()
        self.add(log, level=name, source=getattr(logger, 'name', ''))
