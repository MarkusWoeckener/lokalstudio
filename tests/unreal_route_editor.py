"""Negative control in the disposable demonstration project's editor viewport."""
from pathlib import Path
import unreal

project = Path(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()))
assert (project / ".route-test").read_text() == "before"
editor = unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem)
editor.set_level_viewport_camera_info(unreal.Vector(0, -430, 100), unreal.Rotator())
print("Editor control", editor.get_editor_world().get_path_name(), editor.get_level_viewport_camera_info())
output = project / "editor.png"
unreal.AutomationLibrary.take_high_res_screenshot(320, 180, str(output), delay=0.3)
unreal.EditorPythonScripting.set_keep_python_script_alive(True)


def finish(_delta):
    if output.is_file():
        unreal.unregister_slate_post_tick_callback(handle)
        unreal.EditorPythonScripting.set_keep_python_script_alive(False)


handle = unreal.register_slate_post_tick_callback(finish)
