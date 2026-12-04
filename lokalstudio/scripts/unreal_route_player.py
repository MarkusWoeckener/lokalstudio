"""Runs in the isolated Unreal -game process. Each Shot reads the actual game viewport."""
import json
import math
import os
from pathlib import Path
import traceback

import unreal


def xyz(v):
    return [v.x, v.y, v.z]


def steps(route):
    yield [0, 0, 0], route["look"]
    for leg in route["legs"]:
        for _ in range(leg["frames"]):
            yield leg["move"], leg["look"]


class RouteCapture:
    def __init__(self):
        self.dest = Path(os.environ["LOKALSTUDIO_ROUTE_OUTPUT"])
        request = json.loads((self.dest / "request.json").read_text("utf8"))
        self.route = request["route"]
        self.size = request["size"]
        self.steps = steps(self.route)
        self.frames = []
        self.controller = None
        self.pending = None
        self.warmup = self.route["fps"]

    def tick(self, _delta):
        try:
            self.capture()
        except Exception:
            unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.log_error(traceback.format_exc())

    def capture(self):
        if not self.controller:
            players = [c for c in unreal.ObjectIterator(unreal.PlayerController)
                       if c.get_world() and c.get_world().get_path_name().split(".")[0] == self.route["map"]
                       and c.is_local_player_controller() and c.get_controlled_pawn()]
            if not players:
                return
            if len(players) != 1:
                raise ValueError("Capture requires one local player in the requested game world.")
            self.controller = players[0]
            pawn = self.controller.get_controlled_pawn()
            pawn.set_actor_location(unreal.Vector(*self.route["start"]), False, True)
            self.look(self.route["look"])
        if self.warmup:
            self.warmup -= 1
            return
        pc = self.controller
        pawn = pc.get_controlled_pawn()
        camera = pc.player_camera_manager
        if self.pending:
            if not self.pending.is_file():
                raise RuntimeError("Game viewport did not produce the requested frame.")
            rotation = camera.get_camera_rotation()
            position = xyz(pawn.get_actor_location())
            seconds = unreal.GameplayStatics.get_time_seconds(pc)
            if not self.frames and math.dist(position, self.route["start"]) > 1:
                raise ValueError(f"Player moved away from the reported start before capture: {position}")
            if self.frames and abs(seconds - self.frames[-1]["world_seconds"] - 1 / self.route["fps"]) > 0.001:
                raise ValueError("Game time did not advance by one replay step.")
            width, height = self.size
            rays = []
            for x, y in ((.5, .5), (.75, .5), (.5, .25)):
                origin, direction = pc.deproject_screen_position_to_world(width*x, height*y)
                rays.append(dict(origin=xyz(origin), direction=xyz(direction)))
            self.frames.append(dict(image=self.pending.name, frame=len(self.frames),
                                    world_seconds=seconds, pawn=pawn.get_path_name(), position=position,
                                    camera=camera.get_path_name(), view_target=pc.get_view_target().get_path_name(),
                                    camera_position=xyz(camera.get_camera_location()),
                                    rotation=[rotation.pitch, rotation.yaw, rotation.roll],
                                    fov=camera.get_fov_angle(), viewport_rays=rays))
        step = next(self.steps, None)
        if step is None:
            (self.dest / "frames.json").write_text(json.dumps(self.frames), "utf8")
            unreal.unregister_slate_post_tick_callback(self.handle)
            unreal.SystemLibrary.execute_console_command(pc, "quit", pc)
            return
        move, look = step
        self.look(look)
        pawn.add_movement_input(unreal.Vector(*move), 1.0)
        self.pending = self.dest / f"frame-{len(self.frames):05}.png"
        unreal.SystemLibrary.execute_console_command(pc, f'Shot filename="{self.pending}" -nosuffix', pc)

    def look(self, angles):
        self.controller.set_control_rotation(unreal.Rotator(pitch=angles[0], yaw=angles[1], roll=0))


def start():
    capture = RouteCapture()
    capture.handle = unreal.register_slate_post_tick_callback(capture.tick)
