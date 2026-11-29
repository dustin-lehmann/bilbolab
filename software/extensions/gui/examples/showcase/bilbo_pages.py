"""
The BILBO category of the showcase: three pages around one simulated robot (see world.py), which runs the
nonlinear BILBO model of the framework.

  Mission   a map; double-click sets the goal, the planner of the framework finds a path, the robot drives it
  Drive     the same world in 3D; a joystick drives the robot by hand
  Tuning    settings as a parameter table, a live plot, a timeline of the mission and the log
"""

import math

from extensions.gui.src.gui import Category, Page
from extensions.gui.src.lib.map.map import MapWidget
from extensions.gui.src.lib.map.map_objects import Point, Circle, Rectangle, Line, VisionAgent, MapObjectGroup
from extensions.gui.src.lib.objects.layout import Grid, Stack, Collapsible
from extensions.gui.src.lib.objects.python.babylon_widget import BabylonWidget
from extensions.gui.src.lib.objects.python.buttons import Button, ConfirmButton, MultiStateButton
from extensions.gui.src.lib.objects.python.callout import Callout, CalloutType
from extensions.gui.src.lib.objects.python.checkbox import CheckboxWidget
from extensions.gui.src.lib.objects.python.indicators import ProgressIndicator, BatteryIndicatorWidget
from extensions.gui.src.lib.objects.python.joystick import JoystickWidget
from extensions.gui.src.lib.objects.python.log_viewer import LogViewer
from extensions.gui.src.lib.objects.python.number import DigitalNumberWidget, SparklineNumber
from extensions.gui.src.lib.objects.python.parameters import ParameterTable
from extensions.gui.src.lib.objects.python.sliders import SliderWidget
from extensions.gui.src.lib.objects.python.state_machine import StateMachineWidget
from extensions.gui.src.lib.objects.python.text import TextWidget
from extensions.gui.src.lib.objects.python.timeline import Timeline
from extensions.gui.src.lib.plot.realtime.rt_plot import RT_Plot_Widget
from extensions.libs.babylon.src.babylon import (BabylonVisualization, BabylonCamera, BabylonConfig, BabylonScene,
                                                 BabylonLights)
from extensions.libs.babylon.src.lib.objects.bilbo.bilbo import BabylonBilbo
from extensions.libs.babylon.src.lib.objects.box.box import Box, WallFancy
from extensions.libs.babylon.src.lib.objects.cylinder.cylinder import Cylinder
from extensions.libs.babylon.src.lib.objects.drawings.path import PathDrawing
from extensions.libs.babylon.src.lib.objects.floor.checkered_floor import CheckeredFloor

from extensions.gui.examples.showcase.world import World, HALF_X, HALF_Y

GREEN = [0.15, 0.45, 0.2]
RED = [0.5, 0.15, 0.15]
BLUE = [0.2, 0.35, 0.55]
AMBER = [0.5, 0.42, 0.1]
GREY = [0.27, 0.28, 0.32]
NOTE = [0.7, 0.75, 0.8]

MODE_COLORS = {'idle': [0.5, 0.5, 0.5], 'planning': [0.8, 0.65, 0.2], 'driving': [0.2, 0.7, 0.35],
               'arrived': [0.36, 0.61, 0.86], 'manual': [0.7, 0.45, 0.85], 'blocked': [0.85, 0.3, 0.25]}
OBSTACLE_COLOR = [0.78, 0.42, 0.25]
OBSTACLE_HEIGHT = 0.3
PATH_LINES = 48  # map lines kept ready for the path
TREE_LINES = 140  # map lines kept ready for the search tree
QUEUE_POINTS = 6


def _thin(items: list, count: int) -> list:
    """At most `count` items, evenly spread, always with the first and the last."""
    if len(items) <= count:
        return list(items)
    return [items[round(i * (len(items) - 1) / (count - 1))] for i in range(count)]


