"""
Showcase
========

One page that looks like a small robot cockpit and uses most of the GUI at once:

  layout    Stack, Collapsible, Tabs and Grid nodes, nested in each other
  inputs    sliders, classic slider, rotary dial, select, checkbox, text and number input, buttons,
            multi-state button
  display   digital numbers, status list, battery, progress, circle and loading indicators, text
  rich      realtime plot, map with moving agents, table
  feedback  callouts
  terminal  command sets and commands that drive the same widgets (try the folder button in the terminal)

Everything is simulated: a "robot" drives a circle whose speed follows the Speed slider while the mode is RUNNING.

Run from the `software/` directory:
    python -m extensions.gui.examples.showcase.showcase_example
"""

import functools
import math
import random
import time

from core.utils.network.network import getHostIP
from extensions.gui.src.gui import GUI, Category, Page
from extensions.gui.src.lib.map.map import MapWidget
from extensions.gui.src.lib.map.map_objects import Point, Circle, Agent, VisionAgent, Line, MapObjectGroup
from extensions.gui.src.lib.objects.layout import Grid, Stack, Tabs, Collapsible
from extensions.gui.src.lib.objects.python.buttons import Button, MultiStateButton
from extensions.gui.src.lib.objects.python.callout import Callout, CalloutType
from extensions.gui.src.lib.objects.python.checkbox import CheckboxWidget
from extensions.gui.src.lib.objects.python.dial import RotaryDialWidget
from extensions.gui.src.lib.objects.python.indicators import (CircleIndicator, LoadingIndicator, ProgressIndicator,
                                                              BatteryIndicatorWidget)
from extensions.gui.src.lib.objects.python.number import DigitalNumberWidget
from extensions.gui.src.lib.objects.python.select import MultiSelectWidget
from extensions.gui.src.lib.objects.python.sliders import SliderWidget, ClassicSliderWidget
from extensions.gui.src.lib.objects.python.table import (Table, TableGroup, TextColumn, NumberColumn, SliderColumn,
                                                         CheckboxColumn, IndicatorColumn, SelectColumn, ButtonColumn)
from extensions.gui.src.lib.objects.python.text import TextWidget, StatusWidget, StatusWidgetElement
from extensions.gui.src.lib.objects.python.text_input import InputWidget
from extensions.gui.src.lib.plot.realtime.rt_plot import RT_Plot_Widget
from extensions.tools.cli.cli import CLI, CommandSet, Command, CommandArgument

GREEN = [0.15, 0.45, 0.2]
RED = [0.5, 0.15, 0.15]
BLUE = [0.2, 0.35, 0.55]
AMBER = [0.5, 0.42, 0.1]
OK = [0.1, 0.7, 0.2]
WARN = [0.8, 0.7, 0.1]
BAD = [0.9, 0.15, 0.15]

# Explanations shown when the mouse rests on a widget, or at once on a right-click
TIPS = {
    'speed': 'Target speed in percent of the top speed (1 m/s).\nOnly takes effect while the mode is RUNNING.',
    'gain': 'How quickly the speed follows the target.\nHigher values react faster.',
    'damping': 'Demo slider. Changes are written to the log.',
    'profile': 'Driving profile. Shown in the System list.',
    'limiter': 'When on, the speed is capped at 0.8 m/s,\nwhatever the Speed slider says.',
    'mode': 'Controller mode. Click to step through\nIDLE, RUNNING and PAUSED.',
    'start': 'Switch the controller to RUNNING.',
    'stop': 'Switch the controller back to IDLE.',
    'offset': 'Turns the heading of the robot away from the\ndriving direction, in degrees (-90 to 90).',
    'radius': 'Radius of the track in metres.\nAllowed: 0.3 to 1.4. Other values are rejected,\n'
              'so the track stays inside the map.',
    'note': 'Free text. Press Enter to write it to the log.',
    'battery': 'Simulated battery. Drains faster at higher speed.',
    'lap': 'Progress of the current lap around the track.',
    'status': 'State of the simulated subsystems.',
    'n_speed': 'Current speed of the robot.',
    'n_heading': 'Heading of the robot, -180 to 180 degrees.',
    'n_rate': 'Yaw rate: speed divided by the track radius.',
    'n_voltage': 'Battery voltage. Turns red below 15.2 V.',
}


