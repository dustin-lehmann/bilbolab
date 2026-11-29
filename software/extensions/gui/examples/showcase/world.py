"""
The simulated world of the showcase: one BILBO in a 4 m x 3 m testbed with obstacles.

No GUI code in here. The robot is the complete simulated BILBO of the framework
(`robots/bilbo/simulation/agent.py`, BILBO_CompleteAgent), with the same control hierarchy as the real robot:

    position control (a port of the firmware path follower) -> speed and yaw-rate commands
        -> velocity control (feedforward + PID) -> balancing state feedback -> nonlinear dynamics

Paths come from the planner of the framework (`core/utils/control_lib/lib_control/motion_planning`). This file only
adds the world around the robot: obstacles, walls, the mission (goals, stops, patrol) and the joystick.
"""

import dataclasses
import math
import random
import threading
import time

from core.utils.control_lib.lib_control.motion_planning.common import BoxObstacle, CircleObstacle, Bounds
from core.utils.control_lib.lib_control.motion_planning.rrt import plan_path
from robots.bilbo.robot.bilbo_definitions import BILBO_Control_Mode
from robots.bilbo.simulation.agent import BILBO_CompleteAgent
from robots.bilbo.simulation.model import BILBO_3D_State

HALF_X = 2.0  # the testbed reaches from -HALF_X to HALF_X [m]
HALF_Y = 1.5
ROBOT_RADIUS = 0.09  # used for collisions when driving by hand [m]
HOME = (-1.6, -1.1, math.pi / 4)  # x, y, heading
MODEL_STEP = 0.01  # sample time of the BILBO model [s]
FALL_ANGLE = math.radians(75)


@dataclasses.dataclass
class RobotSettings:
    """Settings of the simulated robot and the planner. The parameter table on the Tuning page edits these."""
    max_speed: float = dataclasses.field(default=0.6, metadata={
        'min': 0.2, 'max': 1.5, 'unit': 'm/s', 'label': 'max speed', 'help': 'Top speed on a path and by joystick.'})
    max_accel: float = dataclasses.field(default=0.8, metadata={
        'min': 0.3, 'max': 2.5, 'unit': 'm/s²', 'label': 'max acceleration',
        'help': 'How fast the speed may build up. More acceleration means more pitch.'})
    max_turn: float = dataclasses.field(default=3.0, metadata={
        'min': 1.0, 'max': 6.0, 'unit': 'rad/s', 'label': 'max yaw rate'})
    lookahead: float = dataclasses.field(default=0.15, metadata={
        'min': 0.05, 'max': 0.4, 'unit': 'm', 'help': 'How far ahead on the path the position controller aims.'})
    curvature_gain: float = dataclasses.field(default=0.2, metadata={
        'min': 0.0, 'max': 1.0, 'label': 'curve slow-down',
        'help': 'How much the position controller slows down in curves.'})
    clearance: float = dataclasses.field(default=0.15, metadata={
        'min': 0.1, 'max': 0.3, 'unit': 'm', 'help': 'Distance the planner keeps from obstacles.'})
    rrt_star: bool = dataclasses.field(default=True, metadata={
        'label': 'RRT*', 'help': 'RRT* gives shorter paths than plain RRT.'})


@dataclasses.dataclass
class Obstacle:
    id: str
    kind: str  # 'box' or 'circle'
    x: float = 0.0
    y: float = 0.0
    width: float = 0.0  # box only
    height: float = 0.0  # box only
    psi: float = 0.0  # box only
    radius: float = 0.0  # circle only

    def distance(self, px: float, py: float) -> float:
        """Distance from a point to the surface (negative inside)."""
        if self.kind == 'circle':
            return math.hypot(px - self.x, py - self.y) - self.radius
        c, s = math.cos(-self.psi), math.sin(-self.psi)
        lx = c * (px - self.x) - s * (py - self.y)
        ly = s * (px - self.x) + c * (py - self.y)
        dx, dy = abs(lx) - self.width / 2, abs(ly) - self.height / 2
        return math.hypot(max(dx, 0.0), max(dy, 0.0)) + min(max(dx, dy), 0.0)

    def for_planner(self):
        if self.kind == 'circle':
            return CircleObstacle(self.x, self.y, self.radius)
        return BoxObstacle(self.x, self.y, self.width, self.height, self.psi)


def _wrap(angle: float) -> float:
    return math.atan2(math.sin(angle), math.cos(angle))


def _clamp(value: float, limit: float) -> float:
    return max(-limit, min(limit, value))


