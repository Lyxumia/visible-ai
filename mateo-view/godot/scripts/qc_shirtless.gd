extends Node3D
## Internal shirtless / arms-behind-head QC studio (neutral warm backdrop).
## Uses the separate shirtless GLB (no Mateo_TankTop) and renders Idle plus
## the ArmsBehindHead pose so chest, belly/pubic trail and armpit hair are visible.
##
## Usage:
##   godot --path mateo-view/godot --resolution 800x1280 res://qc_shirtless.tscn -- --shirtlessqc=<outdir>

const OUT_W := 800
const OUT_H := 1280

var _args: Dictionary = {}
var _character: Node3D
var _cam: Camera3D
var _anim: AnimationPlayer


func _ready() -> void:
	_parse_args()
	_build_studio()
	_character = get_node_or_null("Character") as Node3D
	if _character == null:
		push_error("Character missing in qc_shirtless.tscn")
		get_tree().quit(1)
		return
	_setup_materials()
	_apply_face_shapes()
	_anim = _character.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if _args.has("shirtlessqc"):
		_run_shirtlessqc.call_deferred(str(_args["shirtlessqc"]))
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
	var win := get_window()
	win.content_scale_aspect = Window.CONTENT_SCALE_ASPECT_KEEP
	win.content_scale_size = Vector2i(OUT_W, OUT_H)
	win.size = Vector2i(OUT_W, OUT_H)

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

	var backdrop := MeshInstance3D.new()
	var quad := QuadMesh.new()
	quad.size = Vector2(3.6, 4.2)
	var bmat := StandardMaterial3D.new()
	bmat.albedo_color = Color(0.54, 0.46, 0.36)
	bmat.roughness = 0.96
	bmat.metallic_specular = 0.0
	quad.material = bmat
	backdrop.mesh = quad
	backdrop.position = Vector3(0.0, 1.15, -0.65)
	backdrop.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	add_child(backdrop)

	_add_light("QSKey", Vector3(-2.25, 2.75, 3.0), Vector3(0.0, 1.25, 0.0),
		Color(1.0, 0.89, 0.78), 1.72, 0.66)
	_add_light("QSFill", Vector3(2.3, 1.55, 1.7), Vector3(0.0, 1.15, 0.0),
		Color(0.76, 0.84, 1.0), 0.42, 0.22)
	_add_light("QSRim", Vector3(1.4, 2.1, -2.0), Vector3(0.0, 1.35, 0.0),
		Color(1.0, 0.76, 0.54), 0.74, 0.40)

	_cam = Camera3D.new()
	_cam.near = 0.05
	_cam.far = 30.0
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
			_cam.fov = 30.0
			_cam.look_at_from_position(Vector3(2.25, 1.05, 3.35), Vector3(0.0, 0.95, 0.0), Vector3.UP)
		"side":
			_cam.fov = 30.0
			_cam.look_at_from_position(Vector3(3.95, 1.0, 0.05), Vector3(0.0, 0.95, 0.0), Vector3.UP)
		"back":
			_cam.fov = 30.0
			_cam.look_at_from_position(Vector3(0.0, 1.0, -3.95), Vector3(0.0, 0.95, 0.0), Vector3.UP)
		"upper":
			_cam.fov = 30.0
			_cam.look_at_from_position(Vector3(0.0, 1.58, 3.05), Vector3(0.0, 1.52, 0.0), Vector3.UP)
		"upper_tq":
			_cam.fov = 30.0
			_cam.look_at_from_position(Vector3(1.35, 1.58, 2.75), Vector3(0.0, 1.52, 0.0), Vector3.UP)
		_:
			_cam.fov = 30.0
			_cam.look_at_from_position(Vector3(0.0, 1.0, 3.95), Vector3(0.0, 0.95, 0.0), Vector3.UP)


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
					mat.metallic_specular = 0.44
					mat.cull_mode = BaseMaterial3D.CULL_BACK
					mat.albedo_color = Color(1.0, 0.96, 0.92)
				"M_Eyes":
					mat.roughness = 0.08
					mat.metallic_specular = 0.86
					mat.transparency = BaseMaterial3D.TRANSPARENCY_DISABLED
					mat.albedo_color = Color(1.0, 0.98, 0.95)
				"M_Eyebrows":
					mat.roughness = 0.88
					mat.metallic_specular = 0.08
					mat.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA_SCISSOR
					mat.alpha_scissor_threshold = 0.15
					mat.cull_mode = BaseMaterial3D.CULL_DISABLED
				"M_Hair":
					mat.roughness = 0.48
					mat.metallic_specular = 0.34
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
				"M_Shorts":
					mat.roughness = 0.90
					mat.metallic_specular = 0.10
					mat.cull_mode = BaseMaterial3D.CULL_DISABLED
			mat.vertex_color_use_as_albedo = false


func _apply_face_shapes() -> void:
	for node in _character.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi == null or mi.mesh == null:
			continue
		for idx in range(mi.mesh.get_blend_shape_count()):
			var sname := str(mi.mesh.get_blend_shape_name(idx))
			var value := 1.0 if sname == "identity_mateo" else 0.0
			if sname == "smile_L" or sname == "smile_R":
				value = 0.75
			mi.set_blend_shape_value(idx, value)


func _wait_frames(n: int) -> void:
	for _i in range(n):
		await get_tree().process_frame


func _capture(path: String) -> Dictionary:
	await RenderingServer.frame_post_draw
	var img := get_viewport().get_texture().get_image()
	var ok := img.save_png(path)
	return {"ok": ok == OK, "size": [img.get_width(), img.get_height()]}


func _set_pose(anim_name: String, time_s: float = 0.0) -> bool:
	if _anim == null or not _anim.has_animation(anim_name):
		return false
	_anim.play(anim_name)
	_anim.seek(time_s, true)
	_anim.pause()
	return true


func _run_shirtlessqc(out_dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(out_dir)
	var shots: Array = [
		["shirtless_idle_front", "Idle", "front"],
		["shirtless_idle_tq", "Idle", "tq"],
		["shirtless_idle_side", "Idle", "side"],
		["shirtless_idle_back", "Idle", "back"],
		["shirtless_arms_behind_head_front", "ArmsBehindHead", "front"],
		["shirtless_arms_behind_head_tq", "ArmsBehindHead", "tq"],
		["shirtless_arms_behind_head_side", "ArmsBehindHead", "side"],
		["shirtless_arms_behind_head_upper", "ArmsBehindHead", "upper"],
		["shirtless_arms_behind_head_upper_tq", "ArmsBehindHead", "upper_tq"],
	]
	await _wait_frames(6)
	var anim_names: Array = []
	if _anim != null:
		for a in _anim.get_animation_list():
			anim_names.append(str(a))
	var report := {
		"engine": Engine.get_version_info().get("string", ""),
		"renderer_method": ProjectSettings.get_setting("rendering/renderer/rendering_method", "?"),
		"animations": anim_names,
		"captures": {},
	}
	for shot in shots:
		var name := str(shot[0])
		var anim_name := str(shot[1])
		var view := str(shot[2])
		_set_pose(anim_name, 0.0)
		_apply_view(view)
		await _wait_frames(4)
		report["captures"][name] = await _capture(out_dir.path_join(name + ".png"))
	var f := FileAccess.open(out_dir.path_join("shirtlessqc_report.json"), FileAccess.WRITE)
	if f != null:
		f.store_string(JSON.stringify(report, "  "))
		f.close()
	print("SHIRTLESSQC_RESULT ", JSON.stringify(report["captures"]))
	get_tree().quit(0)
