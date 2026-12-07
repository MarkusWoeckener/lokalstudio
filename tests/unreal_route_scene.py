"""Unreal commandlet fixture. Run only inside the disposable route demonstration project."""
from pathlib import Path
import unreal as ue

project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
mode = (project / ".route-test").read_text().strip()
level = "/Game/Review/Corridor"
if mode == "before":
    if (project / "Content/Review").exists():
        raise FileExistsError("Use a fresh demonstration project.")
    world = ue.EditorLoadingAndSavingUtils.new_blank_map(False)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    assets = ue.AssetToolsHelpers.get_asset_tools()
    def box(label, position, scale, rgb):
        actor = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(*position))
        actor.set_actor_label(label)
        component = actor.static_mesh_component
        component.set_static_mesh(ue.load_asset("/Engine/BasicShapes/Cube"))
        actor.set_actor_scale3d(ue.Vector(*scale))
        material = assets.create_asset(label, "/Game/Review", ue.MaterialInstanceConstant,
                                       ue.MaterialInstanceConstantFactoryNew())
        ue.MaterialEditingLibrary.set_material_instance_parent(material, ue.load_asset("/Engine/BasicShapes/BasicShapeMaterial"))
        ue.MaterialEditingLibrary.set_material_instance_vector_parameter_value(material, "Color", ue.LinearColor(*rgb, 1))
        ue.EditorAssetLibrary.save_loaded_asset(material)
        component.set_material(0, material)
    box("Wall", (165, 0, 145), (.1, 30, 7), (.38, .43, .5))
    box("Floor", (0, 0, 0), (9, 30, .1), (.14, .17, .19))
    box("Marker", (143, -245, 100), (.1, .3, 2), (.04, .57, .73))
    box("Defect", (150, 0, 125), (.12, .45, .7), (1, .008, .002))
    actors.spawn_actor_from_class(ue.PlayerStart, ue.Vector(0, -300, 100))
    light = actors.spawn_actor_from_class(ue.DirectionalLight, ue.Vector(0, 0, 350),
                                          ue.Rotator(pitch=-30, yaw=12, roll=0))
    light.light_component.set_intensity(4)
elif mode == "after":
    world = ue.EditorLoadingAndSavingUtils.load_map(level)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    defect, = [a for a in actors.get_all_level_actors() if a.get_actor_label() == "Defect"]
    actors.destroy_actor(defect)
else:
    raise ValueError(mode)
if not ue.EditorLoadingAndSavingUtils.save_map(world, level):
    raise RuntimeError("Could not save the demonstration map.")
