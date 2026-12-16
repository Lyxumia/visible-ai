extends Node3D
## Internal face-QC studio for MATEO VIEW (neutral warm background, close-up camera).
## Separate from the black-background game scene main.tscn.
##
## Usage:
##   godot --path mateo-view/godot --resolution 800x800 res://qc_face.tscn -- --faceqc=<outdir>
## Writes face_*.png (neutral/smile/blink/brow/mouth shapes + 3/4 + profile) and faceqc_report.json.

const SHOT_SIZE := 800

var _args: Dictionary = {}
var _character: Node3D
var _cam: Camera3D
var _face_meshes: Array[MeshInstance3D] = []
var _shape_names: Dictionary = {}


func _ready() -> void:
	_parse_args()
	# QC scene renders square portrait crops regardless of the game's 800x1280 window setting
	var win := get_window()
	win.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_IGNORE
	win.content_scale_size = Vector2i(SHOT_SIZE, SHOT_SIZE)
	win.size = Vector2i(SHOT_SIZE, SHOT_SIZE)
	_build_studio()
	_character = get_node_or_null("Character") as Node3D
	if _character == null:
		push_error("Character missing in qc_face.tscn")
		get_tree().quit(1)
		return
	_setup_materials()
	_collect_face_meshes()
	if _args.has("faceqc"):
		_run_faceqc.call_deferred(str(_args["faceqc"]))
	else:
		get_tree().quit(0)


func _parse_args() -> void:
	for raw in OS.get_cmdline_user_args():
		if not raw.begins_with("--"):
			continue
		var body := raw.substr(2)
		var eq := body.find("=")
		if eq >= 0:
			_args[body.substr(0, eq)] = body.substr(eq + 1)
		else:
			_args[body] = "1"


func _build_studio() -> void:
	var we := WorldEnvironment.new()
	var env := Environment.new()
	env.background_mode = Environment.BG_COLOR
	env.background_color = Color(0.56, 0.48, 0.38, 1.0)
	env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	env.ambient_light_color = Color(0.88, 0.84, 0.78)
	env.ambient_light_energy = 0.30
	env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	env.tonemap_mode = Environment.TONE_MAPPER_AGX
	env.tonemap_exposure = 0.95
	env.tonemap_white = 1.0
	we.environment = env
	add_child(we)

	# warm matte backdrop catching the same key/fill as the character (neutral QC only)
	var backdrop := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(3.2, 3.2)
	var bmat := StandardMaterial3D.new()
	bmat.albedo_color = Color(0.54, 0.46, 0.36)
	bmat.roughness = 0.96
	bmat.metallic_specular = 0.0
	quad.material = bmat
	backdrop.mesh = quad
	backdrop.position = Vector3(0.0, 1.55, -0.55)
	backdrop.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(backdrop)

	_add_light("QCKey", Vector3(-2.25, 2.75, 3.0), Vector3(0.0, 1.36, 0.0),
		Color(1.0, 0.89, 0.78), 1.64, 0.66)
	_add_light("QCFill", Vector3(2.3, 1.55, 1.7), Vector3(0.0, 1.20, 0.0),
		Color(0.76, 0.84, 1.0), 0.36, 0.22)
	_add_light("QCRim", Vector3(1.4, 2.1, -2.0), Vector3(0.0, 1.45, 0.0),
		Color(1.0, 0.76, 0.54), 0.74, 0.40)

	_cam = Camera3D.new()
	_cam.near = 0.05
	_cam.far = 20.0
	_cam.fov = 13.4
	add_child(_cam)
	_cam.current = true
	_apply_view("front")


func _add_light(node_name: String, from_pos: Vector3, target: Vector3, color: Color, energy: float, specular: float) -> DirectionalLight3D:
	var light := DirectionalLight3D.new()
	light.name = node_name
	add_child(light)
	light.look_at_from_position(from_pos, target, Vector3.UP)
	light.light_color = color
	light.light_energy = energy
	light.light_specular = specular
	light.shadow_enabled = false
	return light


func _apply_view(mode: String) -> void:
	if _cam == null:
		return
	match mode:
		"tq":
			_cam.fov = 13.8
			_cam.look_at_from_position(Vector3(0.98, 1.72, 1.52), Vector3(0.025, 1.685, 0.11), Vector3.UP)
		"side":
			_cam.fov = 13.8
			_cam.look_at_from_position(Vector3(1.80, 1.71, 0.10), Vector3(0.0, 1.69, 0.05), Vector3.UP)
		_:
			_cam.fov = 13.4
			_cam.look_at_from_position(Vector3(0.0, 1.695, 1.80), Vector3(0.0, 1.685, 0.12), Vector3.UP)


func _setup_materials() -> void:
	for node in _character.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi.mesh == null:
			continue
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for surf in range(mi.mesh.get_surface_count()):
			var mat := mi.get_active_material(surf) as StandardMaterial3D
			if mat == null:
				continue
			mat.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
			match mat.resource_name:
				"M_Body_Skin":
					mat.roughness = 1.0 if mat.roughness_texture != null else 0.58
					mat.metallic_specular = 0.34
					mat.cull_mode = BaseMaterial3D.CULL_BACK
					mat.albedo_color = Color(1.0, 0.97, 0.94)
				"M_Eyes":
					mat.roughness = 0.12
					mat.metallic_specular = 0.66
					mat.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
					mat.albedo_color = Color(1.0, 0.98, 0.95)
				"M_Eyebrows":
					mat.roughness = 0.82
					mat.metallic_specular = 0.08
					mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
					mat.alpha_scissor_threshold = 0.20
					mat.cull_mode = BaseMaterial3D.CULL_DISABLED
				"M_Hair":
					mat.roughness = 0.62
					mat.metallic_specular = 0.22
					mat.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
					mat.cull_mode = BaseMaterial3D.CULL_BACK
				"M_Hair_Base":
					mat.roughness = 0.88
					mat.metallic_specular = 0.08
					mat.cull_mode = BaseMaterial3D.CULL_BACK
				"M_Mouth":
					mat.roughness = 0.78
					mat.metallic_specular = 0.16
					mat.cull_mode = BaseMaterial3D.CULL_BACK
				"M_TankTop":
					mat.roughness = 0.93
					mat.metallic_specular = 0.10
					mat.cull_mode = BaseMaterial3D.CULL_DISABLED
				"M_Shorts":
					mat.roughness = 0.90
					mat.metallic_specular = 0.10
					mat.cull_mode = BaseMaterial3D.CULL_DISABLED
			mat.vertex_color_use_as_albedo = false