def main():
    host = getHostIP()
    app = GUI(id='gui', host=host, run_js=True)

    category = Category(id='showcase', name='Showcase', icon='S')
    app.addCategory(category)
    page = Page(id='cockpit', name='Cockpit')
    category.addPage(page, position=1)

    state = {'mode': 'IDLE', 'speed': 40.0, 'gain': 2.5, 'log': []}

    # =================================================================================================================
    # LEFT: controls in a vertical stack
    # =================================================================================================================
    left = Stack('left', direction='vertical', gap=6)
    page.add(left, row=1, column=1, width=12, height=18)

    # --- Drive: sliders, select, checkbox -----------------------------------------------------------------------------
    drive = Grid('drive', rows=7, columns=10, border_width=0)
    speed = SliderWidget(widget_id='speed', tooltip=TIPS['speed'],
                         title='Speed', min_value=0, max_value=100, increment=1, value=40,
                         color=[0.3, 0.5, 0.7], continuousUpdates=True)
    gain = SliderWidget(widget_id='gain', tooltip=TIPS['gain'],
                        title='Gain', min_value=0, max_value=10, increment=0.1, value=2.5,
                        color=[0.5, 0.3, 0.6], continuousUpdates=True)
    damping = ClassicSliderWidget(widget_id='damping', tooltip=TIPS['damping'],
                                  value=30, increment=5, title='Damping:', title_position='left',
                                  valuePosition='right')
    profile = MultiSelectWidget(widget_id='profile', tooltip=TIPS['profile'],
                                title='Profile:', title_position='left', value='normal',
                                options={'normal': {'label': 'Normal', 'color': [0.3, 0.3, 0.4]},
                                         'sport': {'label': 'Sport', 'color': [0.6, 0.3, 0.1]},
                                         'eco': {'label': 'Eco', 'color': [0.1, 0.5, 0.2]}})
    limiter = CheckboxWidget(widget_id='limiter', tooltip=TIPS['limiter'],
                             title='Speed limiter:', title_position='left', value=True)
    drive.add(speed, row=1, column=1, width=10, height=2)
    drive.add(gain, row=3, column=1, width=10, height=2)
    drive.add(damping, row=5, column=1, width=10, height=1)
    drive.add(profile, row=6, column=1, width=10, height=1)
    drive.add(limiter, row=7, column=1, width=10, height=1)
    left.add(Collapsible('drive_box', title='Drive', child=drive), size=225)

    # --- Mode and actions: takes the space that is left ---------------------------------------------------------------
    actions = Grid('actions', rows=4, columns=6)
    mode = MultiStateButton(id='mode', tooltip=TIPS['mode'], states=['IDLE', 'RUNNING', 'PAUSED'], title='Mode',
                            color=[AMBER, GREEN, BLUE])
    start = Button(widget_id='start', tooltip=TIPS['start'], text='Start', color=GREEN)
    stop = Button(widget_id='stop', tooltip=TIPS['stop'], text='Stop', color=RED)
    heading_dial = RotaryDialWidget(widget_id='heading_offset', tooltip=TIPS['offset'],
                                    min_value=-90, max_value=90, increment=5, value=0,
                                    continuousUpdates=True, dialColor=[0.4, 0.7, 0.9], dialWidth=6, title='Offset')
    radius_input = InputWidget(widget_id='radius', tooltip=TIPS['radius'],
                               title='Radius 0.3–1.4 m:', title_position='left', datatype='float',
                               value=1.0, validator=lambda x: 0.3 <= x <= 1.4, inputFieldWidth='60px',
                               inputFieldPosition='right')
    note_input = InputWidget(widget_id='note', tooltip=TIPS['note'],
                             title='Note:', title_position='left', inputFieldWidth='110px',
                             inputFieldPosition='right')
    actions.add(mode, row=1, column=1, width=3, height=2)
    actions.add(start, row=1, column=4, width=3, height=1)
    actions.add(stop, row=2, column=4, width=3, height=1)
    actions.add(heading_dial, row=3, column=1, width=2, height=2)
    actions.add(radius_input, row=3, column=3, width=4, height=1)
    actions.add(note_input, row=4, column=3, width=4, height=1)
    left.add(actions, grow=1)

    # =================================================================================================================
    # CENTER: tabs with telemetry, map and table
    # =================================================================================================================
    tabs = Tabs('views')
    page.add(tabs, row=1, column=13, width=26, height=18)

    # --- Telemetry: numbers on top, plot below ------------------------------------------------------------------------
    telemetry = Stack('telemetry', direction='vertical', gap=6, padding=6)
    numbers = Grid('numbers', rows=1, columns=4, border_width=0)
    n_speed = DigitalNumberWidget(widget_id='n_speed', tooltip=TIPS['n_speed'],
                                  title='Speed', value=0, min_value=0, max_value=9,
                                  increment=0.01, unit='m/s', show_unused_digits=False)
    n_heading = DigitalNumberWidget(widget_id='n_heading', tooltip=TIPS['n_heading'],
                                    title='Heading', value=0, min_value=-180, max_value=180,
                                    increment=0.1, unit='deg')
    n_rate = DigitalNumberWidget(widget_id='n_rate', tooltip=TIPS['n_rate'],
                                 title='Yaw rate', value=0, min_value=-9, max_value=9,
                                 increment=0.01, unit='rad/s', show_unused_digits=False)
    n_voltage = DigitalNumberWidget(widget_id='n_voltage', tooltip=TIPS['n_voltage'],
                                    title='Battery', value=16.4, min_value=0, max_value=20,
                                    increment=0.1, unit='V', show_unused_digits=False,
                                    color_ranges=[{'min': 0, 'max': 15.2, 'color': [0.95, 0.4, 0.3]}])
    for i, widget in enumerate([n_speed, n_heading, n_rate, n_voltage]):
        numbers.add(widget, row=1, column=1 + i, width=1, height=1)
    telemetry.add(numbers, size=74)

    plot = RT_Plot_Widget(widget_id='plot', plot_config={
        'title': 'Motion', 'x_axis_config': {'window_time': 20, 'pre_delay': 0.15}, 'buffer_size': 600})
    plot.plot.add_y_axis('speed', config={'label': 'Speed [m/s]', 'side': 'left', 'precision': 2, 'min': 0,
                                           'max': 1.2, 'color': [0.7, 0.7, 0.7, 1]})
    plot.plot.add_y_axis('rate', config={'label': 'Yaw rate [rad/s]', 'side': 'right', 'precision': 2, 'min': 0,
                                          'max': 1.5, 'color': [0.7, 0.7, 0.7, 1], 'grid': False})
    ts_speed = plot.plot.add_timeseries('ts_speed', config={'y_axis': 'speed', 'name': 'speed',
                                                            'color': [0.3, 0.65, 0.95, 1], 'width': 2})
    ts_target = plot.plot.add_timeseries('ts_target', config={'y_axis': 'speed', 'name': 'target',
                                                              'color': [0.8, 0.8, 0.8, 0.7], 'width': 1,
                                                              'line_dash': [6, 4]})
    ts_rate = plot.plot.add_timeseries('ts_rate', config={'y_axis': 'rate', 'name': 'yaw rate',
                                                          'color': [0.95, 0.6, 0.25, 1], 'width': 2})
    telemetry.add(plot, grow=1)
    tabs.add(telemetry, title='Telemetry')

    # --- Map ----------------------------------------------------------------------------------------------------------
    map_widget = MapWidget(widget_id='map', limits={'x': [-2, 2], 'y': [-2, 2]}, origin=[0, 0], tiles=True,
                           tile_size=0.5, show_grid=True, major_grid_size=1, minor_grid_size=0.5,
                           initial_display_center=[0, 0], initial_display_zoom=0.85)
    the_map = map_widget.map
    track = Circle('track', x=0, y=0, radius=1.0, color=[0.3, 0.6, 0.9, 1], border_color=[0.3, 0.6, 0.9, 1],
                   border_width=2, opacity=0.15, name='Track')
    the_map.addObject(track)
    the_map.addObject(Point('home', x=0, y=0, color=[1, 1, 1, 0.7], size=0.04, name='Home'))
    gates = MapObjectGroup('gates', name='Gates')
    the_map.addGroup(gates)
    for i in range(4):
        gates.addObject(Point(f'gate{i}', x=math.cos(i * math.pi / 2), y=math.sin(i * math.pi / 2),
                              color=[1, 0.8, 0, 0.9], size=0.04, shape='diamond', name=f'G{i + 1}', border_width=0))
    robot = VisionAgent('robot', x=1, y=0, psi=math.pi / 2, color=[0, 0.7, 0.9, 1], size=0.08, name='BILBO',
                        fov=math.pi / 3, vision_radius=0.6)
    follower = Agent('follower', x=-1, y=0, psi=-math.pi / 2, color=[0.9, 0.4, 0.1, 1], size=0.06, name='Follower')
    the_map.addObject(robot)
    the_map.addObject(follower)
    the_map.addObject(Line('tether', start=robot, end=follower, color=[1, 1, 1, 0.25], width=1, style='dotted',
                           show_name=False))
    tabs.add(map_widget, title='Map')

    # --- Table --------------------------------------------------------------------------------------------------------
    table = Table(widget_id='fleet')
    table.add_column(TextColumn(id='name', title='Robot', width=0.24, font_align='left'))
    table.add_column(NumberColumn(id='volt', title='Battery [V]', increment=0.1, width=0.14, align='right'))
    table.add_column(SliderColumn(id='load', title='Load', min_value=0, max_value=100, increment=1, width=0.20))
    table.add_column(CheckboxColumn(id='armed', title='Armed', width=0.10))
    table.add_column(IndicatorColumn(id='link', title='Link', width=0.10))
    table.add_column(SelectColumn(id='role', title='Role', width=0.12,
                                  options={'lead': 'Lead', 'follow': 'Follow', 'idle': 'Idle'}))
    table.add_column(ButtonColumn(id='ping', title='', width=0.10))
    lab = TableGroup(id='lab', title='Testbed', title_color='white', collapsible=True,
                     group_color=[0.2, 0.55, 1.0, 0.9])
    spare = TableGroup(id='spare', title='Charging', title_color='white', collapsible=True,
                       group_color=[0.9, 0.7, 0.2, 0.9])
    for group in (lab, spare):
        table.items[group.id] = group
        group._table = table
    row_bilbo1 = lab.make_row(name='bilbo1', volt=16.4, load=42, armed=True, link=[OK + [0.9], 'ok'], role='lead', ping='Ping')
    row_bilbo2 = lab.make_row(name='bilbo2', volt=15.9, load=35, armed=True, link=[OK + [0.9], 'ok'], role='follow', ping='Ping')
    row_frodo1 = lab.make_row(name='frodo1', volt=11.7, load=10, armed=False, link=[WARN + [0.9], 'weak'], role='idle',
                 ping='Ping')
    row_bilbo3 = spare.make_row(name='bilbo3', volt=14.1, load=0, armed=False, link=[BAD + [0.9], 'off'], role='idle',
                   ping='Ping')
    tabs.add(table, title='Fleet')

    # =================================================================================================================
    # RIGHT: notifications and a log
    # =================================================================================================================
    right = Stack('right', direction='vertical', gap=6)
    page.add(right, row=1, column=39, width=12, height=18)

    notify = Grid('notify', rows=2, columns=3, border_width=0)
    for i, (name, kind, color) in enumerate([('Info', CalloutType.INFO, BLUE), ('Warning', CalloutType.WARNING, AMBER),
                                             ('Error', CalloutType.ERROR, RED)]):
        button = Button(widget_id=f'callout_{name.lower()}', text=name, color=color)
        notify.add(button, row=1, column=1 + i, width=1, height=1)
        button.callbacks.click.register(lambda *a, n=name, k=kind, **kw: app.callout_handler.add(
            Callout(content=f'This is a callout of the type {n.lower()}.', callout_type=k, timeout=4)))
    goto_map = Button(widget_id='goto_map', text='Show the map', color=[0.25, 0.25, 0.3])
    notify.add(goto_map, row=2, column=1, width=3, height=1)
    goto_map.callbacks.click.register(lambda *a, **kw: tabs.select(map_widget))
    right.add(Collapsible('notify_box', title='Notifications', child=notify), size=105)

    # --- System: status list, battery, indicators ---------------------------------------------------------------------
    system = Grid('system', rows=6, columns=10, border_width=0)
    status = StatusWidget(widget_id='status', tooltip=TIPS['status'], elements={
        'controller': StatusWidgetElement(label='Controller', color=WARN, status='Idle'),
        'imu': StatusWidgetElement(label='IMU', color=OK, status='OK'),
        'tracking': StatusWidgetElement(label='Tracking', color=OK, status='Locked'),
        'profile': StatusWidgetElement(label='Profile', color=[0.5, 0.5, 0.5], status='Normal'),
    })
    battery = BatteryIndicatorWidget(widget_id='battery', tooltip=TIPS['battery'],
                                     value=0.86, voltage=16.4, show='percentage')
    heartbeat = CircleIndicator(widget_id='heartbeat', color=[0.2, 0.85, 0.3], size=55, blinking=True,
                                blinking_frequency=1.0)
    spinner = LoadingIndicator(widget_id='spinner', color=[0.5, 0.7, 0.9], speed=1.0, spinning=False)
    lap = ProgressIndicator(widget_id='lap', tooltip=TIPS['lap'], value=0.0, title='Lap', label='0%', type='linear',
                            direction='horizontal', track_fill_color=[0.3, 0.6, 0.9, 0.8])
    system.add(status, row=1, column=1, width=7, height=4)
    system.add(battery, row=1, column=8, width=3, height=2)
    system.add(heartbeat, row=3, column=8, width=1, height=2)
    system.add(spinner, row=3, column=9, width=2, height=2)
    system.add(lap, row=5, column=1, width=10, height=2)
    right.add(Collapsible('system_box', title='System', child=system), size=200)

    hint = TextWidget(widget_id='hint', font_size=10, horizontal_alignment='left', vertical_alignment='top',
                      text_color=[0.7, 0.75, 0.8],
                      text='Press Start, then move the Speed slider.\nThe robot on the Map tab follows.\n'
                           'Click a section header to fold it.\nAlt+G shows the grid cells.\n'
                           'Rest the mouse on a widget, or right-click it, for an explanation.\n'
                           'Add ?theme=legacy to the address for the original look.\n'
                           'The folder button in the terminal lists all commands.')
    right.add(Collapsible('hint_box', title='Try this', child=hint), size=112)

    log_text = TextWidget(widget_id='log', text='Log\n(events appear here)', font_size=10, horizontal_alignment='left',
                          vertical_alignment='top', text_color=[0.6, 0.85, 0.65])
    right.add(log_text, grow=1)

    # =================================================================================================================
    # Behaviour
    # =================================================================================================================
    def log(message: str):
        state['log'] = ([f"{time.strftime('%H:%M:%S')}  {message}"] + state['log'])[:14]
        log_text.updateConfig(text='Log\n' + '\n'.join(state['log']))
        app.print(f'[showcase] {message}', color=[0.6, 0.85, 0.65])

    def set_mode(new_mode: str):
        state['mode'] = new_mode
        mode.updateConfig(state=new_mode)
        status.elements['controller'].status = {'IDLE': 'Idle', 'RUNNING': 'Running', 'PAUSED': 'Paused'}[new_mode]
        status.elements['controller'].color = {'IDLE': WARN, 'RUNNING': OK, 'PAUSED': [0.3, 0.5, 0.8]}[new_mode]
        status.updateConfig()
        spinner.updateConfig(spinning=new_mode == 'RUNNING')
        log(f'Mode: {new_mode}')

    def on_mode_click(button, *args, **kwargs):
        states = button.states
        set_mode(states[(states.index(state['mode']) + 1) % len(states)])

    def on_start(*args, **kwargs):
        set_mode('RUNNING')
        app.callout_handler.add(Callout(content='Controller started.', callout_type=CalloutType.INFO, timeout=3))

    def on_stop(*args, **kwargs):
        set_mode('IDLE')

    def on_speed(value, *args, **kwargs):
        state['speed'] = float(value)

    def on_gain(value, *args, **kwargs):
        state['gain'] = float(value)

    def on_profile(value, *args, **kwargs):
        status.elements['profile'].status = str(value).capitalize()
        status.updateConfig()
        log(f'Profile: {value}')

    def on_limiter(value, *args, **kwargs):
        log(f"Speed limiter {'on' if value else 'off'}")

    def on_radius(value, *args, **kwargs):
        track.update({'radius': float(value)})
        log(f'Track radius: {float(value):.2f} m')

    mode.callbacks.click.register(on_mode_click)
    start.callbacks.click.register(on_start)
    stop.callbacks.click.register(on_stop)
    speed.callbacks.value_changed.register(on_speed)
    gain.callbacks.value_changed.register(on_gain)
    profile.callbacks.selection_changed.register(on_profile)
    limiter.callbacks.changed.register(on_limiter)
    radius_input.callbacks.value_changed.register(on_radius)
    note_input.callbacks.value_changed.register(lambda value, *a, **kw: log(f'Note: {value}'))
    damping.callbacks.value_changed.register(lambda value, *a, **kw: log(f'Damping: {value}'))

    # --- Fleet table: edits made in the table are requests; accept them and say so ------------------------------------
    def wire_row(row):
        name = row['name'].value

        def on_ping(value, _name=name):
            delay = random.randint(4, 40)
            log(f'Ping {_name}: {delay} ms')
            app.callout_handler.add(Callout(content=f'{_name} answered after {delay} ms.',
                                            callout_type=CalloutType.INFO, timeout=3))

        def on_armed(value, _row=row, _name=name):
            _row['armed'].set(bool(value))
            log(f"{_name} {'armed' if value else 'disarmed'}")

        def on_role(value, _row=row, _name=name):
            _row['role'].set(value)
            log(f'{_name} role: {value}')

        def on_load(value, _row=row, _name=name):
            _row['load'].set(value)
            log(f'{_name} load set to {value}')

        row['ping'].callbacks.update_request.register(on_ping)
        row['armed'].callbacks.update_request.register(on_armed)
        row['role'].callbacks.update_request.register(on_role)
        row['load'].callbacks.update_request.register(on_load)

    for fleet_row in (row_bilbo1, row_bilbo2, row_frodo1, row_bilbo3):
        wire_row(fleet_row)

    # =================================================================================================================
    # Terminal: command sets and commands for the same things
    # =================================================================================================================
    sections = {'drive': left.children['drive_box'], 'system': right.children['system_box'],
                'notifications': right.children['notify_box'], 'hints': right.children['hint_box']}
    views = {'telemetry': telemetry, 'map': map_widget, 'fleet': table}

    root = CommandSet(name='root', description='Showcase commands')

    def printed(function):
        """Print what a command returns into the terminal."""

        @functools.wraps(function)
        def wrapper(*args, **kwargs):
            result = function(*args, **kwargs)
            if result:
                app.print(str(result), color=[0.85, 0.85, 0.9])
            return result

        return wrapper

    # --- top level ----------------------------------------------------------------------------------------------------
    def cmd_start():
        on_start()
        return 'Controller started'

    def cmd_stop():
        on_stop()
        return 'Controller stopped'

    def cmd_pause():
        set_mode('PAUSED')
        return 'Controller paused'

    def cmd_status():
        return (f"mode {state['mode']}, speed {state['speed']:.0f} %, gain {state['gain']:.1f}, "
                f"radius {float(radius_input.value or 1.0):.2f} m")

    def cmd_notify(message: str, level: str = 'info'):
        kinds = {'info': CalloutType.INFO, 'warning': CalloutType.WARNING, 'error': CalloutType.ERROR,
                 'success': CalloutType.SUCCESS}
        app.callout_handler.add(Callout(content=message, callout_type=kinds.get(level.lower(), CalloutType.INFO),
                                        timeout=4))
        return f'Sent {level} notification'

    def cmd_countdown(seconds: int = 5):
        for remaining in range(max(1, int(seconds)), 0, -1):
            app.print(f'[showcase] starting in {remaining} s', color=[0.8, 0.8, 0.5])
            time.sleep(1)
        on_start()
        return 'Go'

    root.addCommand(Command(name='start', function=printed(cmd_start), description='Start the controller'))
    root.addCommand(Command(name='stop', function=printed(cmd_stop), description='Stop the controller'))
    root.addCommand(Command(name='pause', function=printed(cmd_pause), description='Pause the controller'))
    root.addCommand(Command(name='status', function=printed(cmd_status), description='Print mode, speed, gain and radius'))
    root.addCommand(Command(name='notify', function=printed(cmd_notify), description='Show a callout', arguments=[
        CommandArgument(name='message', type=str, short_name='m', description='Text of the callout'),
        CommandArgument(name='level', type=str, short_name='l', optional=True, default='info',
                        description='info, warning, error or success')]))
    root.addCommand(Command(name='countdown', function=printed(cmd_countdown), execute_in_thread=True,
                            description='Count down, then start (runs in the background)', arguments=[
            CommandArgument(name='seconds', type=int, short_name='s', optional=True, default=5,
                            description='Seconds to count')]))

    # --- drive --------------------------------------------------------------------------------------------------------
    drive_set = CommandSet(name='drive', description='Speed, gain, track radius and profile')

    def cmd_speed(value: float):
        value = max(0.0, min(100.0, float(value)))
        speed.value = value
        state['speed'] = value
        return f'Speed set to {value:.0f} %'

    def cmd_gain(value: float):
        value = max(0.0, min(10.0, float(value)))
        gain.value = value
        state['gain'] = value
        return f'Gain set to {value:.1f}'

    def cmd_radius(value: float):
        value = float(value)
        if not 0.3 <= value <= 1.4:
            return 'Radius must be between 0.3 and 1.4 m'
        radius_input.value = value
        on_radius(value)
        return f'Radius set to {value:.2f} m'

    def cmd_profile(name: str):
        name = name.lower()
        if name not in ('normal', 'sport', 'eco'):
            return 'Profile must be normal, sport or eco'
        on_profile(name)
        return f'Profile set to {name}'

    def cmd_limiter(off: bool = False):
        limiter.value = not off  # the checkbox reports the change itself
        return f"Speed limiter {'off' if off else 'on'}"

    drive_set.addCommand(Command(name='speed', function=printed(cmd_speed), description='Set the speed (0 to 100 %)',
                                 arguments=[CommandArgument(name='value', type=float, short_name='v',
                                                            description='Speed in percent')]))
    drive_set.addCommand(Command(name='gain', function=printed(cmd_gain), description='Set the controller gain (0 to 10)',
                                 arguments=[CommandArgument(name='value', type=float, short_name='v',
                                                            description='Gain')]))
    drive_set.addCommand(Command(name='radius', function=printed(cmd_radius), description='Set the track radius (0.3 to 1.4 m)',
                                 arguments=[CommandArgument(name='value', type=float, short_name='v',
                                                            description='Radius in metres')]))
    drive_set.addCommand(Command(name='profile', function=printed(cmd_profile), description='Choose normal, sport or eco',
                                 arguments=[CommandArgument(name='name', type=str, short_name='n',
                                                            description='Profile name')]))
    drive_set.addCommand(Command(name='limiter', function=printed(cmd_limiter), description='Speed limiter on (--off: off)',
                                 arguments=[CommandArgument(name='off', type=bool, is_flag=True, optional=True,
                                                            default=False, short_name='o',
                                                            description='Switch the limiter off')]))
    root.addChild(drive_set)

    # --- view, with a nested set for the foldable sections ------------------------------------------------------------
    view_set = CommandSet(name='view', description='Tabs and foldable sections')

    def cmd_show(name: str):
        name = name.lower()
        if name not in views:
            return f"Unknown view. Use one of: {', '.join(views)}"
        tabs.select(views[name])
        return f'Showing {name}'

    view_set.addCommand(Command(name='show', function=printed(cmd_show), description='Show the telemetry, map or fleet tab',
                                arguments=[CommandArgument(name='name', type=str, short_name='n',
                                                           description='telemetry, map or fleet')]))

    section_set = CommandSet(name='section', description='Fold and unfold the sections')

    def fold(name: str, collapsed: bool):
        name = name.lower()
        targets = sections if name == 'all' else {name: sections[name]} if name in sections else None
        if targets is None:
            return f"Unknown section. Use one of: all, {', '.join(sections)}"
        for section in targets.values():
            section.collapse(collapsed)
        return f"{'Folded' if collapsed else 'Unfolded'} {name}"

    section_arg = [CommandArgument(name='name', type=str, short_name='n',
                                   description='drive, system, notifications, hints or all')]
    section_set.addCommand(Command(name='fold', function=printed(lambda name: fold(name, True)), arguments=section_arg,
                                   description='Fold a section'))
    section_set.addCommand(Command(name='unfold', function=printed(lambda name: fold(name, False)), arguments=section_arg,
                                   description='Unfold a section'))
    view_set.addChild(section_set)
    root.addChild(view_set)

    app.cli_terminal.setCLI(CLI(id='showcase_cli', root=root, allow_set_change=True))

    # --- Start --------------------------------------------------------------------------------------------------------
    app.start()

    angle = 0.0
    actual = 0.0
    voltage = 16.4
    dt = 0.1
    last_lap = 0
    table_tick = 0
    while True:
        radius = float(radius_input.value or 1.0)
        target = (state['speed'] / 100.0) if state['mode'] == 'RUNNING' else 0.0
        if limiter.value:
            target = min(target, 0.8)
        actual += (target - actual) * min(1.0, 0.08 * (0.5 + state['gain']))  # first-order response
        rate = actual / radius
        angle += rate * dt
        voltage = max(14.6, voltage - 0.0004 * (1 + 4 * actual))

        offset = math.radians(float(heading_dial.value or 0))
        x, y = radius * math.cos(angle), radius * math.sin(angle)
        heading = angle + math.pi / 2 + offset
        robot.update({'x': x, 'y': y, 'psi': heading})
        follower.update({'x': -x, 'y': -y, 'psi': heading + math.pi})

        n_speed.value = round(actual, 2)
        n_heading.value = round(math.degrees(math.atan2(math.sin(heading), math.cos(heading))), 1)
        n_rate.value = round(rate, 2)
        n_voltage.value = round(voltage, 1)
        ts_speed.set_value(actual)
        ts_target.set_value(target)
        ts_rate.set_value(rate)

        fraction = (angle % (2 * math.pi)) / (2 * math.pi)
        lap.value = fraction
        lap.updateConfig(label=f'{int(fraction * 100)}%')
        battery.updateConfig(value=(voltage - 14.0) / 2.8, voltage=round(voltage, 1))
        # Fleet table, once per second: bilbo1 is the simulated robot, bilbo2 its follower, bilbo3 is charging
        table_tick += 1
        if table_tick % 10 == 0:
            row_bilbo1['volt'].set(round(voltage, 1))
            row_bilbo1['load'].set(int(10 + 85 * actual))
            row_bilbo2['load'].set(int(8 + 60 * actual))
            charging = min(16.8, float(row_bilbo3['volt'].value) + 0.02)
            row_bilbo3['volt'].set(round(charging, 2))
            weak = random.random() < 0.3
            row_frodo1['link'].set([(WARN if weak else OK) + [0.9], 'weak' if weak else 'ok'])

        laps = int(angle // (2 * math.pi))
        if laps != last_lap:
            last_lap = laps
            log(f'Lap {laps} done')

        time.sleep(dt)


if __name__ == '__main__':
    main()
