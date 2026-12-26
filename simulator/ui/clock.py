"""Wall-clock pacing for the desktop simulator.

Rendering never determines the size of a simulation step. Elapsed wall time
earns a budget of simulated seconds, which is consumed in fixed steps.
"""


class SimulationClock:
    def __init__(self, step, speed=1.0, max_wall_backlog=1.0):
        self.step = step
        self.speed = speed
        self.max_wall_backlog = max_wall_backlog
        self.paused = False
        self.credit = 0.0
        self.last_wall = None

    def start(self, now):
        self.last_wall = now

    def observe(self, now):
        if self.last_wall is None:
            return
        elapsed = max(0.0, now - self.last_wall)
        self.last_wall = now
        if not self.paused:
            self.credit += elapsed * self.speed
            self._limit_backlog()

    def _limit_backlog(self):
        # A machine that cannot sustain the target rate must remain responsive.
        # Discard excess pacing credit, never simulation steps or requests.
        self.credit = min(self.credit, self.max_wall_backlog * self.speed + self.step)

    def set_speed(self, speed, now):
        # Account for time at the old speed before applying the new target.
        self.observe(now)
        self.speed = speed
        self._limit_backlog()

    def set_paused(self, paused, now):
        self.observe(now)
        if paused != self.paused:
            # Do not try to catch up on time spent paused.
            self.credit = 0.0
        self.paused = paused

    @property
    def step_due(self):
        return not self.paused and self.credit + 1e-9 >= self.step

    def consume_step(self):
        self.credit = max(0.0, self.credit - self.step)
