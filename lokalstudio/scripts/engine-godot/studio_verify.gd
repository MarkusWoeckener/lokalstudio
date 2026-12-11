# Load the imported GLB in headless Godot and record meshes, materials and world bounds.
extends SceneTree


func _initialize() -> void:
	var out_path: String = OS.get_cmdline_user_args()[0]
	var result := {"godot": Engine.get_version_info()["string"]}
	var scene = load("res://model.glb")
	if scene == null or not scene is PackedScene:
		result["error"] = "Godot could not load res://model.glb as a scene."
		_write(out_path, result)
		quit(1)
		return
	var root: Node = scene.instantiate()
	var meshes := []
	var materials := {}
	var bounds := AABB()
	var first := true
	var triangles := 0
	for node in root.find_children("*", "MeshInstance3D", true, false):
		var item: MeshInstance3D = node
		if item.mesh == null:
			continue
		var count := 0
		for surface in item.mesh.get_surface_count():
			var arrays: Array = item.mesh.surface_get_arrays(surface)
			var indices = arrays[Mesh.ARRAY_INDEX]
			var vertices = arrays[Mesh.ARRAY_VERTEX]
			count += (indices.size() if indices != null and indices.size() else vertices.size()) / 3
			var material: Material = item.get_active_material(surface)
			if material != null:
				var textured: bool = material is BaseMaterial3D and material.albedo_texture != null
				materials[material.resource_name] = materials.get(material.resource_name, false) or textured
		triangles += count
		var box: AABB = _world(item, root) * item.get_aabb()
		bounds = box if first else bounds.merge(box)
		first = false
		meshes.append({"name": String(item.name), "surfaces": item.mesh.get_surface_count(), "triangles": count})
	result["meshes"] = meshes
	result["triangles"] = triangles
	result["materials"] = materials
	result["bounds_min"] = [bounds.position.x, bounds.position.y, bounds.position.z]
	result["bounds_max"] = [bounds.end.x, bounds.end.y, bounds.end.z]
	root.free()
	_write(out_path, result)
	quit(0)


# Accumulate local transforms up to the scene root; the scene is not in the tree yet.
func _world(node: Node, root: Node) -> Transform3D:
	var xf := Transform3D()
	var current := node
	while current != null:
		if current is Node3D:
			xf = current.transform * xf
		if current == root:
			break
		current = current.get_parent()
	return xf


func _write(path: String, data: Dictionary) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(JSON.stringify(data, "  "))
	file.close()
