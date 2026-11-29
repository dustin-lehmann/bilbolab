"""
Showcase
========

The headline demo of the GUI. No robot needed: a BILBO is simulated in a 4 m x 3 m testbed with obstacles, using
the nonlinear BILBO model and balancing controller of the framework (robots/bilbo/simulation/model.py).

BILBO category
  Mission   a map of the testbed. Double-click sets a goal, the path planner of the framework (RRT / RRT*) finds
            a way around the obstacles and the robot drives it. Right-click adds further stops. The search tree
            of the planner is drawn as thin lines.
  Drive     the same world in 3D (BabylonJS). A joystick drives the robot by hand; it balances, so it pitches when
            it accelerates, and it stops at walls. Double-clicking the floor sends it on a planned path as well.
  Tuning    the settings as a parameter table built from a dataclass, a realtime plot, a timeline and the log.

Widgets category
  One page per kind of widget: Buttons, Inputs, Displays, Plots, Tables, Layout, Feedback, Media.

Terminal
  Command sets for the same things (`mission goto -x 1 -y 0.5`, `world shuffle`, `robot set -n max_speed -v 1.2`).
  The folder button in the terminal lists them all.

Files
  world.py          the simulation: robot, obstacles, planner, mission. No GUI code.
  bilbo_pages.py    the three BILBO pages
  widget_pages.py   the Widgets category

Run from the `software/` directory:
    python -m extensions.gui.examples.showcase.showcase_example

Then open the printed address. Add ?theme=light or ?theme=legacy to it for the other looks.
"""

import dataclasses
import functools
import time

from core.utils.network.network import getHostIP
from extensions.gui.examples.showcase.bilbo_pages import BilboPages
from extensions.gui.examples.showcase.widget_pages import WidgetPages
from extensions.gui.examples.showcase.world import World
from extensions.gui.src.gui import GUI
from extensions.gui.src.lib.objects.python.callout import Callout, CalloutType
from extensions.tools.cli.cli import CLI, CommandSet, Command, CommandArgument

STEP = 0.02  # simulation step [s]