class World:
    """Robot, obstacles, planner and mission. `step()` advances it; everything else may be called from any thread."""

    MODES = ('idle', 'planning', 'driving', 'arrived', 'manual', 'blocked')

    def __init__(self):
        self.settings = RobotSettings()
        self.obstacles = [
            Obstacle('box_a', 'box', -0.5, 0.35, 0.3, 1.3, 0.0),
            Obstacle('box_b', 'box', 0.75, -0.6, 1.0, 0.25, 0.5),
            Obstacle('box_c', 'box', 1.2, 0.75, 0.5, 0.3, -0.3),
            Obstacle('pillar_a', 'circle', -1.1, -0.45, radius=0.22),
            Obstacle('pillar_b', 'circle', 0.35, 0.95, radius=0.16),
        ]
        # robot state; plain attributes so that widgets can be bound to them
        self.x, self.y, self.psi = HOME
        self.v = 0.0  # forward speed [m/s]
        self.w = 0.0  # yaw rate [rad/s]
        self.theta = 0.0  # pitch [rad]
        self.theta_dot = 0.0
        self.v_ref = 0.0  # speed command after the acceleration limit
        self.w_ref = 0.0
        self.pitch_deg = 0.0
        self.falls = 0
        self.agent = BILBO_CompleteAgent('bilbo', Ts=MODEL_STEP)
        for logger in (self.agent.logger, self.agent.position_control.logger, self.agent.dynamics.logger):
            logger.setLevel('WARNING')
        self.agent.auto_tune_velocity_ff()  # feedforward gains that fit the model and the balancing controller
        self._speed_limit = 0.0
        self._start_path = False
        self._place(*HOME)
        self.voltage = 16.6
        self.odometer = 0.0

        self.mode = 'idle'
        self.patrol = False
        self.goal = None  # (x, y) or None
        self.queue = []  # goals after the current one
        self.path = []  # [(x, y)]
        self.tree = []  # [((x, y), (x, y))] edges the planner explored
        self.path_length = 0.0
        self.remaining = 0.0
        self.plan_time = 0.0
        self.goals_reached = 0
        self.bumps = 0

        self._cumulative = []
        self._index = 0
        self._manual = (0.0, 0.0)
        self._manual_time = 0.0
        self._arrived_time = 0.0
        self._bump_time = 0.0
        self._lock = threading.Lock()
        self._plan_id = 0

        # listeners: on_mode(mode), on_plan(), on_obstacles(), on_message(text, level)
        self.on_mode, self.on_plan, self.on_obstacles, self.on_message = [], [], [], []

    # === geometry =====================================================================================================
    def is_free(self, x: float, y: float, margin: float = ROBOT_RADIUS) -> bool:
        if abs(x) > HALF_X - margin or abs(y) > HALF_Y - margin:
            return False
        return all(obstacle.distance(x, y) > margin for obstacle in self.obstacles)

    def random_free_point(self, margin: float = 0.3):
        for _ in range(200):
            x = random.uniform(-HALF_X + margin, HALF_X - margin)
            y = random.uniform(-HALF_Y + margin, HALF_Y - margin)
            if self.is_free(x, y, margin) and math.hypot(x - self.x, y - self.y) > 1.0:
                return x, y
        return HOME[0], HOME[1]

    # === commands =====================================================================================================
    def go_to(self, x: float, y: float, keep_queue: bool = False) -> bool:
        """Plan a path to (x, y) and drive it. Returns False when the point is not reachable."""
        if not self.is_free(x, y, ROBOT_RADIUS):
            self._say(f'({x:.2f}, {y:.2f}) is not reachable: too close to an obstacle or a wall', 'rejected')
            return False
        if not keep_queue:
            self.queue = []
        self.goal = (x, y)
        self._set_mode('planning')
        self._plan_id += 1
        threading.Thread(target=self._plan, args=(self._plan_id, (x, y)), daemon=True).start()
        return True

    def queue_goal(self, x: float, y: float) -> bool:
        """Add a stop after the current goal."""
        if not self.is_free(x, y, ROBOT_RADIUS):
            self._say(f'({x:.2f}, {y:.2f}) is not reachable: too close to an obstacle or a wall', 'rejected')
            return False
        if self.mode in ('driving', 'planning'):
            self.queue.append((x, y))
            self._notify(self.on_plan)
            return True
        return self.go_to(x, y)

    def stop(self):
        self._plan_id += 1  # a plan that is still being computed is dropped
        self.patrol = False
        self.queue = []
        self._clear_path()
        self._set_mode('idle')

    def go_home(self):
        self.go_to(HOME[0], HOME[1])

    def reset(self):
        """Put the robot back on its start position."""
        self.stop()
        self._place(*HOME)
        self._say('Robot put back on its start position')

    def set_patrol(self, on: bool):
        self.patrol = bool(on)
        if self.patrol and self.mode in ('idle', 'arrived', 'blocked'):
            self.go_to(*self.random_free_point())

    def drive_manual(self, forward: float, turn: float):
        """Joystick input, both in -1..1. Any deflection takes over from the mission."""
        forward = 0.0 if abs(forward) < 0.02 else max(-1.0, min(1.0, forward))
        turn = 0.0 if abs(turn) < 0.02 else max(-1.0, min(1.0, turn))
        self._manual = (forward, turn)
        if forward or turn:
            self._manual_time = time.time()
            if self.mode != 'manual':
                self._plan_id += 1
                self.patrol = False
                self.queue = []
                self._clear_path()
                self._set_mode('manual')

    def shuffle_obstacles(self):
        """Move every obstacle to a new random place. The current goal is planned again."""
        placed = []
        for obstacle in self.obstacles:
            reach = max(obstacle.width, obstacle.height) / 2 if obstacle.kind == 'box' else obstacle.radius
            for _ in range(300):
                x = random.uniform(-HALF_X + reach + 0.25, HALF_X - reach - 0.25)
                y = random.uniform(-HALF_Y + reach + 0.25, HALF_Y - reach - 0.25)
                if math.hypot(x - self.x, y - self.y) < reach + 0.4:
                    continue
                if any(math.hypot(x - ox, oy - y) < reach + other + 0.35 for ox, oy, other in placed):
                    continue
                obstacle.x, obstacle.y = x, y
                obstacle.psi = random.uniform(-math.pi / 2, math.pi / 2) if obstacle.kind == 'box' else 0.0
                break
            placed.append((obstacle.x, obstacle.y, reach))
        self._notify(self.on_obstacles)
        self._say('Obstacles moved')
        if self.mode in ('driving', 'planning') and self.goal is not None:
            self.go_to(*self.goal, keep_queue=True)

    # === planning =====================================================================================================
    def _plan(self, plan_id: int, goal):
        started = time.time()
        result = None
        start = (self.x, self.y)
        # near an obstacle (after driving by hand) the full clearance may not fit: try smaller ones as well
        for padding in (self.settings.clearance, 0.1, 0.06):
            try:
                result = plan_path(start, goal, obstacles=[o.for_planner() for o in self.obstacles],
                                   bounds=Bounds(-HALF_X, HALF_X, -HALF_Y, HALF_Y), padding=padding,
                                   rrt_star=self.settings.rrt_star, debug=True)
                if result is not None and len(result.path) >= 2:
                    break
                result = None
            except Exception:  # the planner raises when start or goal are not free, or no path is found
                result = None
        if plan_id != self._plan_id:
            return  # stopped or replaced while planning
        if result is None:
            self._clear_path()
            self._set_mode('blocked')
            self._say(f'No path to ({goal[0]:.2f}, {goal[1]:.2f})', 'warning')
            return

        path = [(float(px), float(py)) for px, py in result.path]
        if math.hypot(path[-1][0] - goal[0], path[-1][1] - goal[1]) > 1e-3:
            path.append(goal)
        cumulative = [0.0]
        for (ax, ay), (bx, by) in zip(path, path[1:]):
            cumulative.append(cumulative[-1] + math.hypot(bx - ax, by - ay))
        with self._lock:
            self.path, self._cumulative, self._index = path, cumulative, 0
            self.tree = [((float(a[0]), float(a[1])), (float(b[0]), float(b[1])))
                         for segment in result.rrt_trees for a, b in segment]
            self.path_length = self.remaining = cumulative[-1]
            self.plan_time = time.time() - started
        self._notify(self.on_plan)
        self._start_path = True
        self._set_mode('driving')
        self._say(f'Path to ({goal[0]:.2f}, {goal[1]:.2f}): {self.path_length:.2f} m, {len(self.tree)} tree edges, '
                  f'planned in {self.plan_time * 1000:.0f} ms')

    def _clear_path(self):
        with self._lock:
            self.path, self.tree, self._cumulative, self._index = [], [], [], 0
            self.path_length = self.remaining = 0.0
            self.goal = None
        self._notify(self.on_plan)

    # === simulation ===================================================================================================
    def step(self, dt: float):
        settings = self.settings
        agent = self.agent
        control = agent.position_control

        if self.mode == 'manual':
            released = self._manual == (0.0, 0.0) or time.time() - self._manual_time > 30
            if released and time.time() - self._manual_time > 0.6 and abs(self.v) < 0.02 and abs(self.w) < 0.05:
                self._set_mode('idle')
        elif self.mode == 'arrived' and time.time() - self._arrived_time > 1.0:
            if self.queue:
                self.go_to(*self.queue.pop(0), keep_queue=True)
            elif self.patrol:
                self.go_to(*self.random_free_point())

        # hand a freshly planned path to the position controller
        if self._start_path and self.mode == 'driving':
            self._start_path = False
            control.set_config(dataclasses.replace(control.config, max_turn_rate=settings.max_turn,
                                                   lookahead_base=settings.lookahead,
                                                   curvature_gain=settings.curvature_gain))
            with self._lock:
                path = list(self.path)
            agent.follow_dense_path(path, max_speed=settings.max_speed)
            self._speed_limit = max(0.1, abs(float(agent.state.v)))
        # anything else than driving a path is done in velocity mode
        if self.mode != 'driving' and agent.mode != BILBO_Control_Mode.VELOCITY:
            control.abort_path()
            agent.set_mode(BILBO_Control_Mode.VELOCITY)
            self.v_ref = float(agent.state.v)  # slow down from the current speed, not from zero

        for _ in range(max(1, round(dt / MODEL_STEP))):
            change = settings.max_accel * MODEL_STEP
            if self.mode == 'driving':
                # The path speed builds up with the acceleration limit instead of starting at full speed.
                if abs(float(agent.velocity_command.v)) < 0.02:
                    self._speed_limit = 0.1  # turning on the spot: start slowly afterwards
                else:
                    self._speed_limit = min(settings.max_speed, self._speed_limit + change)
                control.set_speed_limit(self._speed_limit)
            else:
                forward, turn = self._manual if self.mode == 'manual' else (0.0, 0.0)
                target = forward * settings.max_speed
                self.v_ref += max(-change, min(change, target - self.v_ref))
                self.w_ref += (-turn * settings.max_turn - self.w_ref) * min(1.0, 10.0 * MODEL_STEP)
                agent.set_velocity(self.v_ref, self.w_ref)

            previous = (float(agent.state.x), float(agent.state.y))
            agent._dynamics()  # one step of controllers and dynamics
            state = agent.state
            if abs(state.theta) > FALL_ANGLE:
                self.falls += 1
                self._say('Fell over. Put back upright.', 'warning')
                was_driving = self.mode == 'driving' and self.goal is not None
                self._place(float(state.x), float(state.y), float(state.psi))
                if was_driving:
                    self.go_to(*self.goal, keep_queue=True)
                break
            if not self.is_free(float(state.x), float(state.y)):  # bumped: stay where it was, lose the speed
                if abs(state.v) > 0.15 and time.time() - self._bump_time > 1.0:
                    self._bump_time = time.time()
                    self.bumps += 1
                    self._say('Bump', 'warning')
                agent.state = BILBO_3D_State(x=previous[0], y=previous[1], v=0.0, theta=state.theta,
                                             theta_dot=state.theta_dot, psi=state.psi, psi_dot=state.psi_dot)
                self.v_ref = 0.0
                if self.mode == 'driving' and self.goal is not None:
                    self.go_to(*self.goal, keep_queue=True)
                break
            self.odometer += math.hypot(state.x - previous[0], state.y - previous[1])
            if self.mode == 'driving' and agent.mode == BILBO_Control_Mode.POSITION and control.is_idle:
                self.goals_reached += 1
                self._arrived_time = time.time()
                self.remaining = 0.0
                self._set_mode('arrived')
                break

        state = agent.state
        self.x, self.y, self.psi = float(state.x), float(state.y), _wrap(float(state.psi))
        self.v, self.w = float(state.v), float(state.psi_dot)
        self.theta, self.theta_dot = float(state.theta), float(state.theta_dot)
        self.pitch_deg = math.degrees(self.theta)
        if self.mode == 'driving':
            self.v_ref, self.w_ref = float(agent.velocity_command.v), float(agent.velocity_command.psi_dot)
            with self._lock:
                if self._cumulative:
                    index = max(0, min(len(self._cumulative) - 1, int(control.progress)))
                    self.remaining = self._cumulative[-1] - self._cumulative[index]
        self.voltage = max(14.6, self.voltage - 0.00002 * (1 + 4 * abs(self.v)))

    def _place(self, x: float, y: float, psi: float):
        """Put the robot somewhere, upright and at rest."""
        self.agent.reset(BILBO_3D_State(x=x, y=y, v=0.0, theta=0.0, theta_dot=0.0, psi=psi, psi_dot=0.0))
        self.agent.set_mode(BILBO_Control_Mode.VELOCITY)
        self.x, self.y, self.psi = x, y, psi
        self.v = self.w = self.theta = self.theta_dot = 0.0
        self.v_ref = self.w_ref = 0.0

    # === helpers ======================================================================================================
    def _set_mode(self, mode: str):
        if mode != self.mode:
            self.mode = mode
            self._notify(self.on_mode, mode)

    def _say(self, text: str, level: str = 'info'):
        self._notify(self.on_message, text, level)

    @staticmethod
    def _notify(listeners, *args):
        for listener in listeners:
            listener(*args)
