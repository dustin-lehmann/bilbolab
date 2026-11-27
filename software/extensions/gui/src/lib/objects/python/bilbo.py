from core.utils.dict_utils import update_dict
from extensions.gui.src.lib.objects.objects import Widget
import dataclasses
from typing import Any
from extensions.gui.src.lib.objects.config import ConfigBase, WidgetConfig


@dataclasses.dataclass
class BILBO_WidgetConfig(WidgetConfig):
    robot_id: str = 'bilbo'
    robot_color: Any = dataclasses.field(default_factory=lambda: [0.7, 0.2, 0.2, 1])

    # Options declared only by the frontend (BILBO_OverviewWidget in src/lib/objects/js/bilbo.js). None: the frontend default applies.
    id_number: Any = None
    color: Any = None

    _optional = WidgetConfig._optional + ('id_number', 'color',)


class BILBO_Widget(Widget):

    type = 'bilbo_overview'


    # === INIT =========================================================================================================
    def __init__(self, widget_id: str, **kwargs):
        super().__init__(widget_id, **kwargs)

        self.config = BILBO_WidgetConfig.from_kwargs(kwargs, owner=self, base=self.config, base_wins=True)


    # === METHODS ======================================================================================================
    def getConfiguration(self) -> dict:
        config = {
            **self.config,
        }
        return config

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> None:
        self.logger.debug(f"Received message: {message}")