def build_cli(app: GUI, world: World, bilbo: BilboPages) -> CLI:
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

    def xy_arguments():
        return [CommandArgument(name='x', type=float, short_name='x', description='x in metres (-2 to 2)'),
                CommandArgument(name='y', type=float, short_name='y', description='y in metres (-1.5 to 1.5)')]

    # --- top level ----------------------------------------------------------------------------------------------------
    def cmd_status():
        goal = 'none' if world.goal is None else f'({world.goal[0]:.2f}, {world.goal[1]:.2f})'
        return (f'mode {world.mode}, position ({world.x:.2f}, {world.y:.2f}), speed {world.v:.2f} m/s, '
                f'goal {goal}, {len(world.queue)} more stops, {world.goals_reached} goals reached')

    def cmd_notify(message: str, level: str = 'info'):
        kinds = {'info': CalloutType.INFO, 'warning': CalloutType.WARNING, 'error': CalloutType.ERROR,
                 'success': CalloutType.SUCCESS}
        app.callout_handler.add(Callout(content=message, callout_type=kinds.get(level.lower(), CalloutType.INFO),
                                        timeout=4))
        return f'Sent {level} notification'

    def cmd_stop():
        bilbo.set_patrol(False)
        world.stop()
        return 'Stopped'

    root.addCommand(Command(name='status', function=printed(cmd_status), description='Print what the robot is doing'))
    root.addCommand(Command(name='stop', function=printed(cmd_stop), description='Stop the robot, forget the goals'))
    root.addCommand(Command(name='notify', function=printed(cmd_notify), description='Show a callout', arguments=[
        CommandArgument(name='message', type=str, short_name='m', description='Text of the callout'),
        CommandArgument(name='level', type=str, short_name='l', optional=True, default='info',
                        description='info, warning, error or success')]))

    # --- mission ------------------------------------------------------------------------------------------------------
    mission = CommandSet(name='mission', description='Goals, stops and patrol')

    def cmd_goto(x: float, y: float):
        return f'Planning a path to ({x:.2f}, {y:.2f})' if world.go_to(float(x), float(y)) else 'Not reachable'

    def cmd_add(x: float, y: float):
        return f'Stop added at ({x:.2f}, {y:.2f})' if world.queue_goal(float(x), float(y)) else 'Not reachable'

    def cmd_home():
        world.go_home()
        return 'Driving home'

    def cmd_patrol(off: bool = False):
        bilbo.set_patrol(not off)
        return f"Patrol {'off' if off else 'on'}"

    def cmd_tour(laps: int = 1):
        """Runs in the background: visits the four corners and reports each one."""
        corners = [(1.6, 1.1), (1.6, -1.1), (-1.6, -1.1), (-1.6, 1.1)]
        for lap in range(max(1, int(laps))):
            for x, y in corners:
                reached = world.goals_reached
                if not world.go_to(x, y):
                    continue
                while world.goals_reached == reached and world.mode in ('planning', 'driving'):
                    time.sleep(0.2)
                if world.goals_reached == reached:
                    return 'Tour ended early'
                app.print(f'[tour] lap {lap + 1}: corner ({x}, {y}) reached', color=[0.8, 0.8, 0.5])
        return 'Tour done'

    mission.addCommand(Command(name='goto', function=printed(cmd_goto), arguments=xy_arguments(),
                               description='Plan a path to a point and drive it'))
    mission.addCommand(Command(name='add', function=printed(cmd_add), arguments=xy_arguments(),
                               description='Add a stop after the current goal'))
    mission.addCommand(Command(name='home', function=printed(cmd_home), description='Drive to the start position'))
    mission.addCommand(Command(name='patrol', function=printed(cmd_patrol), arguments=[
        CommandArgument(name='off', type=bool, is_flag=True, optional=True, default=False, short_name='o',
                        description='Switch patrol off')], description='Keep driving to random goals (--off: stop)'))
    mission.addCommand(Command(name='tour', function=printed(cmd_tour), execute_in_thread=True, arguments=[
        CommandArgument(name='laps', type=int, short_name='l', optional=True, default=1, description='Laps')],
                               description='Visit the four corners (runs in the background)'))
    root.addChild(mission)

    # --- world --------------------------------------------------------------------------------------------------------
    world_set = CommandSet(name='world', description='Obstacles and the 3D view')

    def cmd_shuffle():
        world.shuffle_obstacles()
        return 'Obstacles moved'

    def cmd_obstacles():
        return '\n'.join(f'{o.id}: {o.kind} at ({o.x:.2f}, {o.y:.2f})' for o in world.obstacles)

    world_set.addCommand(Command(name='shuffle', function=printed(cmd_shuffle),
                                 description='Move every obstacle to a new place'))
    world_set.addCommand(Command(name='obstacles', function=printed(cmd_obstacles), description='List the obstacles'))

    camera_set = CommandSet(name='camera', description='Camera of the 3D view')

    def cmd_camera(name: str):
        name = name.capitalize()
        if name not in bilbo.cameras:
            return f"Unknown camera. Use one of: {', '.join(bilbo.cameras)}"
        bilbo.show_camera(name)
        return f'Camera: {name}'

    def cmd_follow(off: bool = False):
        bilbo.set_follow(not off)
        return f"Follow {'off' if off else 'on'}"

    camera_set.addCommand(Command(name='show', function=printed(cmd_camera), description='top, side or corner',
                                  arguments=[CommandArgument(name='name', type=str, short_name='n',
                                                             description='top, side or corner')]))
    camera_set.addCommand(Command(name='follow', function=printed(cmd_follow), arguments=[
        CommandArgument(name='off', type=bool, is_flag=True, optional=True, default=False, short_name='o',
                        description='Stop following')], description='Keep the camera on the robot (--off: stop)'))
    world_set.addChild(camera_set)
    root.addChild(world_set)

    # --- robot --------------------------------------------------------------------------------------------------------
    robot = CommandSet(name='robot', description='Settings of the robot and the planner')
    fields = {field.name: field for field in dataclasses.fields(world.settings)}

    def cmd_settings():
        return '\n'.join(f'{name} = {getattr(world.settings, name)}' for name in fields)

    def cmd_set(name: str, value: float):
        if name not in fields:
            return f"Unknown setting. Use one of: {', '.join(fields)}"
        field = fields[name]
        if field.type in (bool, 'bool'):
            new_value = bool(value)
        else:
            low, high = field.metadata.get('min', float('-inf')), field.metadata.get('max', float('inf'))
            if not low <= float(value) <= high:
                return f'{name} must be between {low} and {high}'
            new_value = float(value)
        setattr(world.settings, name, new_value)  # bound widgets and the parameter table follow
        return f'{name} = {new_value}'

    def cmd_reset():
        bilbo.set_patrol(False)
        world.reset()
        return 'Robot reset'

    robot.addCommand(Command(name='settings', function=printed(cmd_settings), description='Print all settings'))
    robot.addCommand(Command(name='set', function=printed(cmd_set), description='Change a setting', arguments=[
        CommandArgument(name='name', type=str, short_name='n', description='Name, see "settings"'),
        CommandArgument(name='value', type=float, short_name='v', description='New value (0 or 1 for switches)')]))
    robot.addCommand(Command(name='reset', function=printed(cmd_reset),
                             description='Put the robot back on its start position'))
    root.addChild(robot)

    return CLI(id='showcase_cli', root=root, allow_set_change=True)


def main():
    app = GUI(id='gui', host=getHostIP(), run_js=True)
    world = World()
    bilbo = BilboPages(app, world)
    widgets = WidgetPages(app)
    app.cli_terminal.setCLI(build_cli(app, world, bilbo))

    bilbo.babylon.start()
    app.start()
    bilbo.start()
    widgets.start()
    app.print('Double-click the map to send the robot somewhere. The folder button lists all commands.',
              color=[0.6, 0.85, 0.65])

    count = 0
    next_step = time.time()
    while True:
        world.step(STEP)
        count += 1
        bilbo.tick(count)
        widgets.tick(count)
        next_step += STEP
        delay = next_step - time.time()
        if delay > 0:
            time.sleep(delay)
        else:
            next_step = time.time()  # fell behind: do not try to catch up


if __name__ == '__main__':
    main()
