"""
ParameterTable: an editor for a set of parameters, built from a dataclass (or any object or dict).

Each field gets the editor that fits its type: a number input with limits, a checkbox, a select for a list of
choices, a text input. Edits are collected first; nothing is written until "Apply", and "Revert" throws them away.

    @dataclasses.dataclass
    class Gains:
        kp: float = dataclasses.field(default=2.0, metadata={'min': 0, 'max': 20, 'unit': 'Nm/rad'})
        ki: float = 0.1
        enabled: bool = True
        mode: str = dataclasses.field(default='pid', metadata={'choices': ['pid', 'lqr']})

    table = ParameterTable('gains', gains)
    table.callbacks.applied.register(lambda changes, **kw: controller.update(**changes))

Field metadata (all optional): label, min, max, unit, choices, help.
"""
from __future__ import annotations

import dataclasses
from typing import Any

from core.utils.callbacks import callback_definition, CallbackContainer
from extensions.gui.src.lib.objects.layout import Grid
from extensions.gui.src.lib.objects.objects import Widget_Callbacks
from extensions.gui.src.lib.objects.python.buttons import Button
from extensions.gui.src.lib.objects.python.checkbox import CheckboxWidget
from extensions.gui.src.lib.objects.python.select import MultiSelectWidget
from extensions.gui.src.lib.objects.python.text import TextWidget
from extensions.gui.src.lib.objects.python.text_input import InputWidget


@dataclasses.dataclass
class Parameter:
    """Describes one row of a ParameterTable. Only needed when the target is not a dataclass with metadata."""
    name: str
    label: str | None = None
    min: float | None = None
    max: float | None = None
    unit: str = ''
    choices: list | None = None
    help: str = ''


@callback_definition
class ParameterTableCallbacks(Widget_Callbacks):
    changed: CallbackContainer  # (name, value) an editor was changed; not applied yet
    applied: CallbackContainer  # (changes: dict) the pending edits were written to the target
    reverted: CallbackContainer  # () the pending edits were thrown away


