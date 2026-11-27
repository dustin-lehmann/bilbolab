import dataclasses
from typing import Any

from core.utils.dict_utils import ObservableDict, update_dict
from extensions.gui.src.lib.objects.objects import Widget
from extensions.gui.src.lib.objects.config import ConfigBase, WidgetConfig


@dataclasses.dataclass
class TextWidgetConfig(WidgetConfig):
    color: Any = 'transparent'
    text_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1])
    title: Any = None
    font_size: int | float = 12
    font_family: str = 'inherit'
    vertical_alignment: str = 'center'  # 'center', 'top, 'bottom'
    horizontal_alignment: str = 'center'  # 'left', 'right', 'center'
    font_weight: str = 'normal'
    font_style: str = 'normal'

    # Options declared only by the frontend (TextWidget in src/lib/objects/js/text.js). None: the frontend default applies.
    visible: Any = None
    title_horizontal_alignment: Any = None
    text: Any = None

    _optional = WidgetConfig._optional + ('visible', 'title_horizontal_alignment', 'text',)


class TextWidget(Widget):
    type = 'text'

    def __init__(self, widget_id: str = None, text: str = "", **kwargs):
        super().__init__(widget_id)

        self.text = text

        self.config = TextWidgetConfig.from_kwargs(kwargs, owner=self)

    @property
    def text(self):
        return self._text

    @text.setter
    def text(self, new_text):
        self._text = new_text
        self.updateConfig()

    def getConfiguration(self) -> dict:
        config = {
            'text': self.text,
            **self.config
        }
        return config

    def handleEvent(self, message, sender=None) -> Any:
        pass

    def init(self, *args, **kwargs):
        pass


# ======================================================================================================================
@dataclasses.dataclass
class StatusWidgetElement:
    label: str = ''
    color: list = dataclasses.field(default_factory=lambda: [0.0, 0.0, 0.0])
    status: str = ''
    label_color: list = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.8])
    status_color: list = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.8])


@dataclasses.dataclass
class StatusWidgetConfig(WidgetConfig):
    color: Any = 'transparent'
    text_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1])
    title: Any = None
    font_size: int | float = 10

    # Options declared only by the frontend (StatusWidget in src/lib/objects/js/text.js). None: the frontend default applies.
    elements: Any = None

    _optional = WidgetConfig._optional + ('elements',)


class StatusWidget(Widget):
    type = 'status'
    elements: dict[str, StatusWidgetElement]

    # ------------------------------------------------------------------------------------------------------------------
    def __init__(self, widget_id, elements: dict, **kwargs):
        super().__init__(widget_id)

        self.config = StatusWidgetConfig.from_kwargs(kwargs, owner=self)

        if elements is None:
            elements = {}

        self._elements = ObservableDict(elements, on_change=self._on_elements_changed)

    # ------------------------------------------------------------------------------------------------------------------
    @property
    def elements(self):
        return self._elements

    @elements.setter
    def elements(self, value):
        self._elements = ObservableDict(value, on_change=self._on_elements_changed)
        self._on_elements_changed()

    # ------------------------------------------------------------------------------------------------------------------
    def _on_elements_changed(self):
        self.updateConfig()

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        config = {
            'elements': {k: dataclasses.asdict(v) for k, v in self.elements.items()},
            **self.config
        }
        return config

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> Any:
        self.logger.warning(f"StatusWidget does not support handleEvent: {message}")

    # ------------------------------------------------------------------------------------------------------------------
    def init(self, *args, **kwargs):
        pass


# ======================================================================================================================
@dataclasses.dataclass
class LineScrollWidgetConfig(WidgetConfig):
    background_color: Any = dataclasses.field(default_factory=lambda: [0, 0, 0, 0])
    font_size: int | float = 7
    text_color: Any = dataclasses.field(default_factory=lambda: [1, 1, 1, 0.8])
    include_time_stamp: bool = True

    # Options declared only by the frontend (LineScrollTextWidget in src/lib/objects/js/text.js). None: the frontend default applies.
    auto_scroll_threshold: Any = None

    _optional = WidgetConfig._optional + ('auto_scroll_threshold',)


class LineScrollWidget(Widget):
    type = 'line_scroll_widget'

    lines: list

    # === INIT =========================================================================================================
    def __init__(self, widget_id: str, **kwargs):
        super().__init__(widget_id, **kwargs)

        self.lines = []
        self.config = LineScrollWidgetConfig.from_kwargs(kwargs, owner=self, base=self.config, base_wins=True)

    # === METHODS ======================================================================================================
    def addLine(self, text, color=None):
        self.lines.append({
            'text': text,
            'color': color if color is not None else self.config['text_color']
        })

        self.function(
            function_name="addLine",
            args=[text, color if color is not None else self.config['text_color']],
            spread_args=True
        )

    # ------------------------------------------------------------------------------------------------------------------
    def getConfiguration(self) -> dict:
        config = {
            **self.config,
        }
        return config

    # ------------------------------------------------------------------------------------------------------------------
    def getPayload(self) -> dict:
        payload = super().getPayload()
        payload['lines'] = self.lines
        return payload

    # ------------------------------------------------------------------------------------------------------------------
    def handleEvent(self, message, sender=None) -> None:
        pass
    # === PRIVATE METHODS ==============================================================================================
