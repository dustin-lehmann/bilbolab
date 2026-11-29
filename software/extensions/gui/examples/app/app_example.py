"""
App example
===========

The mobile app: folders of pages on a small grid, meant for a phone or tablet next to the robot.

  Home      folders for a robot, for controls and for displays
  Robot     mode, start/stop, speed and a battery; a second page with a joystick
  Controls  sliders, a dial, a select and a checkbox
  Displays  numbers, status and indicators that change by themselves
  Commands  the terminal button opens the commands of a CLI as a list to tap; a command with arguments gets a form.
            The same CLI object works in the desktop GUI: gui.cli_terminal.setCLI(cli)

Run from the `software/` directory:
    python -m extensions.gui.examples.app.app_example

Then open http://<host>:8400/app on the phone (same network), or in a desktop browser.
"""

import math
import time

from core.utils.network.network import getHostIP
from extensions.gui.src.app import App, Folder, FolderPage
from extensions.gui.src.lib.objects.layout import Grid, Stack, Tabs
from extensions.gui.src.lib.objects.python.buttons import Button, ConfirmButton, MultiStateButton
from extensions.gui.src.lib.objects.python.checkbox import CheckboxWidget
from extensions.gui.src.lib.objects.python.dial import RotaryDialWidget
from extensions.gui.src.lib.objects.python.indicators import (BatteryIndicatorWidget, CircleIndicator,
                                                              ProgressIndicator)
from extensions.gui.src.lib.objects.python.joystick import JoystickWidget
from extensions.gui.src.lib.objects.python.number import DigitalNumberWidget, SparklineNumber
from extensions.gui.src.lib.objects.python.select import MultiSelectWidget
from extensions.gui.src.lib.objects.python.sliders import SliderWidget
from extensions.gui.src.lib.objects.python.text import StatusWidget, StatusWidgetElement, TextWidget
from extensions.tools.cli.cli import CLI, CommandSet, Command, CommandArgument

GREEN = [0.15, 0.45, 0.2]
RED = [0.5, 0.15, 0.15]
BLUE = [0.2, 0.35, 0.55]
AMBER = [0.5, 0.42, 0.1]
GREY = [0.27, 0.28, 0.32]