func _collect_face_meshes() -> void:
	_face_meshes.clear()
	_shape_names.clear()
	for node in _character.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi == null or mi.mesh == null:
			continue
		if mi.find_blend_shape_by_name("identity_mateo") >= 0 or mi.find_blend_shape_by_name("blink_L") >= 0 \
				or mi.find_blend_shape_by_name("smile_L") >= 0 or mi.find_blend_shape_by_name("brow_up_L") >= 0 \
				or mi.find_blend_shape_by_name("jaw_open") >= 0:
			_face_meshes.append(mi)
			var names: Array[String] = []
			for idx in range(mi.mesh.get_blend_shape_count()):
				names.append(str(mi.mesh.get_blend_shape_name(idx)))
			_shape_names[mi.name] = names


func _reset_shapes() -> void:
	for mi in _face_meshes:
		for idx in range(mi.mesh.get_blend_shape_count()):
			var sname := str(mi.mesh.get_blend_shape_name(idx))
			mi.set_blend_shape_value(idx, 1.0 if sname == "identity_mateo" else 0.0)


func _apply_shapes(shapes: Dictionary) -> void:
	for key in shapes.keys():
		var value := clampf(float(shapes[key]), 0.0, 1.0)
		for mi in _face_meshes:
			var idx := mi.find_blend_shape_by_name(str(key))
			if idx >= 0:
				mi.set_blend_shape_value(idx, value)


func _wait_frames(n: int) -> void:
	for _i in range(n):
		await get_tree().process_frame


func _capture(path: String) -> Dictionary:
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	var ok := img.save_png(path)
	return {"ok": ok == OK, "size": [img.get_width(), img.get_height()]}


func _run_faceqc(out_dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(out_dir)
	var shots: Array = [
		{"name": "front_neutral", "view": "front", "shapes": {}},
		{"name": "front_smile", "view": "front", "shapes": {"smile_L": 0.75, "smile_R": 0.75}},
		{"name": "front_smile_full", "view": "front", "shapes": {"smile_L": 1.0, "smile_R": 1.0}},
		{"name": "front_blink", "view": "front", "shapes": {"smile_L": 0.75, "smile_R": 0.75, "blink_L": 1.0, "blink_R": 1.0}},
		{"name": "front_wink_L", "view": "front", "shapes": {"smile_L": 0.75, "smile_R": 0.75, "blink_L": 1.0}},
		{"name": "front_brow_up", "view": "front", "shapes": {"brow_up_L": 1.0, "brow_up_R": 1.0}},
		{"name": "front_jaw_open", "view": "front", "shapes": {"jaw_open": 1.0}},
		{"name": "front_jaw_open_smile", "view": "front", "shapes": {"smile_L": 0.75, "smile_R": 0.75, "jaw_open": 0.8}},
		{"name": "front_mouth_wide", "view": "front", "shapes": {"mouth_wide": 1.0}},
		{"name": "front_mouth_round", "view": "front", "shapes": {"mouth_round": 1.0}},
		{"name": "front_jaw_wide", "view": "front", "shapes": {"jaw_open": 0.75, "mouth_wide": 0.8}},
		{"name": "front_smile_blink", "view": "front", "shapes": {"smile_L": 0.75, "smile_R": 0.75, "blink_L": 0.7, "blink_R": 0.7}},
		{"name": "tq_smile", "view": "tq", "shapes": {"smile_L": 0.75, "smile_R": 0.75}},
		{"name": "tq_neutral", "view": "tq", "shapes": {}},
		{"name": "profile_neutral", "view": "side", "shapes": {}},
	]
	await _wait_frames(6)
	var report := {
		"engine": Engine.get_version_info().get("string", ""),
		"renderer_method": ProjectSettings.get_setting("rendering/renderer/rendering_method", "?"),
		"viewport": [SHOT_SIZE, SHOT_SIZE],
		"shape_names": _shape_names,
		"captures": {},
	}
	for shot in shots:
		var sname := str(shot["name"])
		_reset_shapes()
		_apply_shapes(shot["shapes"])
		_apply_view(str(shot["view"]))
		await _wait_frames(3)
		report["captures"][sname] = await _capture(out_dir.path_join("face_%s.png" % sname))
		report["captures"][sname]["view"] = str(shot["view"])
		report["captures"][sname]["shapes"] = shot["shapes"]
	var f := FileAccess.open(out_dir.path_join("faceqc_report.json"), FileAccess.WRITE)
	if f != null:
		f.store_string(JSON.stringify(report, "  "))
		f.close()
	print("FACEQC_RESULT ", JSON.stringify({"captures": report["captures"].size(), "shape_names": _shape_names}))
	get_tree().quit(0)
