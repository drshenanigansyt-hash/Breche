extends Node
## Dumps the Pavillon exactly as Godot builds it, for unreal/Tools/build_showcase.py:
## - build/ue_src/pavillon/shell.glb: every procedural mesh (walls, floors, roofs, trims, stairs, fences...),
##   one material per Godot material, named M<n>;
## - build/ue_src/pavillon/tuft.glb: the grass tuft mesh;
## - build/ue_src/pavillon/pavillon.json: material parameters, placed models (glb / gltf with their
##   transform), doors, lights, decals and grass instances.
## Read-only for the game: nothing under scripts/ or assets/ is changed.
##	Godot_v4.7.2-stable_win64_console.exe --headless --path . res://unreal/Tools/godot/dump_pavillon.tscn

const OUT := "res://build/ue_src/pavillon/"

var house: House
var shell := Node3D.new()
var keys := {}
var mm_files := {}
var named := {}
var data := {"materials": {}, "models": [], "doors": [], "walls": [], "lights": [], "decals": [], "multimesh": []}


func _ready() -> void:
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(OUT))
	seed(7)  # the doors left open, as in a match with the same seed
	house = House.new()
	add_child(house)
	house.build()
	await get_tree().process_frame
	await get_tree().process_frame
	shell.name = "Pavillon"
	_walk(house)
	_write_glb(shell, OUT + "shell.glb")
	var f := FileAccess.open(OUT + "pavillon.json", FileAccess.WRITE)
	f.store_string(JSON.stringify(data, "\t"))
	f.close()
	print("DUMP walls=%d meshes=%d materials=%d models=%d doors=%d lights=%d decals=%d multimesh=%d" % [
		data.walls.size(), shell.get_child_count(), keys.size(), data.models.size(), data.doors.size(), data.lights.size(),
		data.decals.size(), data.multimesh.size()])
	get_tree().quit()


func _xf(t: Transform3D) -> Array:
	return [t.basis.x.x, t.basis.x.y, t.basis.x.z, t.basis.y.x, t.basis.y.y, t.basis.y.z,
		t.basis.z.x, t.basis.z.y, t.basis.z.z, t.origin.x, t.origin.y, t.origin.z]


func _value(v: Variant) -> Variant:
	if v is Resource:
		var r := v as Resource
		if r.resource_path != "" and not r.resource_path.contains("::"):
			return r.resource_path
		return "<%s>" % r.get_class()
	if v is Color:
		return [v.r, v.g, v.b, v.a]
	if v is Vector3 or v is Vector2:
		var out := []
		for i in (3 if v is Vector3 else 2):
			out.append(v[i])
		return out
	return v


func _key(m: Material) -> String:
	if keys.has(m):
		return keys[m]
	var key := "M%d" % keys.size()
	keys[m] = key
	var info := {}
	if m == null:
		info["kind"] = "none"
	elif m is ShaderMaterial:
		var sm := m as ShaderMaterial
		info["kind"] = "shader"
		info["shader"] = sm.shader.resource_path
		var params := {}
		for u in sm.shader.get_shader_uniform_list():
			params[u.name] = _value(sm.get_shader_parameter(u.name))
		info["params"] = params
	elif m is BaseMaterial3D:
		var bm := m as BaseMaterial3D
		info["kind"] = "standard"
		for p in ["albedo_color", "albedo_texture", "normal_enabled", "normal_texture", "normal_scale",
				"roughness", "roughness_texture", "metallic", "metallic_texture", "ao_texture",
				"orm_texture" if bm is ORMMaterial3D else "metallic_specular", "emission_enabled",
				"emission", "emission_energy_multiplier", "transparency", "cull_mode", "shading_mode",
				"vertex_color_use_as_albedo", "uv1_scale", "uv1_offset", "uv1_triplanar", "uv1_world_triplanar",
				"texture_filter", "refraction_enabled", "clearcoat_enabled"]:
			info[p] = _value(bm.get(p))
	else:
		info["kind"] = m.get_class()
	info["name"] = m.resource_name if m else ""
	data.materials[key] = info
	return key


## One exported material per key, named "<key>x" so a suffix Unreal adds (M1x2) stays readable.
func _named(key: String) -> StandardMaterial3D:
	if not named.has(key):
		var m := StandardMaterial3D.new()
		m.resource_name = key + "x"
		named[key] = m
	return named[key]


func _add_mesh(mi: MeshInstance3D) -> void:
	var src := mi.mesh
	var am := ArrayMesh.new()
	for i in src.get_surface_count():
		var arrays := src.surface_get_arrays(i)
		am.add_surface_from_arrays((src as ArrayMesh).surface_get_primitive_type(i) if src is ArrayMesh else Mesh.PRIMITIVE_TRIANGLES, arrays)
		am.surface_set_material(i, _named(_key(mi.get_active_material(i))))
	var copy := MeshInstance3D.new()
	copy.name = "%s_%d" % [mi.name, shell.get_child_count()]
	copy.mesh = am
	copy.transform = mi.global_transform
	shell.add_child(copy)


