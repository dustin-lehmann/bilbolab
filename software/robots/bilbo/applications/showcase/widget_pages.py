import base64
"""
The Widgets category of the showcase: one page per kind of widget, each with something to click.

Every page has a small feed on the right that shows what the widgets report back to Python.
"""

import math
import os
import random
import threading
import time

import numpy as np

from core.utils.plotting.plot import quick_plot

from bilbolab_gui.gui import Category, Page
from bilbolab_gui.lib.objects.layout import Grid, Stack, Tabs, Collapsible
from bilbolab_gui.lib.objects.objects import (ContextMenuItem, ContextMenuGroup, Widget_Group, PagedWidgetGroup,
                                                    GroupPageWidget)
from bilbolab_gui.lib.objects.python.buttons import Button, ConfirmButton, MultiStateButton
from bilbolab_gui.lib.objects.python.callout import Callout, CalloutType
from bilbolab_gui.lib.objects.python.checkbox import CheckboxWidget
from bilbolab_gui.lib.objects.python.dial import RotaryDialWidget
from bilbolab_gui.lib.objects.python.image import ImageWidget, UpdatableImageWidget
from bilbolab_gui.lib.objects.python.indicators import (CircleIndicator, LoadingIndicator, ProgressIndicator,
                                                              BatteryIndicatorWidget, ConnectionIndicator,
                                                              InternetIndicator, NetworkIndicator, JoystickIndicator)
from bilbolab_gui.lib.objects.python.joystick import JoystickWidget
from bilbolab_gui.lib.objects.python.log_viewer import LogViewer
from bilbolab_gui.lib.objects.python.number import DigitalNumberWidget, DigitalClockWidget, SparklineNumber
from bilbolab_gui.lib.objects.python.popup import Popup
from bilbolab_gui.lib.objects.python.select import MultiSelectWidget
from bilbolab_gui.lib.objects.python.sliders import SliderWidget, ClassicSliderWidget
from bilbolab_gui.lib.objects.python.state_machine import StateMachineWidget
from bilbolab_gui.lib.objects.python.table import (Table, TableGroup, TextColumn, NumberColumn, SliderColumn,
                                                         CheckboxColumn, IndicatorColumn, SelectColumn, ButtonColumn)
from bilbolab_gui.lib.objects.python.text import (TextWidget, StatusWidget, StatusWidgetElement,
                                                        LineScrollWidget)
from bilbolab_gui.lib.objects.python.text_input import InputWidget
from bilbolab_gui.lib.objects.python.timeline import Timeline
from bilbolab_gui.lib.plot.lineplot.lineplot_widget import LinePlotWidget
from bilbolab_gui.lib.plot.realtime.rt_plot import RT_Plot_Widget


def _make_gradient_data_uri(width: int, height: int, phase: float) -> str:
    """Create a data URI of a colour gradient PNG that shifts with `phase`."""
    import struct
    import zlib

    # Build raw RGBA rows
    raw_rows = bytearray()
    for y in range(height):
        raw_rows.append(0)  # PNG filter byte (None)
        for x in range(width):
            r = int(127.5 + 127.5 * math.sin(2 * math.pi * x / width + phase))
            g = int(127.5 + 127.5 * math.sin(2 * math.pi * y / height + phase * 0.7))
            b = int(127.5 + 127.5 * math.sin(phase + 1.0))
            raw_rows.extend([r, g, b, 255])

    # Minimal PNG encoder
    def png_chunk(chunk_type: bytes, data: bytes) -> bytes:
        chunk = chunk_type + data
        return struct.pack('>I', len(data)) + chunk + struct.pack('>I', zlib.crc32(chunk) & 0xFFFFFFFF)

    ihdr = struct.pack('>IIBBBBB', width, height, 8, 6, 0, 0, 0)  # 8-bit RGBA
    compressed = zlib.compress(bytes(raw_rows))

    png = b'\x89PNG\r\n\x1a\n'
    png += png_chunk(b'IHDR', ihdr)
    png += png_chunk(b'IDAT', compressed)
    png += png_chunk(b'IEND', b'')

    b64 = base64.b64encode(png).decode('ascii')
    return f'data:image/png;base64,{b64}'


GREEN = [0.15, 0.45, 0.2]
RED = [0.5, 0.15, 0.15]
BLUE = [0.2, 0.35, 0.55]
AMBER = [0.5, 0.42, 0.1]
PURPLE = [0.35, 0.25, 0.45]
GREY = [0.27, 0.28, 0.32]
NOTE = [0.7, 0.75, 0.8]
OK = [0.1, 0.7, 0.2]
WARN = [0.8, 0.7, 0.1]
BAD = [0.9, 0.15, 0.15]


def _note(widget_id: str, text: str) -> TextWidget:
    return TextWidget(widget_id=widget_id, font_size=10, horizontal_alignment='left', vertical_alignment='top',
                      text_color=NOTE, border=False, text=text)


