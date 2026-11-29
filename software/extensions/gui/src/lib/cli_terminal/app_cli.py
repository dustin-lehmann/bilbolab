"""
The CLI in the app.

The desktop GUI has a terminal to type commands into. On a phone typing is the slow part, so the app shows the same
commands as a list to tap: sets open like folders, a command without arguments runs on a tap, a command with
arguments opens a small form made from its argument definitions. Typing a line still works.

This class is the Python half. It is created by ``App.setCLI(cli)`` with the same ``CLI`` object the desktop GUI
takes (``gui.cli_terminal.setCLI(cli)``), so one set of commands serves both.

What a command returns is printed in the terminal of the app; so are its errors.
"""
from __future__ import annotations

import logging
import threading
import traceback
from typing import Any

from core.utils.logging_utils import Logger, enable_redirection
from extensions.tools.cli.cli import CLI, Command, CommandArgument, CommandSet

COLOR_ECHO = [0.55, 0.75, 1.0]
COLOR_RESULT = [0.88, 0.9, 0.93]
COLOR_ERROR = [1.0, 0.45, 0.4]
COLOR_WARNING = [1.0, 0.75, 0.35]


class CommandError(Exception):
    """Something about the request is wrong; the text is shown to the person as it is."""


class AppCLI:

    def __init__(self, app, cli: CLI):
        self.app = app
        self.cli = cli
        self.logger = Logger(f"AppCLI {cli.id}", 'WARNING')

        # the app shows the new commands when sets or commands are added later
        self.cli.callbacks.update.register(self._onCliUpdated)
        # the CLI reports wrong input through its loggers; pass those lines on to the app
        enable_redirection(self._onLog, minimum_level='WARNING')

    # === PAYLOAD ======================================================================================================
    def getPayload(self) -> dict:
        return {'id': self.cli.id, 'root': self.cli.root.getPayload()}

    # === MESSAGES FROM THE APP ========================================================================================
    def handleMessage(self, data: dict, sender=None) -> None:
        """
        ``{'kind': 'command', 'path': ['mission', 'goto'], 'values': {'x': '1.5', 'y': 1}, 'request': 7}`` or
        ``{'kind': 'line', 'line': 'mission goto -x 1.5 -y 1', 'request': 8}``
        """
        if not isinstance(data, dict):
            return
        # commands may take long (or wait on purpose): never block the connection of the app
        threading.Thread(target=self._handle, args=(data, sender), daemon=True).start()

    def _handle(self, data: dict, sender) -> None:
        request = data.get('request')
        try:
            if data.get('kind') == 'line':
                line = str(data.get('line', '')).strip()
                if not line:
                    return
                self.app.print(f'> {line}', color=COLOR_ECHO)
                result = self._runLine(line)
            else:
                command, kwargs, line = self._prepare(data.get('path') or [], data.get('values') or {})
                self.app.print(f'> {line}', color=COLOR_ECHO)
                result = command.function(**kwargs) if command.function is not None else None
                command.callbacks.completed.call(result)
        except CommandError as e:
            self.app.print(str(e), color=COLOR_ERROR)
            self._reply(sender, request, ok=False, text=str(e))
            return
        except Exception as e:  # the command itself failed
            self.logger.error(f"Command failed: {e}\n{traceback.format_exc()}")
            text = f'{type(e).__name__}: {e}'
            self.app.print(text, color=COLOR_ERROR)
            self._reply(sender, request, ok=False, text=text)
            return

        text = '' if result is None else str(result)
        if text:
            self.app.print(text, color=COLOR_RESULT)
        self._reply(sender, request, ok=True, text=text)

    def _reply(self, sender, request, ok: bool, text: str) -> None:
        if request is None:
            return
        self.app.function('onCliResult', args={'request': request, 'ok': ok, 'text': text}, spread_args=False,
                          client=sender)

    # === RUNNING ======================================================================================================
    def _runLine(self, line: str) -> Any:
        result = self.cli.runCommand(line, from_root=True, allow_set_change=False)
        if isinstance(result, CommandSet):
            raise CommandError(f'"{line}" is a set of commands. Add one of: '
                               f"{', '.join(list(result.commands) + list(result.children)) or 'nothing in it yet'}")
        return result

    def _prepare(self, path: list, values: dict) -> tuple[Command, dict, str]:
        """Find the command, turn the values of the form into arguments, and write the line one would type."""
        if not path:
            raise CommandError('No command given')
        node = self.cli.root
        for name in path[:-1]:
            if name not in node.children:
                raise CommandError(f'There is no set "{name}" in "{node.name}"')
            node = node.children[name]
        if path[-1] not in node.commands:
            raise CommandError(f'There is no command "{path[-1]}" in "{node.name}"')
        command = node.commands[path[-1]]

        kwargs, words = {}, [str(part) for part in path]
        for name, argument in command.arguments.items():
            raw = values.get(name)
            given = raw is not None and not (isinstance(raw, str) and raw.strip() == '')
            if argument.is_flag:
                value = bool(raw) if not isinstance(raw, str) else raw.strip().lower() in ('1', 'true', 'yes', 'on')
                if value:
                    words.append(f'--{name}')
            elif given:
                try:
                    value = self._cast(argument, raw)
                except (ValueError, TypeError):
                    raise CommandError(f'{name}: "{raw}" is not {self._describe(argument)}') from None
                words.append(f'--{name} {self._shown(argument, raw)}')
            elif argument.optional or argument.default is not None:
                value = argument.default
            else:
                raise CommandError(f'{name} is missing')
            kwargs[argument.original_name or name] = value
        return command, kwargs, ' '.join(words)

    @staticmethod
    def _cast(argument: CommandArgument, raw: Any) -> Any:
        if argument.type is bool and isinstance(raw, str):
            return raw.strip().lower() in ('1', 'true', 'yes', 'on')
        if isinstance(raw, str):
            raw = raw.strip()
            if argument.array_size > 0:
                if not raw.startswith('['):
                    raw = f'[{raw}]'  # "1, 2, 3" is fine for a list
            elif argument.type in (int, float):
                raw = raw.replace(',', '.')  # the number pad of a phone may write a decimal comma
        return argument.cast(raw)

    @staticmethod
    def _shown(argument: CommandArgument, raw: Any) -> str:
        """A value the way it is written in a typed command."""
        text = str(raw).strip()
        if argument.array_size > 0:
            return '[' + ','.join(part.strip() for part in text.strip('[]').split(',')) + ']'
        if argument.type in (int, float):
            return text.replace(',', '.')
        return f'"{text}"' if ' ' in text else text

    @staticmethod
    def _describe(argument: CommandArgument) -> str:
        if argument.array_size > 0:
            return f'a list of {argument.array_size} values'
        return {int: 'a whole number', float: 'a number', bool: 'yes or no'}.get(argument.type, 'a valid value')

    # === CALLBACKS ====================================================================================================
    def _onCliUpdated(self, *args, **kwargs):
        self.app.function('setCLI', args=self.getPayload(), spread_args=False)

    def _onLog(self, log_entry, log, logger, level):
        name = str(getattr(logger, 'name', logger))
        if not name.startswith(('Command ', 'CommandSet ', 'CLI ')):
            return
        if isinstance(level, str):
            level = logging.getLevelName(level.upper())
        is_error = isinstance(level, int) and level >= logging.ERROR
        text = str(log).split('\n')[0]  # without the traceback
        self.app.print(text, color=COLOR_ERROR if is_error else COLOR_WARNING)
