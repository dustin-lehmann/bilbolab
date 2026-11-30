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

Options that a widget does not declare are reported (a typo like `colour=`, or an option that never existed).
By default this is a warning and the option is still passed on to the frontend, because some options are so far
only known there; declare them in the dataclass when they show up. Set `STRICT = True` (or the environment
variable BILBOLAB_GUI_STRICT_CONFIG=1) to raise instead.

A config object also behaves like a dict (`config['gap']`, `config.get('gap')`, `{**config}`), so code written for
the old dict configs keeps working.
"""
from __future__ import annotations

import dataclasses
import difflib
import inspect
import os
from typing import Any, Iterator

from core.utils.logging_utils import Logger

STRICT: bool = os.environ.get('BILBOLAB_GUI_STRICT_CONFIG', '0') not in ('', '0', 'false', 'False')

_logger = Logger('GUI config', 'DEBUG')


class UnknownOptionError(TypeError):
    pass


class ConfigBase:
    """
    Behaviour shared by all config dataclasses: building from keyword arguments, reporting unknown options and
    dict-style access. It declares no options itself.
    """

    # Keyword arguments that belong to the widget, not to its config, and are therefore never reported as unknown.
    _passthrough = ('context_menu',)

    # Options that are left to the frontend's own default while they are None (see WidgetConfig).
    _optional = ()

    # Other spellings of an option, {alias: option}; e.g. a camelCase name an older version declared but the browser
    # never read. Both are accepted, and the value always ends up in the option the browser reads.
    _aliases = {}

    def __post_init__(self):
        self._extra = {}  # options that are not declared (yet) but were passed anyway

    # === CONSTRUCTION =================================================================================================
    @classmethod
    def field_names(cls) -> tuple[str, ...]:
        return tuple(f.name for f in dataclasses.fields(cls))

    @classmethod
    def own_field_names(cls) -> tuple[str, ...]:
        """Options declared by this class itself, without the inherited ones."""
        return tuple(name for name in inspect.get_annotations(cls) if not name.startswith('_'))

    @classmethod
    def from_kwargs(cls, kwargs: dict, owner: Any = '', base=None, base_wins: bool = False):
        """
        Build a config from keyword arguments and report the ones this config does not declare.

        :param kwargs: the options given by the caller
        :param owner: the widget (or a name) used in the report, e.g. "Button 'start'"
        :param base: config of the parent class (dict or config object) to carry over
        :param base_wins: True if a value in `base` replaces this class's own default, False if it only fills
                          options this class does not declare itself
        """
        if not isinstance(owner, str):
            owner = f"{type(owner).__name__} '{getattr(owner, 'id', '')}'"
        names = cls.field_names()
        config = cls()

        if base is not None:
            own = cls.own_field_names()
            for key in base.keys():
                if key in names:
                    if base_wins or key not in own:
                        setattr(config, key, base[key])
                else:
                    config._extra[key] = base[key]

        unknown = []
        for key, value in kwargs.items():
            key = cls._aliases.get(key, key)
            if key in names:
                setattr(config, key, value)
            elif key in cls._passthrough:
                continue
            else:
                unknown.append(key)
                config._extra[key] = value

        if unknown:
            cls._reportUnknown(unknown, owner)
        return config

    @classmethod
    def defaults(cls) -> dict:
        """The default options as a plain dict."""
        return cls().to_dict()

    @classmethod
    def check(cls, options: dict, owner: Any = '') -> None:
        """Report the options this config does not declare, without building a config (for dict-based code)."""
        if not isinstance(owner, str):
            owner = f"{type(owner).__name__} '{getattr(owner, 'id', '')}'"
        names = cls.field_names()
        unknown = [key for key in (options or {}) if key not in names and key not in cls._passthrough]
        if unknown:
            cls._reportUnknown(unknown, owner)

    @classmethod
    def _reportUnknown(cls, unknown: list[str], owner: str):
        names = cls.field_names()
        parts = []
        for key in unknown:
            close = difflib.get_close_matches(key, names, n=1)
            parts.append(f"'{key}'" + (f" (did you mean '{close[0]}'?)" if close else ''))
        text = (f"{owner or cls.__name__}: option{'s' if len(parts) > 1 else ''} {', '.join(parts)} "
                f"not declared in {cls.__name__}")
        if STRICT:
            raise UnknownOptionError(text)
        _logger.warning(text)

    # === DICT COMPATIBILITY ===========================================================================================
    def to_dict(self) -> dict:
        """The options as they are sent to the frontend."""
        result = {}
        for name in self.field_names():
            value = getattr(self, name)
            if value is None and name in self._optional:
                continue
            result[name] = value
        result.update(self._extra)
        return result

    def keys(self):
        return self.to_dict().keys()

    def items(self):
        return self.to_dict().items()

    def values(self):
        return self.to_dict().values()

    def __iter__(self) -> Iterator[str]:
        return iter(self.to_dict())

    def __len__(self) -> int:
        return len(self.to_dict())

    def __contains__(self, key) -> bool:
        # An option that is left to the frontend (None) counts as absent, as it was with the old dict configs.
        key = self._aliases.get(key, key)
        if key in self.field_names():
            return not (key in self._optional and getattr(self, key) is None)
        return key in self._extra

    def __getitem__(self, key: str) -> Any:
        key = self._aliases.get(key, key)
        if key in self.field_names():
            return getattr(self, key)
        return self._extra[key]

    def __setitem__(self, key: str, value: Any):
        key = self._aliases.get(key, key)
        if key in self.field_names():
            setattr(self, key, value)
        else:
            self._extra[key] = value

    def get(self, key: str, default: Any = None) -> Any:
        return self[key] if key in self else default

    def setdefault(self, key: str, default: Any = None) -> Any:
        if key not in self:
            self[key] = default
        return self[key]

    def pop(self, key: str, *default):
        if key in self._extra:
            return self._extra.pop(key)
        if key in self.field_names():
            raise KeyError(f"'{key}' is a declared option of {type(self).__name__} and cannot be removed")
        if default:
            return default[0]
        raise KeyError(key)

    def update(self, other=None, **kwargs):
        for key, value in {**(dict(other) if other else {}), **kwargs}.items():
            self[key] = value

    def copy(self) -> dict:
        return self.to_dict()


@dataclasses.dataclass
class WidgetConfig(ConfigBase):
    """
    Options every widget has. While one of them is None it is not sent, and the frontend's own default for that
    widget applies.
    """
    padding_left: int | None = None
    padding_right: int | None = None
    padding_top: int | None = None
    padding_bottom: int | None = None
    tooltip: str | None = None
    border: bool | None = None
    border_width: int | None = None
    border_style: str | None = None
    disabled: bool | None = None
    dim: bool | None = None
    show_context_menu: bool | None = None
    description: str | None = None
    hover_tooltip_delay: int | None = None  # ms
    tooltip_position: str | None = None  # 'top' | 'bottom'
    tooltip_gap: int | None = None  # px between the widget and its tooltip

    _optional = ('padding_left', 'padding_right', 'padding_top', 'padding_bottom', 'tooltip', 'border',
                 'border_width', 'border_style', 'disabled', 'dim', 'show_context_menu', 'description',
                 'hover_tooltip_delay', 'tooltip_position', 'tooltip_gap')
