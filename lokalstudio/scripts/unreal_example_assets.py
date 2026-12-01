"""Run in an Unreal Python commandlet, inside the new project created by unreal_example.py."""
from pathlib import Path

import unreal as ue


def build():
    # No existing project is a valid target for this scene generator.
    project = Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    if not (project / ".lokalstudio-new-example").is_file() or (project / "Content/Film").exists():
        raise ValueError("Die Beispielszene braucht einen neuen Lokalstudio-Projektordner.")
    world = ue.EditorLoadingAndSavingUtils.new_blank_map(False)
    actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
    cam_position = ue.Vector(-450, -120, 175)
    cam_angle = ue.MathLibrary.find_look_at_rotation(cam_position, ue.Vector(0, 0, 60))
    camera = actors.spawn_actor_from_class(ue.CineCameraActor, cam_position, cam_angle)
    cube = actors.spawn_actor_from_class(ue.StaticMeshActor, ue.Vector(0, 0, 60))
    cube.static_mesh_component.set_static_mesh(ue.load_asset("/Engine/BasicShapes/Cube.Cube"))
    light = actors.spawn_actor_from_class(ue.PointLight, ue.Vector(-230, -140, 225))
    light.light_component.set_intensity(1300)
    if not ue.EditorLoadingAndSavingUtils.save_map(world, "/Game/Film/Set"):
        raise RuntimeError("Map konnte nicht gespeichert werden.")

    assets = ue.AssetToolsHelpers.get_asset_tools()
    sequence = assets.create_asset("Clip", "/Game/Film", ue.LevelSequence, ue.LevelSequenceFactoryNew())
    sequence.set_display_rate(ue.FrameRate(24, 1))
    sequence.set_playback_start(0)
    sequence.set_playback_end(24)
    camera_binding = sequence.add_possessable(camera)
    cut = sequence.add_track(ue.MovieSceneCameraCutTrack).add_section()
    cut.set_range(0, 24)
    binding = ue.MovieSceneObjectBindingID()
    binding.set_editor_property("guid", camera_binding.get_id())
    cut.set_editor_property("camera_binding_id", binding)
    position = sequence.add_possessable(cube).add_track(ue.MovieScene3DTransformTrack).add_section()
    position.set_range(0, 24)
    channels = position.get_all_channels()
    channels[1].add_key(ue.FrameNumber(0), -55)
    channels[1].add_key(ue.FrameNumber(23), 55)
    channels[2].set_default(60)
    if not ue.EditorAssetLibrary.save_loaded_asset(sequence):
        raise RuntimeError("Level Sequence konnte nicht gespeichert werden.")

    config = assets.create_asset("PNG", "/Game/Film", ue.MoviePipelinePrimaryConfig,
                                 ue.MoviePipelinePrimaryConfigFactory())
    config.find_or_add_setting_by_class(ue.MoviePipelineDeferredPassBase)
    config.find_or_add_setting_by_class(ue.MoviePipelineImageSequenceOutput_PNG)
    out = config.find_or_add_setting_by_class(ue.MoviePipelineOutputSetting)
    out.output_resolution = ue.IntPoint(320, 180)
    out.file_name_format = "clip_{frame_number}"
    out.output_directory = ue.DirectoryPath(str(project / "frames"))
    if not ue.EditorAssetLibrary.save_loaded_asset(config):
        raise RuntimeError("Render-Preset konnte nicht gespeichert werden.")


if __name__ == "__main__":
    build()