## Openings (cells without hp) as rectangles in the panel frame, one per run of a row.
func _openings(d: Destructible) -> Array:
	var rects := []
	for r in d.rows:
		var start := -1
		for c in d.cols + 1:
			var hole := c < d.cols and d.hp[r * d.cols + c] == -1.0
			if hole and start < 0:
				start = c
			elif not hole and start >= 0:
				rects.append([start * d.cell_w, r * d.cell_h, c * d.cell_w, (r + 1) * d.cell_h])
				start = -1
	return rects


func _walk(n: Node) -> void:
	if n is Destructible:
		# Rebuilt by ABrecheWall from its cells: not part of the shell.
		var w := n as Destructible
		data.walls.append({"xf": _xf(w.global_transform), "kind": int(w.kind), "width": w.width, "height": w.height,
			"thickness": w.thickness, "cols": w.cols, "rows": w.rows, "reinforceable": w.reinforceable,
			"material": _key(w._mat), "openings": _openings(w), "name": str(w.name)})
		# The skin is rebuilt by ABrecheWall; the trims hung on the wall (baseboards, casings) stay in the shell.
		for c in n.get_children():
			if c != w._skin:
				_walk(c)
		return
	if n is Door:
		var d := n as Door
		# Closed: the hinge and the leaf as the doorway sets them, whatever the door's state now.
		var closed: Transform3D = d.get_parent().global_transform * Transform3D(d._closed_basis, d.position)
		data.doors.append({"xf": _xf(closed), "width": d.width, "height": d.height,
			"open": d.is_open, "swing": d.swing})
		return
	if n != house and n is Node3D and (n.scene_file_path.ends_with(".glb") or n.scene_file_path.ends_with(".gltf")):
		var tints := []
		for c in n.find_children("*", "MeshInstance3D", true, false):
			var mi := c as MeshInstance3D
			for i in mi.mesh.get_surface_count():
				var o := mi.get_surface_override_material(i)
				if o == null:
					o = mi.material_override
				if o is BaseMaterial3D:
					tints.append({"node": str(n.get_path_to(mi)), "surface": i, "slot": _value(mi.mesh.surface_get_material(i).resource_name if mi.mesh.surface_get_material(i) else ""),
						"color": _value((o as BaseMaterial3D).albedo_color)})
		data.models.append({"src": n.scene_file_path, "xf": _xf((n as Node3D).global_transform),
			"name": str(n.name), "parent": str(n.get_parent().name), "tints": tints})
		return
	if n is GeometryInstance3D and not (n as Node3D).is_visible_in_tree():
		return
	if n is MeshInstance3D and (n as MeshInstance3D).mesh:
		_add_mesh(n)
	elif n is MultiMeshInstance3D:
		var mmi := n as MultiMeshInstance3D
		var mm := mmi.multimesh
		# Patches share one mesh: one glb per mesh.
		if not mm_files.has(mm.mesh):
			mm_files[mm.mesh] = "mm%d" % mm_files.size()
			var holder := MeshInstance3D.new()
			holder.mesh = mm.mesh
			holder.material_override = mmi.material_override
			var wrap := Node3D.new()
			wrap.add_child(holder)
			_write_glb(wrap, OUT + mm_files[mm.mesh] + ".glb")
		var name: String = mm_files[mm.mesh]
		var xfs := []
		for i in mm.instance_count:
			xfs.append(_xf(mmi.global_transform * mm.get_instance_transform(i)))
		data.multimesh.append({"name": name, "material": _key(mmi.material_override), "visibility_end": mmi.visibility_range_end, "instances": xfs})
	elif n is Light3D:
		var l := n as Light3D
		var info := {"type": l.get_class(), "xf": _xf(l.global_transform), "color": _value(l.light_color),
			"energy": l.light_energy, "specular": l.light_specular, "shadow": l.shadow_enabled}
		if l is OmniLight3D:
			info["range"] = (l as OmniLight3D).omni_range
			info["attenuation"] = (l as OmniLight3D).omni_attenuation
		elif l is SpotLight3D:
			info["range"] = (l as SpotLight3D).spot_range
			info["angle"] = (l as SpotLight3D).spot_angle
			info["attenuation"] = (l as SpotLight3D).spot_attenuation
			info["angle_attenuation"] = (l as SpotLight3D).spot_angle_attenuation
		elif l is DirectionalLight3D:
			info["angular_distance"] = l.light_angular_distance
		data.lights.append(info)
	elif n is Decal:
		var dc := n as Decal
		data.decals.append({"xf": _xf(dc.global_transform), "size": _value(dc.size),
			"albedo": _value(dc.texture_albedo), "normal": _value(dc.texture_normal), "orm": _value(dc.texture_orm),
			"modulate": _value(dc.modulate), "albedo_mix": dc.albedo_mix, "fade_upper": dc.upper_fade, "fade_lower": dc.lower_fade})
	for c in n.get_children():
		_walk(c)


func _write_glb(root: Node, path: String) -> void:
	var doc := GLTFDocument.new()
	var st := GLTFState.new()
	var err := doc.append_from_scene(root, st)
	if err == OK:
		err = doc.write_to_filesystem(st, ProjectSettings.globalize_path(path))
	if err != OK:
		push_error("glTF export failed: %s (%d)" % [path, err])