class BilboPages:

    def __init__(self, app, world: World):
        self.app = app
        self.world = world
        self.category = Category(id='bilbo', name='BILBO', icon='B')
        app.addCategory(self.category)

        self._plan_changed = True
        self._obstacles_changed = False
        self._show_tree = True
        self._follow = False
        self._trail_count = 0

        self._build_mission()
        self._build_drive()
        self._build_tuning()

        world.on_mode.append(self._on_mode)
        world.on_message.append(self._on_message)
        world.on_plan.append(lambda: setattr(self, '_plan_changed', True))
        world.on_obstacles.append(lambda: setattr(self, '_obstacles_changed', True))

    # === MISSION ======================================================================================================
    def _build_mission(self):
        world = self.world
        page = Page(id='mission', name='Mission')
        self.category.addPage(page, position=1)

        self.map_widget = MapWidget(widget_id='map', limits={'x': [-HALF_X, HALF_X], 'y': [-HALF_Y, HALF_Y]},
                                    origin=[0, 0], tiles=True, tile_size=0.5, show_grid=True, major_grid_size=1,
                                    minor_grid_size=0.5, initial_display_center=[0, 0], initial_display_zoom=0.9)
        page.add(self.map_widget, row=1, column=1, width=26, height=18)
        the_map = self.map_widget.map

        # lines for the search tree and the path are made once and moved around afterwards
        tree_group = MapObjectGroup('tree', name='Search tree')
        path_group = MapObjectGroup('path', name='Path')
        the_map.addGroup(tree_group)
        the_map.addGroup(path_group)
        self.tree_lines, self.path_lines = [], []
        for i in range(TREE_LINES):
            line = Line(f'tree_{i}', start=[0, 0], end=[0, 0], color=[0.55, 0.65, 0.8, 0.28], width=1, style='solid',
                        show_name=False, visible=False, layer=1)
            tree_group.addObject(line)
            self.tree_lines.append(line)
        for i in range(PATH_LINES):
            line = Line(f'path_{i}', start=[0, 0], end=[0, 0], color=[0.3, 0.75, 1.0, 0.95], width=3, style='solid',
                        show_name=False, visible=False, layer=2)
            path_group.addObject(line)
            self.path_lines.append(line)

        obstacle_group = MapObjectGroup('obstacles', name='Obstacles')
        the_map.addGroup(obstacle_group)
        self.map_obstacles = {}
        for obstacle in world.obstacles:
            fill, border = OBSTACLE_COLOR + [0.55], OBSTACLE_COLOR + [1.0]
            if obstacle.kind == 'box':
                shape = Rectangle(obstacle.id, x=obstacle.x, y=obstacle.y, width=obstacle.width,
                                  height=obstacle.height, psi=obstacle.psi, color=fill, border_color=border,
                                  border_width=2, show_name=False)
            else:
                shape = Circle(obstacle.id, x=obstacle.x, y=obstacle.y, radius=obstacle.radius, color=fill,
                               border_color=border, border_width=2, show_name=False)
            obstacle_group.addObject(shape)
            self.map_obstacles[obstacle.id] = shape

        self.map_home = Point('home', x=world.x, y=world.y, color=[1, 1, 1, 0.6], size=0.04, shape='square',
                              name='Home')
        the_map.addObject(self.map_home)
        self.map_goal = Point('goal', x=0, y=0, color=[1.0, 0.8, 0.0, 1.0], size=0.06, shape='diamond', name='Goal',
                              border_width=0, visible=False)
        the_map.addObject(self.map_goal)
        self.map_queue = []
        for i in range(QUEUE_POINTS):
            point = Point(f'stop_{i}', x=0, y=0, color=[1.0, 0.8, 0.0, 0.55], size=0.04, shape='diamond',
                          name=f'{i + 2}', border_width=0, visible=False)
            the_map.addObject(point)
            self.map_queue.append(point)
        self.map_robot = VisionAgent('bilbo', x=world.x, y=world.y, psi=world.psi, color=[0, 0.7, 0.9, 1], size=0.09,
                                     name='BILBO', fov=math.pi / 3, vision_radius=0.5, show_trail=True)
        the_map.addObject(self.map_robot)

        the_map.events.double_click.on(lambda data, *a, **kw: world.go_to(float(data['x']), float(data['y'])))
        the_map.events.right_click.on(lambda data, *a, **kw: world.queue_goal(float(data['x']), float(data['y'])))

        # --- right column ---------------------------------------------------------------------------------------------
        # the state on top, below it two columns: numbers on the left, controls on the right
        left = Stack('mission_left', direction='vertical', gap=6)
        side = Stack('mission_right', direction='vertical', gap=6)
        page.add(left, row=5, column=27, width=12, height=14)
        page.add(side, row=5, column=39, width=12, height=14)

        self.mode_view = StateMachineWidget(
            'mission_state', current='idle',
            states={mode: (mode.capitalize(), color) for mode, color in MODE_COLORS.items()},
            transitions=[('idle', 'planning'), ('planning', 'driving'), ('planning', 'blocked'),
                         ('driving', 'arrived'), ('driving', 'idle'), ('arrived', 'planning'), ('arrived', 'idle'),
                         ('blocked', 'idle'), ('idle', 'manual'), ('manual', 'idle'), ('driving', 'manual')],
            tooltip='What the robot is doing.\nClick Idle to stop.')
        page.add(self.mode_view, row=1, column=27, width=24, height=4)
        self.mode_view.callbacks.mode_clicked.register(
            lambda widget, mode_id, *a, **kw: world.stop() if mode_id == 'idle' else None)

        numbers = Grid('mission_numbers', rows=2, columns=2, border_width=0)
        self.n_remaining = DigitalNumberWidget(widget_id='n_remaining', title='To go', value=0, min_value=0,
                                               max_value=99, increment=0.01, unit='m', show_unused_digits=False,
                                               tooltip='Distance left on the current path.')
        self.n_length = DigitalNumberWidget(widget_id='n_length', title='Path', value=0, min_value=0, max_value=99,
                                            increment=0.01, unit='m', show_unused_digits=False,
                                            tooltip='Length of the planned path.')
        self.n_plan_time = DigitalNumberWidget(widget_id='n_plan_time', title='Planning', value=0, min_value=0,
                                               max_value=9999, increment=1, unit='ms', show_unused_digits=False,
                                               tooltip='Time the planner needed for the current path.')
        self.n_goals = DigitalNumberWidget(widget_id='n_goals', title='Goals reached', value=0, min_value=0,
                                           max_value=999, increment=1, show_unused_digits=False)
        for i, widget in enumerate([self.n_remaining, self.n_length, self.n_plan_time, self.n_goals]):
            numbers.add(widget, row=1 + i // 2, column=1 + i % 2, width=1, height=1)
        left.add(numbers, size=150)

        self.progress = ProgressIndicator(widget_id='path_progress', value=0.0, title='Path', label='0%',
                                          type='linear', direction='horizontal',
                                          track_fill_color=[0.3, 0.75, 1.0, 0.8])
        left.add(self.progress, size=50)

        actions = Grid('mission_actions', rows=2, columns=2, border_width=0)
        stop = Button(widget_id='mission_stop', text='Stop', color=RED, tooltip='Stop and forget the goals.')
        home = Button(widget_id='mission_home', text='Drive home', color=BLUE)
        self.patrol_button = MultiStateButton(id='patrol', states=['OFF', 'ON'], title='Patrol', color=[GREY, GREEN],
                                              tooltip='Keep driving to random goals.')
        shuffle = Button(widget_id='shuffle', text='Move obstacles', color=AMBER,
                         tooltip='Puts every obstacle somewhere else.\nA path that is being driven is planned again.')
        actions.add(stop, row=1, column=1, width=1, height=1)
        actions.add(home, row=1, column=2, width=1, height=1)
        actions.add(self.patrol_button, row=2, column=1, width=1, height=1)
        actions.add(shuffle, row=2, column=2, width=1, height=1)
        side.add(Collapsible('mission_box', title='Mission', child=actions), size=135)
        stop.callbacks.click.register(lambda *a, **kw: self.set_patrol(False) or world.stop())
        home.callbacks.click.register(lambda *a, **kw: world.go_home())
        self.patrol_button.callbacks.click.register(lambda *a, **kw: self.set_patrol(not world.patrol))
        shuffle.callbacks.click.register(lambda *a, **kw: world.shuffle_obstacles())

        planner = Grid('planner', rows=4, columns=1, border_width=0)
        star = CheckboxWidget(widget_id='rrt_star', title='RRT* (shorter paths):', title_position='left', value=True)
        tree = CheckboxWidget(widget_id='show_tree', title='Show the search tree:', title_position='left', value=True)
        clearance = SliderWidget(widget_id='clearance', title='Clearance [m]', min_value=0.1, max_value=0.3,
                                 increment=0.01, value=0.15, color=[0.5, 0.3, 0.6], continuousUpdates=True,
                                 tooltip='Distance the planner keeps from obstacles.\nUsed from the next path on.')
        planner.add(star, row=1, column=1, width=1, height=1)
        planner.add(tree, row=2, column=1, width=1, height=1)
        planner.add(clearance, row=3, column=1, width=1, height=2)
        side.add(Collapsible('planner_box', title='Planner', child=planner), grow=1)
        # bound to the settings object: the parameter table on the Tuning page shows the same values
        star.bind(world.settings, 'rrt_star')
        clearance.bind(world.settings, 'clearance')
        tree.callbacks.changed.register(self._on_show_tree)

        left.add(TextWidget(widget_id='mission_hint', font_size=10, horizontal_alignment='left',
                            vertical_alignment='top', text_color=NOTE, border=False,
                            text='Double-click the map: drive there.\nRight-click: add a stop after the goal.\n'
                                 'The thin lines are what the planner tried.\n\n'
                                 'In the terminal:\nmission goto -x 1.5 -y 1\nmission tour'), grow=1)

    def set_patrol(self, on: bool):
        self.patrol_button.updateConfig(state='ON' if on else 'OFF')
        self.world.set_patrol(on)

    def _on_show_tree(self, value, *args, **kwargs):
        self._show_tree = bool(value)
        self._plan_changed = True

    # === DRIVE ========================================================================================================
    def _build_drive(self):
        world = self.world
        page = Page(id='drive', name='Drive')
        self.category.addPage(page, position=2)

        babylon_widget = BabylonWidget(widget_id='scene_view')
        self.babylon = BabylonVisualization(id='babylon', babylon_config={'title': 'Testbed'}, config=BabylonConfig(
            camera=BabylonCamera(name='Default', target=[0, 0, 0], alpha=math.radians(-60), beta=math.radians(55),
                                 radius=4.2, fov=math.radians(60), radius_upper_limit=12.0),
            scene=BabylonScene(add_fog=True, fog_density=0.04),
            lights=BabylonLights(directional_shadows=True, directional_shadow_darkness=0.35),
            show_coordinate_system=True, coordinate_system_length=0.15))
        babylon_widget.set_babylon(self.babylon)
        page.add(babylon_widget, row=1, column=1, width=37, height=18)
        babylon = self.babylon

        babylon.addObject(CheckeredFloor('floor', tile_size=0.5, tiles_x=int(4 * HALF_X), tiles_y=int(4 * HALF_Y),
                                         color1=[0.42, 0.42, 0.42], color2=[0.52, 0.52, 0.52], border_type='line',
                                         border_color=[0.35, 0.35, 0.35], border_width=0.02))
        for wall_id, wx, wy, angle, length in [('wall_n', 0, HALF_Y, 0, 2 * HALF_X),
                                               ('wall_s', 0, -HALF_Y, 0, 2 * HALF_X),
                                               ('wall_e', HALF_X, 0, math.pi / 2, 2 * HALF_Y),
                                               ('wall_w', -HALF_X, 0, math.pi / 2, 2 * HALF_Y)]:
            wall = WallFancy(wall_id, length=length, height=0.2, thickness=0.02, texture='wood4.png',
                             include_end_caps=True)
            wall.setPosition(x=wx, y=wy)
            wall.setAngle(angle)
            babylon.addObject(wall)

        self.scene_obstacles = {}
        for obstacle in world.obstacles:
            if obstacle.kind == 'box':
                solid = Box(f'{obstacle.id}_3d', color=OBSTACLE_COLOR,
                            size={'x': obstacle.width, 'y': obstacle.height, 'z': OBSTACLE_HEIGHT})
            else:
                solid = Cylinder(f'{obstacle.id}_3d', color=OBSTACLE_COLOR, diameter=2 * obstacle.radius,
                                 height=OBSTACLE_HEIGHT, tessellation=32)
            babylon.addObject(solid)
            self.scene_obstacles[obstacle.id] = solid
        self._place_scene_obstacles()

        self.scene_path = PathDrawing('path_3d', pathColor=[0.3, 0.75, 1.0, 0.9], pathWidth=0.015)
        self.scene_trail = PathDrawing('trail_3d', pathColor=[1.0, 1.0, 1.0, 0.35], pathWidth=0.006)
        self.scene_goal = Cylinder('goal_3d', color=[1.0, 0.8, 0.0], diameter=0.04, height=0.5, tessellation=12,
                                   glow=True)
        self.scene_goal.setPosition(x=500, y=500, z=-5)  # out of sight until there is a goal
        self.scene_robot = BabylonBilbo('bilbo_3d', text='1', color=[0.0, 0.7, 0.9])
        for scene_object in (self.scene_path, self.scene_trail, self.scene_goal, self.scene_robot):
            babylon.addObject(scene_object)
        babylon.callbacks.floor_doubleclick.register(lambda x, y, *a, **kw: world.go_to(float(x), float(y)))

        self.cameras = {
            'Top': BabylonCamera(name='Top', target=[0, 0, 0], alpha=math.radians(-90), beta=math.radians(4),
                                 radius=5.0, radius_upper_limit=12.0),
            'Side': BabylonCamera(name='Side', target=[0, 0, 0.2], alpha=math.radians(-90), beta=math.radians(78),
                                  radius=4.5, radius_upper_limit=12.0),
            'Corner': BabylonCamera(name='Corner', target=[0, 0, 0], alpha=math.radians(-45), beta=math.radians(55),
                                    radius=5.0, radius_upper_limit=12.0),
        }

        side = Stack('drive_side', direction='vertical', gap=6)
        page.add(side, row=1, column=38, width=13, height=18)

        self.stick = JoystickWidget('stick', title='Drive', show_values=True,
                                    tooltip='Up and down: forward and backward.\nLeft and right: turn.\n'
                                            'Taking the stick ends a running mission.')
        side.add(self.stick, size=200)
        self.stick.callbacks.position_changed.register(
            lambda x, y, *a, **kw: world.drive_manual(float(y), float(x)))

        numbers = Grid('drive_numbers', rows=1, columns=2, border_width=0)
        spark_speed = SparklineNumber(widget_id='spark_speed', title='Speed', min_value=-1.5, max_value=1.5,
                                      increment=0.01, unit='m/s', show_unused_digits=False)
        spark_pitch = SparklineNumber(widget_id='spark_pitch', title='Pitch', min_value=-60, max_value=60,
                                      increment=0.1, unit='deg', show_unused_digits=False,
                                      sparkline_color=[0.95, 0.6, 0.25])
        numbers.add(spark_speed, row=1, column=1, width=1, height=1)
        numbers.add(spark_pitch, row=1, column=2, width=1, height=1)
        side.add(numbers, size=92)
        # bound to the world: no callback sets these two
        spark_speed.bind(world, 'v', direction='to_widget', rate=10, to_widget=lambda value: round(value, 2))
        spark_pitch.bind(world, 'pitch_deg', direction='to_widget', rate=10, to_widget=lambda value: round(value, 1))

        camera_grid = Grid('camera_grid', rows=2, columns=2, border_width=0)
        for i, name in enumerate(self.cameras):
            button = Button(widget_id=f'camera_{name.lower()}', text=name, color=GREY)
            camera_grid.add(button, row=1 + i // 2, column=1 + i % 2, width=1, height=1)
            button.callbacks.click.register(lambda *a, _name=name, **kw: self.show_camera(_name))
        self.follow_button = MultiStateButton(id='camera_follow', states=['OFF', 'ON'], title='Follow',
                                              color=[GREY, BLUE], tooltip='The camera stays on the robot.')
        camera_grid.add(self.follow_button, row=2, column=2, width=1, height=1)
        self.follow_button.callbacks.click.register(lambda *a, **kw: self.set_follow(not self._follow))
        side.add(Collapsible('camera_box', title='Camera', child=camera_grid), size=125)

        side.add(TextWidget(widget_id='drive_hint', font_size=10, horizontal_alignment='left',
                            vertical_alignment='top', text_color=NOTE, border=False,
                            text='Drag the stick to drive. Double-click the floor to send the robot there '
                                 'on a planned path.'), grow=1)

    def show_camera(self, name: str):
        self.set_follow(False)
        self.babylon.animate_camera(self.cameras[name], duration=1.2)

    def set_follow(self, on: bool):
        self._follow = bool(on)
        self.follow_button.updateConfig(state='ON' if on else 'OFF')
        if on:
            self.babylon.center_camera_on(self.scene_robot)
        else:
            self.babylon.stop_following()

    def _place_scene_obstacles(self):
        for obstacle in self.world.obstacles:
            solid = self.scene_obstacles[obstacle.id]
            solid.setPosition(x=obstacle.x, y=obstacle.y, z=OBSTACLE_HEIGHT / 2)
            if obstacle.kind == 'box':
                solid.setOrientation([math.cos(obstacle.psi / 2), 0, 0, math.sin(obstacle.psi / 2)])

    # === TUNING =======================================================================================================
    def _build_tuning(self):
        world = self.world
        page = Page(id='tuning', name='Tuning')
        self.category.addPage(page, position=3)

        self.parameters = ParameterTable('parameters', world.settings, show_title=True, title='Robot and planner')
        page.add(self.parameters, row=1, column=1, width=15, height=10)
        self.parameters.callbacks.applied.register(lambda changes, *a, **kw: self.log.add(
            'Settings applied: ' + ', '.join(f'{key}={value}' for key, value in changes.items()), source='tuning'))

        reset = ConfirmButton(widget_id='reset_robot', text='Reset robot', color=AMBER,
                              tooltip='Puts the robot back on its start position. Needs a second click.')
        swap = ConfirmButton(widget_id='swap_battery', text='Swap battery', color=RED, confirm_text='Really swap?',
                             tooltip='Sets the simulated battery back to full. Needs a second click.')
        page.add(reset, row=11, column=1, width=7, height=2)
        page.add(swap, row=11, column=9, width=7, height=2)
        reset.callbacks.click.register(lambda *a, **kw: self._reset_robot())
        swap.callbacks.click.register(lambda *a, **kw: self._swap_battery())

        self.battery = BatteryIndicatorWidget(widget_id='battery', value=0.9, voltage=16.6, show='percentage')
        self.n_odometer = DigitalNumberWidget(widget_id='n_odometer', title='Driven', value=0, min_value=0,
                                              max_value=9999, increment=0.1, unit='m', show_unused_digits=False)
        self.n_bumps = DigitalNumberWidget(widget_id='n_bumps', title='Bumps', value=0, min_value=0, max_value=999,
                                           increment=1, show_unused_digits=False,
                                           color_ranges=[{'min': 1, 'max': 999, 'color': [0.95, 0.6, 0.3]}])
        page.add(self.battery, row=14, column=1, width=5, height=3)
        page.add(self.n_odometer, row=14, column=6, width=5, height=3)
        page.add(self.n_bumps, row=14, column=11, width=5, height=3)
        page.add(TextWidget(widget_id='tuning_hint', font_size=10, horizontal_alignment='left',
                            vertical_alignment='top', text_color=NOTE, border=False,
                            text='The table is built from a dataclass. Edit a value and press Apply.'),
                 row=17, column=1, width=15, height=2)

        plot = RT_Plot_Widget(widget_id='motion_plot', plot_config={
            'title': 'Motion', 'x_axis_config': {'window_time': 20, 'pre_delay': 0.15}, 'buffer_size': 600})
        plot.plot.add_y_axis('speed', config={'label': 'Speed [m/s]', 'side': 'left', 'precision': 2, 'min': -1.6,
                                               'max': 1.6, 'color': [0.7, 0.7, 0.7, 1]})
        plot.plot.add_y_axis('pitch', config={'label': 'Pitch [deg]', 'side': 'right', 'precision': 0, 'min': -45,
                                               'max': 45, 'color': [0.7, 0.7, 0.7, 1], 'grid': False})
        self.ts_speed = plot.plot.add_timeseries('ts_speed', config={
            'y_axis': 'speed', 'name': 'speed', 'color': [0.3, 0.65, 0.95, 1], 'width': 2})
        self.ts_target = plot.plot.add_timeseries('ts_target', config={
            'y_axis': 'speed', 'name': 'target', 'color': [0.8, 0.8, 0.8, 0.7], 'width': 1, 'line_dash': [6, 4]})
        self.ts_pitch = plot.plot.add_timeseries('ts_pitch', config={
            'y_axis': 'pitch', 'name': 'pitch', 'color': [0.95, 0.6, 0.25, 1], 'width': 2})
        page.add(plot, row=1, column=16, width=21, height=13)

        self.timeline = Timeline('timeline', title='Mission timeline', window=90)
        page.add(self.timeline, row=14, column=16, width=21, height=5)

        self.log = LogViewer('log_view', title='Log')
        page.add(self.log, row=1, column=37, width=14, height=18)
        self.log.add('Level buttons filter by severity, the field searches the text.', level='debug', source='hint')

    def _reset_robot(self):
        self.set_patrol(False)
        self.world.reset()
        self.timeline.event('Reset', color=[0.85, 0.64, 0.23])

    def _swap_battery(self):
        self.world.voltage = 16.8
        self.timeline.event('Battery swapped', color=[0.9, 0.4, 0.35])
        self.log.add('Battery swapped', source='robot')

    # === WORLD EVENTS =================================================================================================
    def _on_mode(self, mode: str):
        self.mode_view.set_state(mode)
        if mode in ('planning', 'driving', 'manual'):
            self.timeline.start_phase(mode.capitalize(), color=MODE_COLORS[mode])
        else:
            self.timeline.end_phase()
        if mode == 'arrived':
            self.timeline.event('Goal', color=MODE_COLORS['arrived'])
        elif mode == 'blocked':
            self.app.callout_handler.add(Callout(content='No path to this point.', callout_type=CalloutType.WARNING,
                                                 timeout=4))
        elif mode == 'manual':
            self.set_patrol_button_only(False)

    def set_patrol_button_only(self, on: bool):
        self.patrol_button.updateConfig(state='ON' if on else 'OFF')

    def _on_message(self, text: str, level: str):
        if level == 'rejected':  # a click or command asked for a point the robot cannot stand on
            level = 'warning'
            self.app.callout_handler.add(Callout(content=text, callout_type=CalloutType.WARNING, timeout=4))
        self.log.add(text, level=level, source='world')
        color = [0.95, 0.7, 0.3] if level == 'warning' else [0.6, 0.85, 0.65]
        self.app.print(f'[bilbo] {text}', color=color)

    # === UPDATE =======================================================================================================
    def start(self):
        """After the GUI has started."""
        for camera in self.cameras.values():
            self.babylon.add_camera(camera)

    def tick(self, count: int):
        """Called once per simulation step (50 Hz). Sends what changed to the browser at lower rates."""
        world = self.world
        if self._obstacles_changed:
            self._obstacles_changed = False
            for obstacle in world.obstacles:
                data = {'x': obstacle.x, 'y': obstacle.y}
                if obstacle.kind == 'box':
                    data['psi'] = obstacle.psi
                self.map_obstacles[obstacle.id].update(data)
            self._place_scene_obstacles()
        if self._plan_changed:
            self._plan_changed = False
            self._draw_plan()

        if count % 2 == 0:  # 25 Hz: the moving things
            self.map_robot.update({'x': world.x, 'y': world.y, 'psi': world.psi})
            self.scene_robot.set_state(x=world.x, y=world.y, theta=world.theta, psi=world.psi)
            self.ts_speed.set_value(world.v)
            self.ts_target.set_value(world.v_ref)
            self.ts_pitch.set_value(world.pitch_deg)

        if count % 5 == 0:  # 10 Hz: numbers
            self.n_remaining.value = round(world.remaining, 2)
            done = 1.0 - world.remaining / world.path_length if world.path_length > 0 else 0.0
            done = max(0.0, min(1.0, done))
            self.progress.value = done
            self.progress.updateConfig(label=f'{int(done * 100)}%')
            if abs(world.v) > 0.03:
                self.scene_trail.addPoint(world.x, world.y)
                self._trail_count += 1
                if len(self.scene_trail._points) > 500:
                    self.scene_trail._points = self.scene_trail._points[-400:]
                if self._trail_count % 3 == 0:
                    self.scene_trail.update()

        if count % 50 == 0:  # 1 Hz: slow things
            self.n_goals.value = world.goals_reached
            self.n_odometer.value = round(world.odometer, 1)
            self.n_bumps.value = world.bumps
            self.battery.updateConfig(value=max(0.0, min(1.0, (world.voltage - 14.0) / 2.8)),
                                      voltage=round(world.voltage, 1))
            self.parameters.refresh()  # shows changes made elsewhere, e.g. with the Clearance slider

    def _draw_plan(self):
        world = self.world
        with world._lock:
            path, tree, goal, queue = list(world.path), list(world.tree), world.goal, list(world.queue)
        self.n_length.value = round(world.path_length, 2)
        self.n_plan_time.value = round(world.plan_time * 1000)

        points = _thin(path, PATH_LINES + 1)
        for i, line in enumerate(self.path_lines):
            if i + 1 < len(points):
                line.update({'start': list(points[i]), 'end': list(points[i + 1])})
                line.updateConfig(visible=True)
            elif line.config['visible']:
                line.updateConfig(visible=False)
        edges = _thin(tree, TREE_LINES) if self._show_tree else []
        for i, line in enumerate(self.tree_lines):
            if i < len(edges):
                line.update({'start': list(edges[i][0]), 'end': list(edges[i][1])})
                line.updateConfig(visible=True)
            elif line.config['visible']:
                line.updateConfig(visible=False)

        if goal is None:
            self.map_goal.updateConfig(visible=False)
            self.scene_goal.setPosition(x=500, y=500, z=-5)
        else:
            self.map_goal.update({'x': goal[0], 'y': goal[1]})
            self.map_goal.updateConfig(visible=True)
            self.scene_goal.setPosition(x=goal[0], y=goal[1], z=0.25)
        for i, point in enumerate(self.map_queue):
            if i < len(queue):
                point.update({'x': queue[i][0], 'y': queue[i][1]})
                point.updateConfig(visible=True)
            elif point.config['visible']:
                point.updateConfig(visible=False)
        self.scene_path.setPoints([list(point) for point in _thin(path, 120)])
