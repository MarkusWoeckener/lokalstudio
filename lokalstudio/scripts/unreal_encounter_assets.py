"""Build the editable two-camera study in engine_encounter.py's empty UE project."""
import json
import math
from pathlib import Path

import unreal as ue


def coord(p):
    return ue.Vector(100*p[1],100*p[0],100*p[2])


def build():
    root=Path(ue.Paths.convert_relative_path_to_full(ue.Paths.project_dir()))
    score=json.loads((root/"score.json").read_text(encoding="utf-8"))
    if (root/"Content/Film").exists() or not (root/"Encounter.uproject").is_file():
        raise ValueError("Ein neues eigenes Encounter-Projekt ist erforderlich.")
    world=ue.EditorLoadingAndSavingUtils.new_blank_map(False)
    actors=ue.get_editor_subsystem(ue.EditorActorSubsystem)
    assets=ue.AssetToolsHelpers.get_asset_tools()
    seq=assets.create_asset("Clip","/Game/Film",ue.LevelSequence,ue.LevelSequenceFactoryNew())
    seq.set_display_rate(ue.FrameRate(score["fps"],1))
    seq.set_playback_start(0)
    seq.set_playback_end(score["length"])
    base=ue.load_asset("/Engine/BasicShapes/BasicShapeMaterial")
    prop=None
    if (root/"StudioProp.fbx").is_file():
        task=ue.AssetImportTask()
        task.filename=str(root/"StudioProp.fbx")
        task.destination_path="/Game/Film/Props"
        task.automated=True
        task.save=True
        assets.import_asset_tasks([task])
        prop=next((obj for obj in task.get_objects() if isinstance(obj,ue.StaticMesh)),None)
        if not prop:
            raise RuntimeError("FBX enthält kein statisches Mesh")
        ue.log("Imported studio prop "+str(prop.get_path_name()))
    colors={}
    for part in score["parts"]:
        mesh=actors.spawn_actor_from_class(ue.StaticMeshActor,coord(part["position"]))
        mesh.set_actor_label(part["name"])
        comp=mesh.static_mesh_component
        comp.set_mobility(ue.ComponentMobility.MOVABLE)
        comp.set_static_mesh(prop if part["name"]=="Ball" and prop else
                             ue.load_asset("/Engine/BasicShapes/"+part["shape"].title()))
        color=tuple(part["color"])
        if color not in colors:
            mat=assets.create_asset("Tint"+str(len(colors)),"/Game/Film",ue.MaterialInstanceConstant,
                                    ue.MaterialInstanceConstantFactoryNew())
            ue.MaterialEditingLibrary.set_material_instance_parent(mat,base)
            ue.MaterialEditingLibrary.set_material_instance_vector_parameter_value(mat,"Color",ue.LinearColor(*color,1))
            ue.EditorAssetLibrary.save_loaded_asset(mat)
            colors[color]=mat
        comp.set_material(0,colors[color])
        s=part["size"]
        scale=[s[1],s[0],s[2]]
        mesh.set_actor_scale3d(ue.Vector(*scale))
        if part["motion"]:
            track=seq.add_possessable(mesh).add_track(ue.MovieScene3DTransformTrack).add_section()
            track.set_range(0,score["length"])
            channels=track.get_all_channels()
            pos=coord(part["position"])
            for ch,value in zip(channels,[pos.x,pos.y,pos.z,0,0,0,*scale]):
                ch.set_default(value)
            for key in part["motion"]:
                channels[1].add_key(ue.FrameNumber(key["frame"]),100*key["x"],
                                    interpolation=ue.MovieSceneKeyInterpolation.LINEAR)
    key_light=actors.spawn_actor_from_class(ue.DirectionalLight,ue.Vector(0,0,250),ue.Rotator(0,-40,25))
    key_light.light_component.set_intensity(2)
    fill=actors.spawn_actor_from_class(ue.PointLight,ue.Vector(-220,130,200))
    fill.light_component.set_intensity(5)
    cuts=seq.add_track(ue.MovieSceneCameraCutTrack)
    shots=score["cameras"]
    for index,shot in enumerate(shots):
        pos=coord(shot["pos"])
        look=ue.MathLibrary.find_look_at_rotation(pos,coord(shot["aim"]))
        cam=actors.spawn_actor_from_class(ue.CineCameraActor,pos,look)
        cam.set_actor_label("Camera"+str(index+1))
        lens=cam.get_cine_camera_component()
        film=lens.filmback
        film.sensor_width=36
        film.sensor_height=36*score["height"]/score["width"]
        lens.filmback=film
        lens.current_focal_length=film.sensor_height/(2*math.tan(math.radians(shot["fov"]/2)))
        focus=lens.focus_settings
        focus.focus_method=ue.CameraFocusMethod.DISABLE
        lens.focus_settings=focus
        camera_binding=seq.add_possessable(cam)
        if shot.get("reaction"):
            transform=camera_binding.add_track(ue.MovieScene3DTransformTrack).add_section()
            transform.set_range(shot["start"],score["length"])
            channels=transform.get_all_channels()
            for ch,value in zip(channels,[pos.x,pos.y,pos.z,look.roll,look.pitch,look.yaw,1,1,1]):
                ch.set_default(value)
            for key in shot["reaction"]:
                channels[1].add_key(ue.FrameNumber(key["frame"]),pos.y+100*key["x"],
                                    interpolation=ue.MovieSceneKeyInterpolation.LINEAR)
        binding=ue.MovieSceneObjectBindingID()
        binding.set_editor_property("guid",camera_binding.get_id())
        section=cuts.add_section()
        section.set_range(shot["start"],shots[index+1]["start"] if index+1<len(shots) else score["length"])
        section.set_editor_property("camera_binding_id",binding)
    task=ue.AssetImportTask()
    task.filename=str(root/"cue.wav")
    task.destination_path="/Game/Film"
    task.automated=True
    task.save=True
    assets.import_asset_tasks([task])
    sound=ue.load_asset("/Game/Film/cue")
    if not sound:
        raise RuntimeError("Audioclip fehlt")
    section=seq.add_track(ue.MovieSceneAudioTrack).add_section()
    section.set_range(0,score["length"])
    section.set_sound(sound)
    if not ue.EditorLoadingAndSavingUtils.save_map(world,"/Game/Film/Set") or not ue.EditorAssetLibrary.save_loaded_asset(seq):
        raise RuntimeError("Map/Sequenz nicht gespeichert")
    config=assets.create_asset("PNG","/Game/Film",ue.MoviePipelinePrimaryConfig,ue.MoviePipelinePrimaryConfigFactory())
    config.find_or_add_setting_by_class(ue.MoviePipelineDeferredPassBase)
    config.find_or_add_setting_by_class(ue.MoviePipelineImageSequenceOutput_PNG)
    out=config.find_or_add_setting_by_class(ue.MoviePipelineOutputSetting)
    out.output_resolution=ue.IntPoint(score["width"],score["height"])
    out.file_name_format="clip_{frame_number}"
    out.output_directory=ue.DirectoryPath(str(root/"frames"))
    if not ue.EditorAssetLibrary.save_loaded_asset(config):
        raise RuntimeError("MRQ-Preset nicht gespeichert")


if __name__=="__main__":
    build()