class WidgetPages:

    def __init__(self, app):
        self.app = app
        self.category = Category(id='widgets', name='Widgets', icon='W')
        app.addCategory(self.category)
        self._tickers = []  # functions called once per second with the time since the start
        self._fast = []  # functions called ten times per second
        self._started = time.time()
        self._after_start = []

        for position, build in enumerate([self._buttons, self._inputs, self._displays, self._plots, self._tables,
                                          self._layout, self._feedback, self._media], start=1):
            build(position)

    # === helpers ======================================================================================================
    def _page(self, page_id: str, name: str, position: int, feed_title: str):
        """A page with a feed in the right column. Returns (page, say)."""
        page = Page(id=page_id, name=name)
        self.category.addPage(page, position=position)
        feed = LineScrollWidget(widget_id=f'{page_id}_feed', font_size=8, include_time_stamp=True,
                                background_color=[0, 0, 0, 0.25])
        page.add(feed, row=1, column=39, width=12, height=18)
        feed.addLine(feed_title, color=[0.6, 0.85, 0.65, 1])
        return page, feed.addLine

    def _callout(self, text: str, kind=CalloutType.INFO):
        self.app.callout_handler.add(Callout(content=text, callout_type=kind, timeout=4))

    # === BUTTONS ======================================================================================================
    def _buttons(self, position: int):
        page, say = self._page('buttons', 'Buttons', position, 'What the buttons report')

        colors = Grid('button_colors', rows=1, columns=5, border_width=0)
        for i, (name, color) in enumerate([('Green', GREEN), ('Red', RED), ('Blue', BLUE), ('Amber', AMBER),
                                           ('Purple', PURPLE)]):
            button = Button(widget_id=f'b_{name.lower()}', text=name, color=color)
            colors.add(button, row=1, column=1 + i, width=1, height=1)
            button.callbacks.click.register(lambda *a, _n=name, **kw: say(f'Button: {_n}'))
        page.add(Collapsible('b_colors_box', title='Button', child=colors), row=1, column=1, width=38, height=4)

        counter = Button(widget_id='b_counter', text='Clicked 0 times', color=GREY,
                         tooltip='A button can change its own text and colour.')
        clicks = [0]

        def on_counter(*args, **kwargs):
            clicks[0] += 1
            shade = min(0.6, 0.2 + 0.04 * clicks[0])
            counter.updateConfig(text=f'Clicked {clicks[0]} times', color=[0.15, shade, 0.3])
            say(f'Counter: {clicks[0]}')

        counter.callbacks.click.register(on_counter)
        page.add(counter, row=5, column=1, width=9, height=3)

        gear = MultiStateButton(id='b_gear', states=['PARK', 'DRIVE', 'SPORT'], title='MultiStateButton',
                                color=[GREY, GREEN, AMBER], tooltip='Steps through its states on every click.')
        state = {'gear': 'PARK', 'power': 'OFF'}

        def on_gear(button, *args, **kwargs):
            states = button.states
            state['gear'] = states[(states.index(state['gear']) + 1) % len(states)]
            gear.updateConfig(state=state['gear'])
            say(f"Gear: {state['gear']}")

        gear.callbacks.click.register(on_gear)
        page.add(gear, row=5, column=10, width=9, height=3)

        power = MultiStateButton(id='b_power', states=['OFF', 'ON'], title='As a toggle', color=[GREY, GREEN])

        def on_power(*args, **kwargs):
            state['power'] = 'ON' if state['power'] == 'OFF' else 'OFF'
            power.updateConfig(state=state['power'])
            say(f"Power: {state['power']}")

        power.callbacks.click.register(on_power)
        page.add(power, row=5, column=19, width=9, height=3)

        confirm = ConfirmButton(widget_id='b_confirm', text='ConfirmButton', color=RED, confirm_text='Click again',
                                tooltip='Only fires on a second click within three seconds.')
        confirm.callbacks.click.register(lambda *a, **kw: say('Confirmed'))
        page.add(confirm, row=5, column=28, width=11, height=3)

        menu_button = Button(widget_id='b_menu', text='Right-click: context menu', color=PURPLE)
        hello = ContextMenuItem(id='hello', name='Say hello')
        more = ContextMenuGroup(id='more', name='More', type='submenu')
        nested = ContextMenuItem(id='nested', name='An entry in a sub-menu')
        more.addItem(nested)
        menu_button.context_menu.addItem(hello)
        menu_button.context_menu.addItem(more)
        hello.callbacks.click.register(lambda *a, **kw: self._callout('Hello from the context menu.',
                                                                      CalloutType.SUCCESS))
        nested.callbacks.click.register(lambda *a, **kw: say('Context menu: sub-menu entry'))
        page.add(menu_button, row=9, column=1, width=14, height=3)

        tip_button = Button(widget_id='b_tip', text='Rest the mouse here: tooltip', color=BLUE,
                            tooltip='Every widget can carry a tooltip.\nIt shows after a moment of hovering,\n'
                                    'or at once on a right-click.')
        page.add(tip_button, row=9, column=15, width=14, height=3)
        small = Grid('b_small', rows=2, columns=5, border_width=0)
        for i in range(10):
            key = Button(widget_id=f'b_key_{i}', text=str((i + 1) % 10), color=GREY)
            small.add(key, row=1 + i // 5, column=1 + i % 5, width=1, height=1)
            key.callbacks.click.register(lambda *a, _d=(i + 1) % 10, **kw: say(f'Key {_d}'))
        page.add(small, row=9, column=29, width=10, height=3)

        page.add(_note('b_note', 'Buttons report clicks through callbacks: button.callbacks.click.register(f).\n'
                                 'Size and position come from the grid; a group of small buttons is a Grid node '
                                 'inside the page.'), row=13, column=1, width=38, height=3)

    # === INPUTS =======================================================================================================
    def _inputs(self, position: int):
        page, say = self._page('inputs', 'Inputs', position, 'What the inputs report')

        sliders = Grid('i_sliders', rows=5, columns=1, border_width=0)
        level = SliderWidget(widget_id='i_level', title='SliderWidget', min_value=0, max_value=100, increment=1,
                             value=40, color=[0.3, 0.5, 0.7], continuousUpdates=True)
        fine = SliderWidget(widget_id='i_fine', title='With decimals, reports on release', min_value=0, max_value=1,
                            increment=0.01, value=0.25, color=[0.5, 0.3, 0.6])
        classic = ClassicSliderWidget(widget_id='i_classic', value=30, increment=5, title='ClassicSlider:',
                                      title_position='left', valuePosition='right')
        sliders.add(level, row=1, column=1, width=1, height=2)
        sliders.add(fine, row=3, column=1, width=1, height=2)
        sliders.add(classic, row=5, column=1, width=1, height=1)
        page.add(Collapsible('i_sliders_box', title='Sliders', child=sliders), row=1, column=1, width=14, height=9)
        level.callbacks.value_changed.register(lambda value, *a, **kw: say(f'Slider: {value}'))
        fine.callbacks.value_changed.register(lambda value, *a, **kw: say(f'Fine slider: {value}'))
        classic.callbacks.value_changed.register(lambda value, *a, **kw: say(f'Classic slider: {value}'))

        dials = Grid('i_dials', rows=1, columns=2, border_width=0)
        dial = RotaryDialWidget(widget_id='i_dial', min_value=0, max_value=100, increment=1, value=35,
                                continuousUpdates=True, dialColor=[0.4, 0.7, 0.9], dialWidth=6, title='Smooth')
        snap = RotaryDialWidget(widget_id='i_snap', min_value=-90, max_value=90, increment=15, value=0,
                                dialColor=[0.95, 0.6, 0.25], dialWidth=6, title='Steps of 15')
        dials.add(dial, row=1, column=1, width=1, height=1)
        dials.add(snap, row=1, column=2, width=1, height=1)
        page.add(Collapsible('i_dials_box', title='Rotary dials', child=dials), row=1, column=15, width=12, height=9)
        dial.callbacks.value_changed.register(lambda value, *a, **kw: say(f'Dial: {value}'))
        snap.callbacks.value_changed.register(lambda value, *a, **kw: say(f'Snap dial: {value}'))

        stick = JoystickWidget('i_stick', title='JoystickWidget', show_values=True, max_updates_per_second=5)
        page.add(stick, row=1, column=27, width=12, height=9)
        stick.callbacks.position_changed.register(lambda x, y, *a, **kw: say(f'Joystick: {x:+.2f} {y:+.2f}'))

        fields = Grid('i_fields', rows=5, columns=1, border_width=0)
        name = InputWidget(widget_id='i_name', title='Text:', title_position='left', value='bilbo1',
                           inputFieldWidth='140px', inputFieldPosition='right')
        number = InputWidget(widget_id='i_number', title='Number 0–10:', title_position='left', datatype='float',
                             value=2.5, validator=lambda x: 0 <= x <= 10, inputFieldWidth='80px',
                             inputFieldPosition='right',
                             tooltip='A validator rejects values outside 0 to 10:\nthe field turns red and keeps '
                                     'the old value.')
        select = MultiSelectWidget(widget_id='i_select', title='Select:', title_position='left', value='normal',
                                   options={'normal': {'label': 'Normal', 'color': [0.3, 0.3, 0.4]},
                                            'sport': {'label': 'Sport', 'color': [0.6, 0.3, 0.1]},
                                            'eco': {'label': 'Eco', 'color': [0.1, 0.5, 0.2]}})
        check = CheckboxWidget(widget_id='i_check', title='Checkbox:', title_position='left', value=True)
        fields.add(name, row=1, column=1, width=1, height=1)
        fields.add(number, row=2, column=1, width=1, height=1)
        fields.add(select, row=3, column=1, width=1, height=1)
        fields.add(check, row=4, column=1, width=1, height=1)
        page.add(Collapsible('i_fields_box', title='Fields', child=fields), row=10, column=1, width=14, height=9)
        name.callbacks.value_changed.register(lambda value, *a, **kw: say(f'Text: {value}'))
        number.callbacks.value_changed.register(lambda value, *a, **kw: say(f'Number: {value}'))
        select.callbacks.selection_changed.register(lambda value, *a, **kw: say(f'Select: {value}'))
        check.callbacks.changed.register(lambda value, *a, **kw: say(f'Checkbox: {value}'))

        # --- bindings: two widgets and one Python object keep each other up to date ---------------------------------
        class Shared:
            value = 40.0

        shared = Shared()
        bound = Grid('i_bound', rows=4, columns=1, border_width=0)
        bound_slider = SliderWidget(widget_id='i_bound_slider', title='Slider', min_value=0, max_value=100,
                                    increment=1, value=40, color=[0.2, 0.55, 0.45], continuousUpdates=True)
        bound_dial = RotaryDialWidget(widget_id='i_bound_dial', min_value=0, max_value=100, increment=1, value=40,
                                      continuousUpdates=True, dialColor=[0.3, 0.8, 0.6], dialWidth=6, title='Dial')
        bound.add(bound_slider, row=1, column=1, width=1, height=1)
        bound.add(bound_dial, row=2, column=1, width=1, height=3)
        page.add(Collapsible('i_bound_box', title='Bound to one value', child=bound), row=10, column=15, width=12,
                 height=9)
        bound_slider.bind(shared, 'value')
        bound_dial.bind(shared, 'value')

        page.add(_note('i_note', 'Inputs report through callbacks, or are bound to an attribute with '
                                 'widget.bind(object, "name").\n\nThe slider and the dial on the left are both '
                                 'bound to the same Python attribute: move one and the other follows, without a '
                                 'callback.'),
                 row=10, column=27, width=12, height=9)

    # === DISPLAYS =====================================================================================================
    def _displays(self, position: int):
        page, say = self._page('displays', 'Displays', position, 'Displays only show; nothing to report')

        numbers = Grid('d_numbers', rows=1, columns=4, border_width=0)
        n_plain = DigitalNumberWidget(widget_id='d_plain', title='Leading zeros', value=0, min_value=0,
                                      max_value=999, increment=0.1, unit='rpm')
        n_signed = DigitalNumberWidget(widget_id='d_signed', title='Signed', value=0, min_value=-180, max_value=180,
                                       increment=0.1, unit='deg')
        n_ranges = DigitalNumberWidget(widget_id='d_ranges', title='Colour ranges', value=0, min_value=0,
                                       max_value=100, increment=1, unit='°C', show_unused_digits=False,
                                       color_ranges=[{'min': 60, 'max': 80, 'color': [0.95, 0.75, 0.3]},
                                                     {'min': 80, 'max': 100, 'color': [0.95, 0.4, 0.3]}],
                                       tooltip='Amber from 60, red from 80.')
        n_spark = SparklineNumber(widget_id='d_spark', title='SparklineNumber', min_value=0, max_value=100,
                                  increment=1, unit='%', show_unused_digits=False)
        for i, widget in enumerate([n_plain, n_signed, n_ranges, n_spark]):
            numbers.add(widget, row=1, column=1 + i, width=1, height=1)
        page.add(Collapsible('d_numbers_box', title='Digital numbers', child=numbers), row=1, column=1, width=38,
                 height=5)

        status = StatusWidget(widget_id='d_status', elements={
            'controller': StatusWidgetElement(label='Controller', color=OK, status='Running'),
            'imu': StatusWidgetElement(label='IMU', color=OK, status='OK'),
            'tracking': StatusWidgetElement(label='Tracking', color=WARN, status='Searching'),
            'link': StatusWidgetElement(label='Link', color=OK, status='5 GHz'),
        })
        page.add(status, row=6, column=1, width=12, height=6)

        battery = BatteryIndicatorWidget(widget_id='d_battery', value=0.8, voltage=16.2, show='percentage')
        page.add(battery, row=6, column=13, width=6, height=3)
        clock = DigitalClockWidget(widget_id='d_clock', display_format='HH:mm:ss')
        page.add(clock, row=9, column=13, width=10, height=3)
        self._clock = clock
        spinner = LoadingIndicator(widget_id='d_spinner', color=[0.5, 0.7, 0.9], speed=1.0, spinning=True)
        page.add(spinner, row=6, column=19, width=4, height=3)

        leds = Grid('d_leds', rows=1, columns=4, border_width=0)
        led_widgets = []
        for i, color in enumerate([[0.2, 0.85, 0.3], [0.9, 0.75, 0.1], [0.9, 0.3, 0.25], [0.3, 0.6, 0.95]]):
            led = CircleIndicator(widget_id=f'd_led_{i}', color=color, size=55, blinking=(i == 3),
                                  blinking_frequency=2.0)
            leds.add(led, row=1, column=1 + i, width=1, height=1)
            led_widgets.append((led, color))
        page.add(leds, row=6, column=23, width=16, height=3)

        icons = Widget_Group(group_id='d_icons', rows=1, columns=4, border_width=0)
        link = ConnectionIndicator(widget_id='d_link')
        internet = InternetIndicator(widget_id='d_internet')
        network = NetworkIndicator(widget_id='d_network')
        pad = JoystickIndicator(widget_id='d_pad')
        for i, widget in enumerate([link, internet, network, pad]):
            icons.addWidget(widget, row=1, column=1 + i, width=1, height=1)
        page.add(icons, row=9, column=23, width=16, height=3)
        link.setValue('high')
        internet.setValue(True)
        network.setValue(True)
        pad.setValue(False)

        linear = ProgressIndicator(widget_id='d_linear', value=0.0, title='ProgressIndicator', label='0%',
                                   type='linear', direction='horizontal', track_fill_color=[0.3, 0.6, 0.9, 0.8])
        page.add(linear, row=13, column=1, width=22, height=2)
        text = TextWidget(widget_id='d_text', font_size=11, text='TextWidget\nplain text, any size and colour',
                          text_color=[0.85, 0.9, 1.0])
        page.add(text, row=13, column=23, width=16, height=2)
        page.add(_note('d_note', 'All values on this page are set from Python once or ten times per second: '
                                 'widget.value = x, or widget.updateConfig(...) for anything else.'),
                 row=16, column=1, width=38, height=2)

        def fast(t: float):
            n_plain.value = round(450 + 400 * math.sin(t / 3), 1)
            n_signed.value = round(180 * math.sin(t / 5), 1)
            temperature = round(55 + 40 * math.sin(t / 6))
            n_ranges.value = temperature
            n_spark.value = round(50 + 45 * math.sin(t / 2) * math.cos(t / 7))
            fraction = (t % 12) / 12
            linear.value = fraction
            linear.updateConfig(label=f'{int(fraction * 100)}%')

        def slow(t: float):
            step = int(t)
            for index, (led, color) in enumerate(led_widgets[:3]):
                led.updateConfig(color=color if step % 3 == index else [0.2, 0.22, 0.25])
            battery.updateConfig(value=1.0 - (t % 60) / 60, voltage=round(16.8 - 2.4 * (t % 60) / 60, 1))
            link.setValue(['high', 'medium', 'low'][(step // 4) % 3])
            pad.setValue(step % 8 < 4)
            searching = step % 10 < 5
            status.elements['tracking'].status = 'Searching' if searching else 'Locked'
            status.elements['tracking'].color = WARN if searching else OK
            status.updateConfig()

        self._fast.append(fast)
        self._tickers.append(slow)

    # === PLOTS ========================================================================================================
    def _plots(self, position: int):
        page, say = self._page('plots', 'Plots', position, 'Plot events')

        live = RT_Plot_Widget(widget_id='p_live', plot_config={
            'title': 'Realtime plot, two axes', 'x_axis_config': {'window_time': 15, 'pre_delay': 0.15},
            'buffer_size': 600})
        live.plot.add_y_axis('left', config={'label': 'Signal', 'side': 'left', 'precision': 1, 'min': -1.5,
                                              'max': 1.5, 'color': [0.7, 0.7, 0.7, 1]})
        live.plot.add_y_axis('right', config={'label': 'Noise', 'side': 'right', 'precision': 1, 'min': 0, 'max': 4,
                                               'color': [0.7, 0.7, 0.7, 1], 'grid': False})
        sine = live.plot.add_timeseries('sine', config={'y_axis': 'left', 'name': 'sine',
                                                        'color': [0.3, 0.65, 0.95, 1], 'width': 2})
        square = live.plot.add_timeseries('square', config={'y_axis': 'left', 'name': 'square',
                                                            'color': [0.8, 0.8, 0.8, 0.7], 'width': 1,
                                                            'line_dash': [6, 4]})
        noise = live.plot.add_timeseries('noise', config={'y_axis': 'right', 'name': 'noise',
                                                          'color': [0.95, 0.6, 0.25, 1], 'width': 2})
        page.add(live, row=1, column=1, width=38, height=8)

        curve = LinePlotWidget(widget_id='p_curve', title='Line plot: a curve replaced as a whole')
        curve.plot.add_y_axis('y', label='Amplitude', min=-1.2, max=1.2)
        curve.plot.x_axis.set(min=0, max=360, ticks_mode='auto', label='Angle [deg]')
        series = curve.plot.add_series('wave', y_axis='y', width=2, color=[0.3, 0.8, 0.6])
        page.add(curve, row=9, column=1, width=14, height=10)

        # a matplotlib figure, made with the plotting library of the framework and shown as an image
        figure = UpdatableImageWidget(widget_id='p_figure', fit='contain')
        page.add(figure, row=9, column=15, width=14, height=10)

        frequency = SliderWidget(widget_id='p_frequency', title='Sine frequency [Hz]', min_value=0.1, max_value=2,
                                 increment=0.1, value=0.5, color=[0.3, 0.5, 0.7], continuousUpdates=True)
        harmonics = SliderWidget(widget_id='p_harmonics', title='Harmonics in the curve', min_value=1, max_value=9,
                                 increment=1, value=3, color=[0.2, 0.55, 0.45], continuousUpdates=True)
        page.add(frequency, row=9, column=29, width=10, height=2)
        page.add(harmonics, row=11, column=29, width=10, height=2)
        page.add(_note('p_note', 'The realtime plot gets one value per series ten times per second.\n'
                                 'The line plot is sent a full curve whenever the lower slider moves.\n'
                                 'The figure next to it is matplotlib: Python renders it with '
                                 'core/utils/plotting and sends the picture.'),
                 row=13, column=29, width=10, height=6)

        phase = [0.0]

        def fast(t: float):
            phase[0] += 2 * math.pi * float(frequency.value or 0.5) * 0.1
            value = math.sin(phase[0])
            sine.set_value(value)
            square.set_value(1.0 if value >= 0 else -1.0)
            noise.set_value(1.5 + random.gauss(0, 0.4) + 0.8 * math.sin(t / 4))

        def draw(*args, **kwargs):
            count = int(float(harmonics.value or 3))
            points = []
            for degree in range(0, 361, 3):
                x = math.radians(degree)
                y = sum(math.sin(k * x) / k for k in range(1, 2 * count, 2)) * 4 / math.pi
                points.append((degree, round(y, 3)))
            series.set(points)
            say(f'Curve drawn with {count} harmonics')
            render['wanted'] = count
            render['changed'] = time.time()
            if not render['busy']:
                render['busy'] = True
                threading.Thread(target=render_figure, daemon=True).start()

        # Rendering takes a moment, so it runs in its own thread and waits until the slider has come to rest
        render = {'wanted': 0, 'done': 0, 'busy': False, 'changed': 0.0}

        def render_figure():
            try:
                while render['done'] != render['wanted']:
                    if time.time() - render['changed'] < 0.4:
                        time.sleep(0.05)
                        continue
                    count = render['wanted']
                    x = np.linspace(0, 2 * np.pi, 400)
                    parts = [4 / np.pi * np.sin(k * x) / k for k in range(1, 2 * count, 2)]
                    labels = [f'harmonic {k}' for k in range(1, 2 * count, 2)][:4] + [None] * max(0, count - 4)
                    plot = quick_plot(np.degrees(x), parts + [np.sum(parts, axis=0)], labels=labels + ['sum'],
                                      title=f'Square wave from {count} harmonic{"s" if count > 1 else ""}',
                                      xlabel='Angle [deg]', ylabel='Amplitude', xlim=(0, 360), ylim=(-1.4, 1.4),
                                      size=(6.0, 4.2), font_size=11.0, stairs=False, open_pdf=False)
                    figure.setFromMatplotLib(plot.figure, dpi=110, transparent=False, facecolor='white')
                    plot.close()
                    render['done'] = count
            finally:
                render['busy'] = False

        harmonics.callbacks.value_changed.register(draw)
        self._fast.append(fast)
        self._after_start.append(draw)

    # === TABLES =======================================================================================================
    def _tables(self, position: int):
        page, say = self._page('tables', 'Tables', position, 'What the table reports')

        table = Table(widget_id='t_fleet')
        table.add_column(TextColumn(id='name', title='Robot', width=0.20, font_align='left'))
        table.add_column(NumberColumn(id='volt', title='Battery [V]', increment=0.1, width=0.14, align='right'))
        table.add_column(SliderColumn(id='load', title='Load', min_value=0, max_value=100, increment=1, width=0.22))
        table.add_column(CheckboxColumn(id='armed', title='Armed', width=0.10))
        table.add_column(IndicatorColumn(id='link', title='Link', width=0.10))
        table.add_column(SelectColumn(id='role', title='Role', width=0.14,
                                      options={'lead': 'Lead', 'follow': 'Follow', 'idle': 'Idle'}))
        table.add_column(ButtonColumn(id='ping', title='', width=0.10))
        lab = TableGroup(id='lab', title='Testbed', title_color='white', collapsible=True,
                         group_color=[0.2, 0.55, 1.0, 0.9])
        spare = TableGroup(id='spare', title='Charging', title_color='white', collapsible=True,
                           group_color=[0.9, 0.7, 0.2, 0.9])
        for group in (lab, spare):
            table.items[group.id] = group
            group._table = table
        rows = [lab.make_row(name='bilbo1', volt=16.4, load=42, armed=True, link=[OK + [0.9], 'ok'], role='lead',
                             ping='Ping'),
                lab.make_row(name='bilbo2', volt=15.9, load=35, armed=True, link=[OK + [0.9], 'ok'], role='follow',
                             ping='Ping'),
                lab.make_row(name='frodo1', volt=11.7, load=10, armed=False, link=[WARN + [0.9], 'weak'],
                             role='idle', ping='Ping'),
                spare.make_row(name='bilbo3', volt=14.1, load=0, armed=False, link=[BAD + [0.9], 'off'],
                               role='idle', ping='Ping')]
        page.add(table, row=1, column=1, width=38, height=13)

        # edits made in the table are requests: Python accepts them (or not) and writes the value back
        def wire(row):
            name = row['name'].value

            def accept(cell_id, label):
                def handler(value, *args, **kwargs):
                    row[cell_id].set(value)
                    say(f'{name} {label}: {value}')

                return handler

            def on_ping(value, *args, **kwargs):
                delay = random.randint(4, 40)
                say(f'Ping {name}: {delay} ms')
                self._callout(f'{name} answered after {delay} ms.')

            row['ping'].callbacks.update_request.register(on_ping)
            row['armed'].callbacks.update_request.register(accept('armed', 'armed'))
            row['role'].callbacks.update_request.register(accept('role', 'role'))
            row['load'].callbacks.update_request.register(accept('load', 'load'))

        for row in rows:
            wire(row)

        page.add(_note('t_note', 'A table with groups that fold and seven kinds of columns.\n'
                                 'Battery, load and link of the rows change from Python once per second. '
                                 'Edits in the browser arrive as requests; this page accepts them all and '
                                 'writes them to the feed.'), row=14, column=1, width=38, height=4)

        def slow(t: float):
            rows[0]['volt'].set(round(16.4 - 0.8 * ((t % 120) / 120), 1))
            rows[1]['load'].set(int(40 + 30 * math.sin(t / 5)))
            rows[3]['volt'].set(round(min(16.8, 14.1 + 0.02 * (t % 135)), 2))
            weak = random.random() < 0.3
            rows[2]['link'].set([(WARN if weak else OK) + [0.9], 'weak' if weak else 'ok'])

        self._tickers.append(slow)

    # === LAYOUT =======================================================================================================
    def _layout(self, position: int):
        page, say = self._page('layout', 'Layout', position, 'Layout events')

        # --- a vertical stack of collapsibles: fold one and the others take its space ----------------------------------
        stack = Stack('l_stack', direction='vertical', gap=6)
        for i, (title, color) in enumerate([('First', BLUE), ('Second', GREEN), ('Third', PURPLE)]):
            inner = Grid(f'l_inner_{i}', rows=2, columns=2, border_width=0)
            for k in range(4):
                button = Button(widget_id=f'l_b_{i}_{k}', text=f'{title} {k + 1}', color=color)
                inner.add(button, row=1 + k // 2, column=1 + k % 2, width=1, height=1)
                button.callbacks.click.register(lambda *a, _t=title, _k=k, **kw: say(f'{_t} {_k + 1}'))
            stack.add(Collapsible(f'l_fold_{i}', title=f'Collapsible: {title}', child=inner), grow=1)
        page.add(stack, row=1, column=1, width=12, height=18)

        # --- tabs holding different kinds of children -----------------------------------------------------------------
        tabs = Tabs('l_tabs')
        split = Stack('l_split', direction='horizontal', gap=6, padding=6)
        split.add(_note('l_split_a', 'Stack, horizontal.\nThis child has a fixed size of 180 px.'), size=180)
        split.add(_note('l_split_b', 'This child grows with weight 1.'), grow=1)
        split.add(_note('l_split_c', 'This one with weight 2: twice as wide.'), grow=2)
        tabs.add(split, title='Stack')
        cells = Grid('l_cells', rows=4, columns=6)
        spans = [(1, 1, 2, 2, BLUE), (1, 3, 4, 1, GREEN), (2, 3, 2, 3, AMBER), (2, 5, 2, 1, PURPLE),
                 (3, 1, 2, 2, RED), (3, 5, 2, 2, GREY)]
        for i, (row, column, width, height, color) in enumerate(spans):
            cells.add(Button(widget_id=f'l_cell_{i}', text=f'{width} x {height}', color=color), row=row,
                      column=column, width=width, height=height)
        tabs.add(cells, title='Grid')
        tabs.add(_note('l_tab_text', 'Tabs can hold any widget or node.\nSelect one from Python with '
                                     'tabs.select(child).'), title='Any widget')
        page.add(tabs, row=1, column=13, width=26, height=9)

        # --- the classes from before the layout nodes -----------------------------------------------------------------
        group = Widget_Group(group_id='l_group', rows=2, columns=4, title='Widget_Group with a title and a colour',
                             show_title=True, border_color=[0.36, 0.61, 0.86])
        for i in range(4):
            group.addWidget(Button(widget_id=f'l_group_b_{i}', text=f'{i + 1}', color=GREY), row=1 + i // 2,
                            column=1 + (i % 2) * 2, width=2, height=1)
        page.add(group, row=10, column=13, width=13, height=6)

        old_tabs = GroupPageWidget(group_id='l_old_tabs', group_bar_style='buttons')
        for letter, color in (('A', BLUE), ('B', PURPLE)):
            old_tab = PagedWidgetGroup(group_id=f'l_old_{letter.lower()}', title=f'Tab {letter}')
            old_tab.addWidget(TextWidget(widget_id=f'l_old_text_{letter.lower()}', font_size=10,
                                         text=f'GroupPageWidget, tab {letter}'), row=1, column=1, width=10, height=3)
            old_tab.addWidget(Button(widget_id=f'l_old_b_{letter.lower()}', text=f'Button {letter}', color=color),
                              row=5, column=1, width=4, height=2)
            old_tabs.addGroup(old_tab)
        page.add(old_tabs, row=10, column=26, width=13, height=6)

        page.add(_note('l_note', 'Top: the layout nodes Stack, Collapsible, Tabs and Grid, nested in each other. '
                                 'Bottom: Widget_Group and GroupPageWidget, the hand-written classes they grew '
                                 'out of, which still work. Alt+G shows the grid cells of the page.'),
                 row=16, column=13, width=26, height=3)

    # === FEEDBACK =====================================================================================================
    def _feedback(self, position: int):
        page, say = self._page('feedback', 'Feedback', position, 'Feedback events')

        callouts = Grid('f_callouts', rows=1, columns=4, border_width=0)
        for i, (name, kind, color) in enumerate([('Info', CalloutType.INFO, BLUE),
                                                 ('Success', CalloutType.SUCCESS, GREEN),
                                                 ('Warning', CalloutType.WARNING, AMBER),
                                                 ('Error', CalloutType.ERROR, RED)]):
            button = Button(widget_id=f'f_callout_{name.lower()}', text=name, color=color)
            callouts.add(button, row=1, column=1 + i, width=1, height=1)
            button.callbacks.click.register(lambda *a, _n=name, _k=kind, **kw: self._callout(
                f'This is a callout of the type {_n.lower()}.', _k))
        page.add(Collapsible('f_callouts_box', title='Callouts', child=callouts), row=1, column=1, width=19, height=4)

        popups = Grid('f_popups', rows=1, columns=2, border_width=0)
        for i, kind in enumerate(['dialog', 'window']):
            button = Button(widget_id=f'f_popup_{kind}', text=f'Open a {kind}', color=BLUE)
            popups.add(button, row=1, column=1 + i, width=1, height=1)
            button.callbacks.click.register(lambda *a, _k=kind, **kw: self._open_popup(_k, say))
        page.add(Collapsible('f_popups_box', title='Popups', child=popups), row=1, column=20, width=19, height=4)

        machine = StateMachineWidget(
            'f_machine',
            states={'idle': ('Idle', [0.5, 0.5, 0.5]), 'armed': ('Armed', [0.8, 0.65, 0.2]),
                    'running': ('Running', [0.2, 0.7, 0.35]), 'done': ('Done', [0.36, 0.61, 0.86])},
            transitions=[('idle', 'armed'), ('armed', 'running'), ('armed', 'idle'), ('running', 'done'),
                         ('running', 'idle'), ('done', 'idle')],
            tooltip='Click a state you can reach from the current one.\nRunning ends by itself after eight seconds.')
        page.add(machine, row=5, column=1, width=19, height=6)
        timeline = Timeline('f_timeline', title='Timeline of the state machine', window=60)
        page.add(timeline, row=11, column=1, width=19, height=5)
        log = LogViewer('f_log', title='LogViewer')
        page.add(log, row=5, column=20, width=19, height=11)
        log.add('Level buttons filter by severity, the field searches the text.', level='debug', source='hint')
        colors = {'armed': [0.8, 0.65, 0.2], 'running': [0.2, 0.7, 0.35], 'done': [0.36, 0.61, 0.86]}
        running_since = [0.0]

        def go_to(new_state: str):
            machine.set_state(new_state)
            if new_state == 'idle':
                timeline.end_phase()
            else:
                timeline.start_phase(new_state.capitalize(), color=colors[new_state])
            running_since[0] = time.time() if new_state == 'running' else 0.0
            log.add(f'State: {new_state}', level='info', source='machine')

        def on_state(widget, mode_id, *args, **kwargs):  # the widget passes these by name
            if machine.can_go_to(mode_id):
                go_to(mode_id)
            else:
                log.add(f'No transition from {machine.state} to {mode_id}', level='warning', source='machine')

        machine.callbacks.mode_clicked.register(on_state)

        def slow(t: float):
            if running_since[0] and time.time() - running_since[0] > 8:
                go_to('done')
            if int(t) % 7 == 0:
                level = random.choice(['debug', 'info', 'info', 'warning', 'error'])
                log.add(f'A {level} message from Python', level=level, source='demo')

        self._tickers.append(slow)
        page.add(_note('f_note', 'Callouts and popups talk to the person; the state machine, timeline and log '
                                 'viewer show what the program is doing. The log viewer can also follow the '
                                 'Logger objects of the framework.'), row=16, column=1, width=38, height=3)

    def _open_popup(self, kind: str, say):
        popup = Popup(popup_id=f'{kind}_popup', type=kind, title=f'A {kind} popup', closeable=True, size=[460, 300],
                      grid=[5, 5])
        popup.group.addWidget(TextWidget(widget_id=f'{kind}_text', font_size=11, horizontal_alignment='left',
                                         vertical_alignment='top',
                                         text=f'This is a popup of the type "{kind}".\n'
                                              + ('It opens in its own browser window.' if kind == 'window'
                                                 else 'It floats above the page; drag it by its title.')
                                              + '\nIt has its own grid and can hold any widget.'),
                              row=1, column=1, width=5, height=3)
        close = Button(widget_id=f'{kind}_close', text='Close', color=GREY)
        popup.group.addWidget(close, row=5, column=4, width=2, height=1)
        close.callbacks.click.register(lambda *a, **kw: popup.close())
        self.app.openPopup(popup)
        say(f'Opened a {kind}')

    # === MEDIA ========================================================================================================
    def _media(self, position: int):
        page, say = self._page('media', 'Media', position, 'Media events')

        cat = ImageWidget(widget_id='m_cat', fit='contain', title='ImageWidget: from a file', parse_local_image=True,
                          image=os.path.join(os.path.dirname(__file__), 'assets', 'cat.png'))
        page.add(cat, row=1, column=1, width=14, height=13)
        generated = UpdatableImageWidget(widget_id='m_generated', fit='contain')
        page.add(generated, row=1, column=15, width=14, height=13)
        speed = SliderWidget(widget_id='m_speed', title='Colour speed', min_value=0, max_value=10, increment=1,
                             value=3, color=[0.5, 0.3, 0.6], continuousUpdates=True)
        page.add(speed, row=1, column=29, width=10, height=2)
        page.add(_note('m_note', 'Left: an image read from a file.\n\nMiddle: an UpdatableImageWidget. Python '
                                 'renders a new picture every second and sends it; the slider changes how fast '
                                 'the colours move.\n\nCamera and video widgets work the same way with a live '
                                 'stream; they need a camera, so they are not on this page.'),
                 row=4, column=29, width=10, height=10)
        phase = [0.0]

        def slow(t: float):
            phase[0] += float(speed.value or 0) / 10
            generated.updateImage(_make_gradient_data_uri(96, 72, phase[0]))

        self._tickers.append(slow)

    # === UPDATE =======================================================================================================
    def start(self):
        """After the GUI has started."""
        self._clock.set(0)
        self._clock.start()
        for function in self._after_start:
            function()

    def tick(self, count: int):
        """Called once per simulation step (50 Hz)."""
        t = time.time() - self._started
        if count % 5 == 0:
            for function in self._fast:
                function(t)
        if count % 50 == 0:
            for function in self._tickers:
                function(t)