def main():
    app = App(app_id='app', host=getHostIP(), run_js_app=True)

    # === Robot ========================================================================================================
    robot = Folder('robot', name='Robot 1', color=BLUE)
    app.addFolder(robot, row=1, column=1)
    state = {'mode': 'OFF', 'speed': 40.0}
    actual = [0.0]  # current speed of the simulated robot

    mode = MultiStateButton(id='mode', states=['OFF', 'BALANCING', 'VELOCITY'], title='Mode',
                            color=[RED, GREEN, BLUE])
    start = Button(widget_id='start', text='Start', color=GREEN)
    stop = Button(widget_id='stop', text='Stop', color=RED)
    speed = SliderWidget(widget_id='speed', title='Speed', min_value=0, max_value=100, increment=1, value=40,
                         color=[0.3, 0.5, 0.7], continuousUpdates=True)
    battery = BatteryIndicatorWidget(widget_id='battery', value=0.8, voltage=16.2, show='percentage')
    n_speed = DigitalNumberWidget(widget_id='n_speed', title='Speed', value=0, min_value=0, max_value=9,
                                  increment=0.01, unit='m/s', show_unused_digits=False)
    robot.addObject(mode, row=1, column=1, width=2, height=1)
    robot.addObject(start, row=1, column=3, width=1, height=1)
    robot.addObject(stop, row=1, column=4, width=1, height=1)
    robot.addObject(n_speed, row=1, column=5, width=2, height=1)
    robot.addObject(speed, row=2, column=1, width=4, height=1)
    robot.addObject(battery, row=2, column=5, width=2, height=1)

    def set_mode(new_mode: str):
        state['mode'] = new_mode
        mode.updateConfig(state=new_mode)
        app.print(f'Mode: {new_mode}', color=[0.6, 0.85, 0.65])

    def on_mode(button, *args, **kwargs):
        states = button.states
        set_mode(states[(states.index(state['mode']) + 1) % len(states)])

    mode.callbacks.click.register(on_mode)
    start.callbacks.click.register(lambda *a, **kw: set_mode('VELOCITY'))
    stop.callbacks.click.register(lambda *a, **kw: set_mode('OFF'))
    speed.callbacks.value_changed.register(lambda value, *a, **kw: state.update(speed=float(value)))

    drive_page = FolderPage('drive', name='Drive', rows=2, columns=6)
    robot.addPage(drive_page)
    stick = JoystickWidget('stick', title='Drive', show_values=True)
    drive_page.addObject(stick, row=1, column=1, width=2, height=2)
    drive_page.addObject(TextWidget(widget_id='drive_text', font_size=10,
                                    text='A second page of the folder.\nSwipe or use the dots to change pages.'),
                         row=1, column=3, width=4, height=1)
    heading = RotaryDialWidget(widget_id='heading', min_value=-90, max_value=90, increment=5, value=0,
                               continuousUpdates=True, dialColor=[0.4, 0.7, 0.9], dialWidth=6, title='Heading')
    drive_page.addObject(heading, row=2, column=3, width=2, height=1)
    stick.callbacks.position_changed.register(
        lambda x, y, *a, **kw: app.print(f'Joystick {x:+.2f} {y:+.2f}') if abs(x) + abs(y) > 0.9 else None)

    # === Controls =====================================================================================================
    controls = Folder('controls', color=AMBER)
    app.addFolder(controls, row=1, column=2)
    gain = SliderWidget(widget_id='gain', title='Gain', min_value=0, max_value=10, increment=0.1, value=2.5,
                        color=[0.5, 0.3, 0.6], continuousUpdates=True)
    dial = RotaryDialWidget(widget_id='dial', min_value=0, max_value=100, increment=1, value=35,
                            continuousUpdates=True, dialColor=[0.95, 0.6, 0.25], dialWidth=6, title='Dial')
    profile = MultiSelectWidget(widget_id='profile', title='Profile:', title_position='left', value='normal',
                                options={'normal': {'label': 'Normal', 'color': [0.3, 0.3, 0.4]},
                                         'sport': {'label': 'Sport', 'color': [0.6, 0.3, 0.1]},
                                         'eco': {'label': 'Eco', 'color': [0.1, 0.5, 0.2]}})
    limiter = CheckboxWidget(widget_id='limiter', title='Limiter:', title_position='left', value=True)
    controls.addObject(gain, row=1, column=1, width=4, height=1)
    controls.addObject(dial, row=1, column=5, width=2, height=2)
    controls.addObject(profile, row=2, column=1, width=2, height=1)
    controls.addObject(limiter, row=2, column=3, width=2, height=1)
    gain.callbacks.value_changed.register(lambda value, *a, **kw: app.print(f'Gain: {value}'))
    profile.callbacks.selection_changed.register(lambda value, *a, **kw: app.print(f'Profile: {value}'))
    limiter.callbacks.changed.register(lambda value, *a, **kw: app.print(f'Limiter: {value}'))

    # === Displays, with a folder inside =================================================================================
    displays = Folder('displays', color=GREEN)
    app.addFolder(displays, row=1, column=3)
    n_heading = DigitalNumberWidget(widget_id='n_heading', title='Heading', value=0, min_value=-180, max_value=180,
                                    increment=0.1, unit='deg')
    n_temp = DigitalNumberWidget(widget_id='n_temp', title='Motor', value=0, min_value=0, max_value=100,
                                 increment=1, unit='°C', show_unused_digits=False,
                                 color_ranges=[{'min': 60, 'max': 80, 'color': [0.95, 0.75, 0.3]},
                                               {'min': 80, 'max': 100, 'color': [0.95, 0.4, 0.3]}])
    status = StatusWidget(widget_id='status', elements={
        'imu': StatusWidgetElement(label='IMU', color=[0.1, 0.7, 0.2], status='OK'),
        'tracking': StatusWidgetElement(label='Tracking', color=[0.8, 0.7, 0.1], status='Searching'),
    })
    led = CircleIndicator(widget_id='led', color=[0.2, 0.85, 0.3], size=55, blinking=True, blinking_frequency=1.0)
    lap = ProgressIndicator(widget_id='lap', value=0.0, title='Lap', label='0%', type='linear',
                            direction='horizontal', track_fill_color=[0.3, 0.6, 0.9, 0.8])
    displays.addObject(n_heading, row=1, column=1, width=2, height=1)
    displays.addObject(n_temp, row=1, column=3, width=2, height=1)
    displays.addObject(status, row=1, column=5, width=2, height=1)
    displays.addObject(lap, row=2, column=1, width=3, height=1)
    displays.addObject(led, row=2, column=4, width=1, height=1)
    more = Folder('more', color=GREY)
    displays.addFolder(more, page=0, row=2, column=6)
    more.addObject(TextWidget(widget_id='more_text', font_size=11, text='A folder inside a folder.\nBack is the arrow below.'),
                   row=1, column=1, width=4, height=1)

    # --- a page built from layout nodes: tabs with a stack and a grid inside -------------------------------------------
    nodes_page = FolderPage('nodes', name='Layout nodes', rows=2, columns=6)
    displays.addPage(nodes_page)
    tabs = Tabs('app_tabs')
    trend = Stack('trend', direction='horizontal', gap=6, padding=6)
    spark = SparklineNumber(widget_id='spark', title='Heading', min_value=-180, max_value=180, increment=0.1,
                            unit='deg', show_unused_digits=False)
    trend.add(spark, grow=1)
    trend.add(TextWidget(widget_id='trend_text', font_size=10,
                         text='Tabs, Stack and Grid work in the app\nas they do on the desktop.'), grow=1)
    tabs.add(trend, title='Trend')
    keys = Grid('keys', rows=2, columns=4, border_width=0)
    for i in range(8):
        key = Button(widget_id=f'key_{i}', text=str(i + 1), color=GREY)
        keys.add(key, row=1 + i // 4, column=1 + i % 4, width=1, height=1)
        key.callbacks.click.register(lambda *a, _n=i + 1, **kw: app.print(f'Key {_n}'))
    tabs.add(keys, title='Keys')
    nodes_page.add(tabs, row=1, column=1, width=4, height=2)
    reset = ConfirmButton(widget_id='reset', text='Reset', color=RED, confirm_text='Tap again')
    nodes_page.add(reset, row=1, column=5, width=2, height=1)
    reset.callbacks.click.register(lambda *a, **kw: app.print('Reset confirmed', color=[0.95, 0.7, 0.3]))

    # === Home: a few direct buttons next to the folders ================================================================
    hello = Button(widget_id='hello', text='Say hello', color=GREY)
    app.root_folder.addObject(hello, row=2, column=1, width=2, height=1)
    hello.callbacks.click.register(lambda *a, **kw: app.print('Hello from Python', color=[0.6, 0.85, 0.65]))

    # === Commands: one CLI, usable by tapping in the app and by typing in the desktop GUI ==============================
    root = CommandSet(name='root', description='Commands of the app example')

    def cmd_status():
        return f"mode {state['mode']}, speed {state['speed']:.0f} %, {actual[0]:.2f} m/s"

    def cmd_speed(value: float):
        value = max(0.0, min(100.0, float(value)))
        speed.value = value
        state['speed'] = value
        return f'Speed set to {value:.0f} %'

    def cmd_mode(name: str):
        name = name.upper()
        if name not in mode.states:
            raise ValueError(f"mode must be one of {', '.join(mode.states)}")
        set_mode(name)
        return f'Mode {name}'

    def cmd_goto(x: float, y: float, speed: float = 0.5, slow: bool = False):
        return f"Driving to ({x:.2f}, {y:.2f}) at {speed * (0.5 if slow else 1.0):.2f} m/s"

    def cmd_wait(seconds: int = 3):
        time.sleep(max(0, int(seconds)))
        return f'Waited {int(seconds)} s'

    def cmd_led(color: list):
        led.updateConfig(color=[max(0.0, min(1.0, float(c))) for c in color])
        return f'LED colour {color}'

    root.addCommand(Command(name='status', function=cmd_status, description='Mode and speed of the robot'))
    root.addCommand(Command(name='stop', function=lambda: cmd_mode('OFF'), description='Switch the robot off'))
    robot_set = CommandSet(name='robot', description='Mode and speed')
    robot_set.addCommand(Command(name='speed', function=cmd_speed, description='Set the speed', arguments=[
        CommandArgument(name='value', type=float, short_name='v', description='Speed in percent, 0 to 100')]))
    robot_set.addCommand(Command(name='mode', function=cmd_mode, description='Set the mode', arguments=[
        CommandArgument(name='name', type=str, short_name='n', description='off, balancing or velocity')]))
    root.addChild(robot_set)
    mission_set = CommandSet(name='mission', description='Where to drive')
    mission_set.addCommand(Command(name='goto', function=cmd_goto, description='Drive to a point', arguments=[
        CommandArgument(name='x', type=float, short_name='x', description='x in metres'),
        CommandArgument(name='y', type=float, short_name='y', description='y in metres'),
        CommandArgument(name='speed', type=float, short_name='s', optional=True, default=0.5,
                        description='Speed in m/s'),
        CommandArgument(name='slow', type=bool, is_flag=True, optional=True, default=False, short_name='w',
                        description='Half speed')]))
    mission_set.addCommand(Command(name='wait', function=cmd_wait, description='Wait, to try a slow command',
                                   arguments=[CommandArgument(name='seconds', type=int, short_name='t',
                                                              optional=True, default=3, description='Seconds')]))
    tools_set = CommandSet(name='tools', description='A set inside a set')
    tools_set.addCommand(Command(name='led', function=cmd_led, description='Colour of the LED on the Displays page',
                                 arguments=[CommandArgument(name='color', type=float, array_size=3,
                                                            short_name='c',
                                                            description='Red, green, blue, each 0 to 1')]))
    mission_set.addChild(tools_set)
    root.addChild(mission_set)
    app.setCLI(CLI(id='app_cli', root=root))

    app.start()
    print(f'App at http://{getHostIP()}:8400/app')

    t0 = time.time()
    while True:
        t = time.time() - t0
        target = state['speed'] / 100.0 if state['mode'] == 'VELOCITY' else 0.0
        actual[0] += (target - actual[0]) * 0.1
        n_speed.value = round(actual[0], 2)
        n_heading.value = round(180 * math.sin(t / 5), 1)
        spark.value = round(180 * math.sin(t / 5), 1)
        n_temp.value = round(55 + 40 * math.sin(t / 6))
        fraction = (t % 12) / 12
        lap.value = fraction
        lap.updateConfig(label=f'{int(fraction * 100)}%')
        battery.updateConfig(value=1.0 - (t % 120) / 120, voltage=round(16.8 - 2.4 * (t % 120) / 120, 1))
        searching = int(t) % 10 < 5
        if status.elements['tracking'].status != ('Searching' if searching else 'Locked'):
            status.elements['tracking'].status = 'Searching' if searching else 'Locked'
            status.elements['tracking'].color = [0.8, 0.7, 0.1] if searching else [0.1, 0.7, 0.2]
            status.updateConfig()
        time.sleep(0.1)


if __name__ == '__main__':
    main()
