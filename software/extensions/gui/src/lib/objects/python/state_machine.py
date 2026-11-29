"""
StateMachineWidget: shows the states of any state machine as a graph, highlights the current one and reports
clicks on states. It is the BilboModeWidget with a general interface; both use the same frontend.
"""
from __future__ import annotations

from extensions.gui.src.lib.objects.python.bilbo_mode import BilboModeWidget


class StateMachineWidget(BilboModeWidget):
    """
        machine = StateMachineWidget('experiment',
                                     states={'idle': 'Idle', 'run': 'Running', 'done': 'Done'},
                                     transitions=[('idle', 'run'), ('run', 'done'), ('done', 'idle')],
                                     current='idle')
        machine.callbacks.mode_clicked.register(lambda widget, mode_id, **kw: machine.set_state(mode_id))

    :param states: {id: name} or {id: (name, color)} or a list of dicts {'id', 'name', 'color'}
    :param transitions: pairs (from, to). Only states reachable from the current one can be clicked.
    :param current: id of the state that is active at the start (default: the first one)
    """
    DEFAULT_COLOR = [0.36, 0.61, 0.86]

    def __init__(self, widget_id: str | None = None, states=None, transitions=None, current: str | None = None,
                 **kwargs):
        modes = self._normalizeStates(states or {})
        edges = [list(pair) for pair in (transitions or [])]
        known = {mode['id'] for mode in modes}
        for edge in edges:
            if len(edge) != 2 or edge[0] not in known or edge[1] not in known:
                raise ValueError(f"Transition {edge} does not connect two known states")
        if current is None and modes:
            current = modes[0]['id']
        if current is not None and current not in known:
            raise ValueError(f"Unknown state '{current}'")
        super().__init__(widget_id, modes=modes, edges=edges, current_mode=current, **kwargs)

    # === METHODS ======================================================================================================
    @property
    def state(self) -> str:
        return self.current_mode

    def set_state(self, state_id: str):
        """Make a state the current one. Does not check the transitions; that is the caller's decision."""
        if self.getModeById(state_id) is None:
            raise ValueError(f"Unknown state '{state_id}'")
        self.setMode(state_id)

    def can_go_to(self, state_id: str) -> bool:
        """True if there is a transition from the current state to this one."""
        return [self.current_mode, state_id] in [list(edge) for edge in self.edges]

    # === PRIVATE METHODS ==============================================================================================
    def _normalizeStates(self, states) -> list[dict]:
        if isinstance(states, dict):
            modes = []
            for state_id, value in states.items():
                name, color = value if isinstance(value, (tuple, list)) else (value, self.DEFAULT_COLOR)
                modes.append({'id': state_id, 'name': name, 'color': list(color)})
            return modes
        modes = []
        for state in states:
            if 'id' not in state:
                raise ValueError("Every state needs an 'id'")
            modes.append({'id': state['id'], 'name': state.get('name', state['id']),
                          'color': list(state.get('color', self.DEFAULT_COLOR))})
        return modes
