extends Node3D

@export var imported_scene: PackedScene
@export var radians_per_second := 0.8
@export var play_cutscene := false
var wheel := Node3D.new()
var camera := Camera3D.new()
var angle_at_start: float
var shot_time := 0.0
var reached_detail := false
var test_frames := 0

func add_mesh(parent: Node3D, shape: Mesh, color: Color, at: Vector3) -> MeshInstance3D:
	var instance := MeshInstance3D.new()
	var material := StandardMaterial3D.new()
	material.albedo_color = color
	instance.material_override = material
	instance.mesh = shape
	instance.position = at
	parent.add_child(instance)
	return instance

func box(parent: Node3D, size: Vector3, at: Vector3, color: Color) -> MeshInstance3D:
	var shape := BoxMesh.new()
	shape.size = size
	return add_mesh(parent, shape, color, at)

func _ready() -> void:
	var wood := Color("b46838")
	var stone := Color("849197")
	add_child(wheel)
	wheel.position.y = 1.65
	if imported_scene:
		wheel.add_child(imported_scene.instantiate())
	else:
		for index in range(12):
			var spoke := Node3D.new()
			wheel.add_child(spoke)
			spoke.rotation.z = index * TAU / 12
			box(spoke, Vector3(0.11, 1.22, 0.32), Vector3(0, 0.61, 0), wood)
			box(spoke, Vector3(0.14, 0.37, 0.95), Vector3(0, 1.15, 0), wood)
		var axle := CylinderMesh.new()
		axle.top_radius = 0.16
		axle.bottom_radius = 0.16
		axle.height = 2.5
		add_mesh(wheel, axle, Color("344351"), Vector3.ZERO).rotation.x = PI / 2
	for depth in [-1.05, 1.05]:
		box(self, Vector3(0.42, 1.52, 0.52), Vector3(0, 0.76, depth), stone)
	box(self, Vector3(8, 0.1, 6), Vector3(0, -0.05, 0), stone)
	var light := DirectionalLight3D.new()
	add_child(light)
	light.rotation_degrees = Vector3(-50, -35, 0)
	light.light_energy = 1.5
	add_child(camera)
	camera.position = Vector3(2.5, 3.25, 6)
	camera.look_at(Vector3(0, 1.25, 0))
	camera.current = true
	angle_at_start = wheel.rotation.z
	play_cutscene = play_cutscene or "--studio-cutscene" in OS.get_cmdline_user_args()

func frame_cutscene(seconds: float) -> void:
	# Two shots on opposite sides of the same wheel axis.
	var phase := fmod(seconds, 5.0)
	if phase < 2.0:
		var blend := smoothstep(0.0, 2.0, phase)
		camera.position = Vector3(2.5, 3.25, 6).lerp(Vector3(1.45, 2.6, 5.0), blend)
		camera.look_at(Vector3(0, 1.25, 0))
	else:
		reached_detail = true
		var blend := smoothstep(2.0, 5.0, phase)
		camera.position = Vector3(-1.15, 2.2, 2.75).lerp(Vector3(-0.45, 2.05, 2.2), blend)
		camera.look_at(Vector3(0.2, 1.7, 0.2))

func _physics_process(delta: float) -> void:
	wheel.rotate_z(-radians_per_second * delta)
	if play_cutscene:
		shot_time += delta
		frame_cutscene(shot_time)
	if "--studio-test" in OS.get_cmdline_user_args():
		test_frames += 1
		if test_frames == (150 if play_cutscene else 12):
			var mesh_count := wheel.find_children("*", "MeshInstance3D", true, false).size()
			var difference := angle_difference(angle_at_start, wheel.rotation.z)
			if mesh_count == 0 or get_viewport().get_camera_3d() == null or abs(difference) < 0.001 or (play_cutscene and not reached_detail):
				push_error("Test fehlgeschlagen: sichtbare Geometrie, Kamera und Bewegung prüfen.")
				get_tree().quit(1)
			else:
				print("Lokaler 3D-Test: %d Meshes im Rad, %d Physikschritte, Drehung %.3f rad." % [mesh_count, test_frames, difference])
				if play_cutscene:
					print("Schnitt auf die Nahaufnahme bei 2,0 s durchlaufen, Kameraposition: ", camera.position)
				get_tree().quit()