class ParameterTable(Grid):
    """
    :param table_id: id of the widget
    :param target: a dataclass instance, any object, or a dict whose values are edited
    :param parameters: which fields to show, as names or Parameter objects. Default: all fields of a dataclass,
                       all keys of a dict.
    """
    callbacks: ParameterTableCallbacks

    def __init__(self, table_id: str | None = None, target: Any = None, parameters: list | None = None, **kwargs):
        if target is None:
            raise ValueError('ParameterTable needs a target (dataclass instance, object or dict)')
        self.target = target
        self.parameters: list[Parameter] = self._collectParameters(target, parameters)
        if not self.parameters:
            raise ValueError('ParameterTable: no parameters to show')

        super().__init__(table_id, **{'rows': len(self.parameters) + 1, 'columns': 12, **kwargs})
        self.callbacks = ParameterTableCallbacks()
        self.pending: dict[str, Any] = {}
        self.editors: dict[str, Any] = {}
        self._loading = False

        for index, parameter in enumerate(self.parameters):
            editor = self._makeEditor(parameter)
            self.editors[parameter.name] = editor
            self.add(editor, row=index + 1, column=1, width=12, height=1)

        footer = len(self.parameters) + 1
        self.status = TextWidget(widget_id=f'{self.id}_status', text='No changes', font_size=9, border=False,
                                 horizontal_alignment='left', vertical_alignment='center')
        self.revert_button = Button(widget_id=f'{self.id}_revert', text='Revert', color=[0.3, 0.3, 0.33])
        self.apply_button = Button(widget_id=f'{self.id}_apply', text='Apply', color=[0.15, 0.45, 0.2])
        self.add(self.status, row=footer, column=1, width=6, height=1)
        self.add(self.revert_button, row=footer, column=7, width=3, height=1)
        self.add(self.apply_button, row=footer, column=10, width=3, height=1)
        self.revert_button.callbacks.click.register(lambda *args, **kw: self.revert())
        self.apply_button.callbacks.click.register(lambda *args, **kw: self.apply())

    # === METHODS ======================================================================================================
    def apply(self) -> dict:
        """Write the pending edits to the target and return them."""
        changes = dict(self.pending)
        for name, value in changes.items():
            self._write(name, value)
        self.pending.clear()
        self._showStatus()
        if changes:
            self.callbacks.applied.call(changes)
        return changes

    # ------------------------------------------------------------------------------------------------------------------
    def revert(self):
        """Throw the pending edits away and show the values of the target again."""
        self.pending.clear()
        self.refresh()
        self.callbacks.reverted.call()

    # ------------------------------------------------------------------------------------------------------------------
    def refresh(self):
        """Read the target again, e.g. after it was changed from somewhere else. Pending edits are kept."""
        self._loading = True
        try:
            for parameter in self.parameters:
                value = self.pending.get(parameter.name, self._read(parameter.name))
                self._show(parameter, value)
        finally:
            self._loading = False
        self._showStatus()

    # === PRIVATE METHODS ==============================================================================================
    @staticmethod
    def _collectParameters(target, parameters) -> list[Parameter]:
        if parameters is not None:
            return [p if isinstance(p, Parameter) else Parameter(name=str(p)) for p in parameters]
        if dataclasses.is_dataclass(target):
            result = []
            for field in dataclasses.fields(target):
                meta = field.metadata or {}
                result.append(Parameter(name=field.name, label=meta.get('label'), min=meta.get('min'),
                                        max=meta.get('max'), unit=meta.get('unit', ''),
                                        choices=meta.get('choices'), help=meta.get('help', '')))
            return result
        if isinstance(target, dict):
            return [Parameter(name=str(key)) for key in target]
        raise ValueError('Give the parameters to show when the target is neither a dataclass nor a dict')

    # ------------------------------------------------------------------------------------------------------------------
    def _read(self, name: str) -> Any:
        return self.target[name] if isinstance(self.target, dict) else getattr(self.target, name)

    def _write(self, name: str, value: Any):
        if isinstance(self.target, dict):
            self.target[name] = value
        else:
            setattr(self.target, name, value)

    # ------------------------------------------------------------------------------------------------------------------
    def _makeEditor(self, parameter: Parameter):
        value = self._read(parameter.name)
        label = parameter.label or parameter.name.replace('_', ' ')
        if parameter.unit:
            label = f'{label} [{parameter.unit}]'
        widget_id = f'{self.id}_{parameter.name}'
        limits = ''
        if parameter.min is not None or parameter.max is not None:
            low = '-inf' if parameter.min is None else parameter.min
            high = 'inf' if parameter.max is None else parameter.max
            limits = f'Allowed: {low} to {high}.'
        tooltip = ' '.join(text for text in (parameter.help, limits) if text) or None

        if parameter.choices:
            options = {str(choice): {'label': str(choice)} for choice in parameter.choices}
            editor = MultiSelectWidget(widget_id=widget_id, options=options, value=str(value), title=f'{label}:',
                                       title_position='left', tooltip=tooltip)
            lookup = {str(choice): choice for choice in parameter.choices}
            editor.callbacks.selection_changed.register(
                lambda key, *a, _p=parameter, _l=lookup, **kw: self._onEdit(_p, _l.get(key, key)))
        elif isinstance(value, bool):
            editor = CheckboxWidget(widget_id=widget_id, value=value, title=f'{label}:', title_position='left',
                                    tooltip=tooltip)
            editor.callbacks.changed.register(lambda new, *a, _p=parameter, **kw: self._onEdit(_p, bool(new)))
        else:
            datatype = 'int' if isinstance(value, int) else 'float' if isinstance(value, float) else None

            def valid(new, _p=parameter):
                return (_p.min is None or new >= _p.min) and (_p.max is None or new <= _p.max)

            extra = {'tooltip': tooltip} if tooltip else {}
            editor = InputWidget(widget_id=widget_id, value=value, datatype=datatype, title=f'{label}:',
                                 title_position='left', inputFieldWidth='90px', inputFieldPosition='right',
                                 validator=valid if datatype else None, **extra)
            editor.callbacks.value_changed.register(lambda new, *a, _p=parameter, **kw: self._onEdit(_p, new))
        return editor

    # ------------------------------------------------------------------------------------------------------------------
    def _show(self, parameter: Parameter, value: Any):
        editor = self.editors[parameter.name]
        shown = str(value) if parameter.choices else value
        if editor.value != shown:
            editor.value = shown

    # ------------------------------------------------------------------------------------------------------------------
    def _onEdit(self, parameter: Parameter, value: Any):
        if self._loading:
            return
        if value == self._read(parameter.name):
            self.pending.pop(parameter.name, None)
        else:
            self.pending[parameter.name] = value
        self._showStatus()
        self.callbacks.changed.call(parameter.name, value)

    # ------------------------------------------------------------------------------------------------------------------
    def _showStatus(self):
        if not self.pending:
            self.status.updateConfig(text='No changes', text_color=[0.6, 0.63, 0.67])
        else:
            names = ', '.join(self.pending)
            count = len(self.pending)
            self.status.updateConfig(text=f"{count} unsaved change{'s' if count > 1 else ''}: {names}",
                                     text_color=[0.85, 0.64, 0.23])
