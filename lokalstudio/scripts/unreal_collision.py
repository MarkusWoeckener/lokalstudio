"""Build the map in an Unreal commandlet and measure it in the reopened game world."""
import hashlib
import json
from pathlib import Path
import traceback

import unreal as ue


LEVEL = "/Game/CollisionStudy/Model"


def axes(values, factor):
    x, y, z = values
    return ue.Vector(x * factor, z * factor, y * factor)


def build(root, boxes):
    if (root / "Content/CollisionStudy").exists():
        raise FileExistsError("Use a new collision study.")
    world = ue.EditorLoadingAndSavingUtils.new_blank_map(False)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    task = ue.AssetImportTask()
    task.filename = str(root / "model.glb")
    task.destination_path = "/Game/CollisionStudy/Visual"
    task.automated = True
    task.save = True
    ue.AssetToolsHelpers.get_asset_tools().import_asset_tasks([task])
    meshes = [asset for asset in task.get_objects() if isinstance(asset, ue.StaticMesh)]
    if len(meshes) != 1:
        raise ValueError("Supply one static mesh with its transforms applied before GLB export.")
    visual = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector())
    visual.static_mesh_component.set_static_mesh(meshes[0])
    visual.set_actor_enable_collision(False)
    visual.set_actor_label("Visible model")
    cube = ue.load_asset("/Engine/BasicShapes/Cube")
    for box in boxes:
        actor = actors.spawn_actor_from_class(ue.StaticMeshActor, axes(box["center"], 100))
        actor.set_actor_label(box["name"])
        component = actor.static_mesh_component
        component.set_static_mesh(cube)
        component.set_collision_profile_name("BlockAll")
        component.set_visibility(False)
        actor.set_actor_scale3d(axes(box["size"], 1))
    if not ue.EditorLoadingAndSavingUtils.save_map(world, LEVEL):
        raise RuntimeError("Could not save the collision study.")


def probe(root, probes, player):
    world = player.get_world()
    ignore = [player.get_controlled_pawn()] if player.get_controlled_pawn() else []
    results = []
    for path in probes:
        hit = ue.SystemLibrary.sphere_trace_single_by_profile(
            world, axes(path["start"], 100), axes(path["end"], 100), path["radius"] * 100,
            "Pawn", False, ignore, ue.DrawDebugTrace.NONE, True)
        actual = None
        distance_cm = None
        if hit:
            blocking, _, _, distance, _, _, _, _, _, actor, *_ = hit.to_tuple()
            if blocking:
                actual = actor.get_actor_label()
                distance_cm = distance
        results.append(dict(name=path["name"], expected=path["hit"], actual=actual,
                            distance_cm=distance_cm, passed=actual == path["hit"]))
    map_file = root / "Content/CollisionStudy/Model.umap"
    def digest(path):
        with path.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest()

    report = dict(engine=ue.SystemLibrary.get_engine_version(), map=world.get_path_name(), profile="Pawn",
                  map_sha256=digest(map_file), model_sha256=digest(root / "model.glb"),
                  intent_sha256=digest(root / "intent.json"), probes=results)
    (root / "probes.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    ue.SystemLibrary.execute_console_command(player, "quit", player)


root = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
if not (root / "CollisionStudy.uproject").is_file():
    raise ValueError("Use the collision_shapes.py project.")
plan = json.loads((root / "intent.json").read_text(encoding="utf-8"))
if ue.SystemLibrary.parse_param(ue.SystemLibrary.get_command_line(), "collisionbuild"):
    build(root, plan["boxes"])
elif ue.SystemLibrary.parse_param(ue.SystemLibrary.get_command_line(), "collisionprobe"):
    def when_ready(_delta):
        for pc in ue.ObjectIterator(ue.PlayerController):
            if (pc.get_world() and pc.is_local_player_controller() and pc.get_controlled_pawn()
                    and pc.get_world().get_path_name().split(".")[0] == LEVEL):
                ue.unregister_slate_post_tick_callback(handle)
                try:
                    probe(root, plan["probes"], pc)
                except Exception:
                    ue.log_error(traceback.format_exc())
                    ue.SystemLibrary.execute_console_command(pc, "quit", pc)
                return

    handle = ue.register_slate_post_tick_callback(when_ready)
