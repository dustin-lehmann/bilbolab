"""
Typed widget configuration.

Every widget declares its options as a dataclass derived from WidgetConfig. The dataclass is the single place where
an option's name, type and default live:

    @dataclasses.dataclass
    class StackConfig(WidgetConfig):
        direction: str = 'vertical'
        gap: int = 4

    class Stack(Node):
        Config = StackConfig

Options that a widget does not know are reported instead of being silently dropped (a typo like `colour=` or an
option that never existed). By default this is a warning; set `STRICT = True` (or the environment variable
BILBOLAB_GUI_STRICT_CONFIG=1) to raise instead.

A config object also behaves like a dict (`config['gap']`, `config.get('gap')`, `{**config}`), so code written for
the old dict configs keeps working.
"""
from __future__ import annotations

import dataclasses
import difflib
import os
from typing import Any, Iterator

from core.utils.logging_utils import Logger

STRICT: bool = os.environ.get('BILBOLAB_GUI_STRICT_CONFIG', '0') not in ('', '0', 'false', 'False')

_logger = Logger('GUI config', 'DEBUG')


class UnknownOptionError(TypeError):
    pass


@dataclasses.dataclass
class WidgetConfig:
    """Options every widget has."""
    padding_left: int = 0
    padding_right: int = 0
    padding_top: int = 0
    padding_bottom: int = 0
    tooltip: str = ''
    border: bool = True
    border_width: int = 1
    border_style: str = 'solid'
    disabled: bool = False
    dim: bool = False

    # Keyword arguments that belong to the widget, not to its config, and are therefore never reported as unknown.
    _passthrough = ('context_menu',)

    # === CONSTRUCTION =================================================================================================
    @classmethod
    def field_names(cls) -> tuple[str, ...]:
        return tuple(f.name for f in dataclasses.fields(cls))

    @classmethod
    def from_kwargs(cls, kwargs: dict, owner: str = ''):
        """Build a config from keyword arguments and report the ones this config does not know."""
        names = cls.field_names()
        known = {key: value for key, value in kwargs.items() if key in names}
        unknown = [key for key in kwargs if key not in names and key not in cls._passthrough]
        if unknown:
            cls._reportUnknown(unknown, owner)
        return cls(**known)

    @classmethod
    def _reportUnknown(cls, unknown: list[str], owner: str):
        names = cls.field_names()
        parts = []
        for key in unknown:
            close = difflib.get_close_matches(key, names, n=1)
            parts.append(f"'{key}'" + (f" (did you mean '{close[0]}'?)" if close else ''))
        text = f"{owner or cls.__name__}: unknown option{'s' if len(parts) > 1 else ''} {', '.join(parts)}"
        if STRICT:
            raise UnknownOptionError(text)
        _logger.warning(text)

    # === DICT COMPATIBILITY ===========================================================================================
    def keys(self):
        return self.field_names()

    def items(self):
        return [(name, getattr(self, name)) for name in self.field_names()]

    def values(self):
        return [getattr(self, name) for name in self.field_names()]

    def __iter__(self) -> Iterator[str]:
        return iter(self.field_names())

    def __contains__(self, key) -> bool:
        return key in self.field_names()

    def __getitem__(self, key: str) -> Any:
        if key not in self.field_names():
            raise KeyError(key)
        return getattr(self, key)

    def __setitem__(self, key: str, value: Any):
        if key not in self.field_names():
            raise KeyError(f"{type(self).__name__} has no option '{key}'")
        setattr(self, key, value)

    def get(self, key: str, default: Any = None) -> Any:
        return getattr(self, key) if key in self.field_names() else default

    def update(self, other=None, **kwargs):
        for key, value in {**(dict(other) if other else {}), **kwargs}.items():
            self[key] = value

    def to_dict(self) -> dict:
        return {name: getattr(self, name) for name in self.field_names()}
