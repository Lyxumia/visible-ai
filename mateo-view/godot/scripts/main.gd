extends Node3D
## MATEO VIEW – interactive Godot test scene (FYD-09: 800 x 1280, black background).
##
## Controls: SPACE / ENTER / W / left click / touch -> wave animation.
## CLI test hooks (after `--`):
##   --autotest=<dir>   run key-trigger + screenshot self test, write autotest.json
##   --benchmark=<dir>  measure real frame times (vsync off, uncapped), write benchmark.json
##   --capture=<dir>    save one screenshot (use with --view=full|bust)

const VIEWPORT_W := 800
const VIEWPORT_H := 1280
const IDLE_ANIM := "Idle"
const WAVE_ANIM := "Wave"
const WAVE_BLEND_IN := 0.22
const WAVE_BLEND_OUT := 0.30

var _anim: AnimationPlayer
var _character: Node3D
var _camera: Camera3D
var _hint: Label
var _hint_tween: Tween
var _env: Environment
var _args: Dictionary = {}
var _state := "idle"
var _wave_count := 0
var _last_finished := ""
var _materials_found: Array[String] = []
var _face_meshes: Array[MeshInstance3D] = []
var _blink_rng := RandomNumberGenerator.new()
var _next_blink := 2.9
var _blink_t := -1.0
var _smile_current := 0.82
const SMILE_IDLE := 0.75
const SMILE_WAVE := 0.90
const BLINK_DURATION := 0.19


func _ready() -> void:
	_parse_args()
	_build_stage()
	_setup_character()
	_blink_rng.seed = 1701
	_setup_animations()
	_setup_ui()
	var view := str(_args.get("view", "full"))
	_apply_view(view)
	# normal interactive run: fixed 30 fps cadence (target device frame budget)
	if not (_args.has("autotest") or _args.has("benchmark") or _args.has("capture")):
		Engine.max_fps = 30
	if _args.has("autotest"):
		_run_autotest.call_deferred(str(_args["autotest"]))
	elif _args.has("benchmark"):
		_run_benchmark.call_deferred(str(_args["benchmark"]))
	elif _args.has("capture"):
		_run_capture.call_deferred(str(_args["capture"]))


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


# --------------------------------------------------------------------------- stage
func _build_stage() -> void:
	var we := WorldEnvironment.new()
	we.name = "WorldEnvironment"
	_env = Environment.new()
	_env.background_mode = Environment.BG_COLOR
	_env.background_color = Color(0.0, 0.0, 0.0, 1.0)
	_env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
	_env.ambient_light_color = Color(0.76, 0.80, 0.92)
	_env.ambient_light_energy = 0.18
	_env.reflected_light_source = Environment.REFLECTION_SOURCE_DISABLED
	_env.tonemap_mode = Environment.TONE_MAPPER_AGX
	_env.tonemap_exposure = 1.0
	_env.tonemap_white = 1.0
	we.environment = _env
	add_child(we)

	# Four cheap, shadowless directional lights. Strong warm key from camera-left/above
	# (the master portrait's window-light side), soft cool fill, warm/cool rims on black.
	_add_light("KeyLight", Vector3(-2.25, 2.8, 3.10), Vector3(0.0, 1.30, 0.0),
		Color(1.0, 0.85, 0.70), 2.15, 0.78)
	_add_light("FillLight", Vector3(2.6, 1.55, 2.15), Vector3(0.0, 1.15, 0.0),
		Color(0.72, 0.82, 1.0), 0.32, 0.20)
	_add_light("RimLightWarm", Vector3(1.6, 2.4, -2.2), Vector3(0.0, 1.42, 0.0),
		Color(1.0, 0.70, 0.45), 1.35, 0.55)
	_add_light("RimLightCool", Vector3(-1.9, 1.9, -1.7), Vector3(0.0, 1.20, 0.0),
		Color(0.62, 0.76, 1.0), 0.38, 0.30)

	_camera = Camera3D.new()
	_camera.name = "Camera3D"
	_camera.near = 0.05
	_camera.far = 30.0
	add_child(_camera)
	_camera.current = true


func _add_light(node_name: String, from_pos: Vector3, target: Vector3, color: Color, energy: float, specular: float = 0.5) -> void:
	var light := DirectionalLight3D.new()
	light.name = node_name
	add_child(light)
	light.look_at_from_position(from_pos, target, Vector3.UP)
	light.light_color = color
	light.light_energy = energy
	light.light_specular = specular
	light.shadow_enabled = false
	light.directional_shadow_mode = DirectionalLight3D.SHADOW_ORTHOGONAL


func _apply_view(mode: String) -> void:
	if _camera == null:
		return
	if _hint != null:
		_hint.visible = (mode == "full" or mode == "wide")
	if mode == "bust":
		_camera.fov = 28.5
		_camera.look_at_from_position(Vector3(0.055, 1.475, 1.78), Vector3(0.055, 1.455, 0.0), Vector3.UP)
	elif mode == "wide":
		_camera.fov = 31.0
		_camera.look_at_from_position(Vector3(0.0, 1.04, 4.25), Vector3(0.0, 0.96, 0.0), Vector3.UP)
	else:
		# default full-body portrait framing calibrated for 800 x 1280
		_camera.fov = 31.0
		_camera.look_at_from_position(Vector3(0.0, 1.03, 4.16), Vector3(0.0, 0.945, 0.0), Vector3.UP)


# ----------------------------------------------------------------------- character
func _setup_character() -> void:
	_character = get_node_or_null("Character") as Node3D
	if _character == null:
		push_error("Character (mateo_view.glb) is missing from main.tscn")
		return
	for node in _character.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		mi.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		mi.gi_mode = GeometryInstance3D.GI_MODE_DISABLED
		var mesh := mi.mesh
		if mesh == null:
			continue
		for surf in range(mesh.get_surface_count()):
			var mat := mi.get_active_material(surf) as StandardMaterial3D
			if mat == null:
				continue
			if not _materials_found.has(mat.resource_name):
				_materials_found.append(mat.resource_name)
			# cheap, crisp textures for a small mobile GPU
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
				"M_TankTop":
					mat.roughness = 0.93
					mat.metallic_specular = 0.10
					mat.cull_mode = BaseMaterial3D.CULL_DISABLED
					if mat.normal_enabled:
						mat.normal_scale = 0.45
				"M_Shorts":
					mat.roughness = 0.90
					mat.metallic_specular = 0.10
					mat.cull_mode = BaseMaterial3D.CULL_DISABLED
					if mat.normal_enabled:
						mat.normal_scale = 0.45
			# albedo is baked in sRGB textures; no vertex colours are used
			mat.vertex_color_use_as_albedo = false
	_setup_face_shapes()


func _setup_face_shapes() -> void:
	_face_meshes.clear()
	for node in _character.find_children("*", "MeshInstance3D", true, false):
		var mi := node as MeshInstance3D
		if mi == null:
			continue
		if mi.find_blend_shape_by_name("identity_mateo") >= 0 or mi.find_blend_shape_by_name("blink_L") >= 0 \
				or mi.find_blend_shape_by_name("smile_L") >= 0 or mi.find_blend_shape_by_name("brow_up_L") >= 0 \
				or mi.find_blend_shape_by_name("jaw_open") >= 0:
			_face_meshes.append(mi)
	# the identity sculpt must always be active; expression keys start at 0
	_set_face_shape("identity_mateo", 1.0)
	_smile_current = SMILE_IDLE
	_apply_smile(_smile_current)
	_set_face_shape("blink_L", 0.0)
	_set_face_shape("blink_R", 0.0)


func _set_face_shape(shape_name: StringName, value: float) -> void:
	for mi in _face_meshes:
		var idx := mi.find_blend_shape_by_name(shape_name)
		if idx >= 0:
			mi.set_blend_shape_value(idx, clampf(value, 0.0, 1.0))


func _apply_smile(value: float) -> void:
	_set_face_shape("smile_L", value)
	_set_face_shape("smile_R", value)


func _process(delta: float) -> void:
	if _smile_current != SMILE_IDLE and _smile_current != SMILE_WAVE:
		pass
	var smile_target := SMILE_WAVE if _state == "wave" else SMILE_IDLE
	_smile_current = move_toward(_smile_current, smile_target, delta * 0.9)
	_apply_smile(_smile_current)
	if _state == "idle" and _face_meshes.size() > 0:
		_next_blink -= delta
		if _next_blink <= 0.0 and _blink_t < 0.0:
			_blink_t = 0.0
			_next_blink = _blink_rng.randf_range(3.0, 5.2)
		if _blink_t >= 0.0:
			_blink_t += delta
			if _blink_t <= BLINK_DURATION:
				var b := sin(clampf(_blink_t / BLINK_DURATION, 0.0, 1.0) * PI)
				_set_face_shape("blink_L", b)
				_set_face_shape("blink_R", b)
			else:
				_blink_t = -1.0
				_set_face_shape("blink_L", 0.0)
				_set_face_shape("blink_R", 0.0)
	elif _blink_t >= 0.0:
		_blink_t = -1.0
		_set_face_shape("blink_L", 0.0)
		_set_face_shape("blink_R", 0.0)


func _setup_animations() -> void:
	_anim = _character.find_child("AnimationPlayer", true, false) as AnimationPlayer
	if _anim == null:
		push_error("AnimationPlayer missing in imported mateo_view.glb")
		return
	for anim_name in _anim.get_animation_list():
		var anim := _anim.get_animation(anim_name)
		if anim == null:
			continue
		if anim_name == IDLE_ANIM:
			anim.loop_mode = Animation.LOOP_LINEAR
		elif anim_name == WAVE_ANIM:
			anim.loop_mode = Animation.LOOP_NONE
	_anim.animation_finished.connect(_on_animation_finished)
	if _anim.has_animation(IDLE_ANIM):
		_anim.play(IDLE_ANIM)
		_anim.seek(0.0, true)


func _setup_ui() -> void:
	_hint = get_node_or_null("UI/Hint") as Label
	if _hint != null:
		_hint.modulate = Color(1, 1, 1, 1)


func _on_animation_finished(anim_name: StringName) -> void:
	_last_finished = str(anim_name)
	if str(anim_name) == WAVE_ANIM and _state == "wave":
		_state = "idle"
		if _anim != null and _anim.has_animation(IDLE_ANIM):
			_anim.play(IDLE_ANIM, WAVE_BLEND_OUT)


# --------------------------------------------------------------------------- input
func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey:
		var ke := event as InputEventKey
		if ke.pressed and not ke.echo and (ke.keycode == KEY_SPACE or ke.keycode == KEY_ENTER \
				or ke.keycode == KEY_KP_ENTER or ke.keycode == KEY_W or ke.physical_keycode == KEY_SPACE):
			if trigger_wave():
				get_viewport().set_input_as_handled()
	elif event is InputEventScreenTouch:
		var st := event as InputEventScreenTouch
		if st.pressed and trigger_wave():
			get_viewport().set_input_as_handled()
	elif event is InputEventMouseButton:
		var mb := event as InputEventMouseButton
		if mb.pressed and mb.button_index == MOUSE_BUTTON_LEFT and trigger_wave():
			get_viewport().set_input_as_handled()


# Public, testable wave trigger (also used by keyboard / touch input above).
func trigger_wave() -> bool:
	if _anim == null or not _anim.has_animation(WAVE_ANIM):
		return false
	if _state == "wave":
		return false
	_state = "wave"
	_wave_count += 1
	_anim.play(WAVE_ANIM, WAVE_BLEND_IN)
	_dim_hint_during_wave()
	return true


func _dim_hint_during_wave() -> void:
	if _hint == null:
		return
	if _hint_tween != null and _hint_tween.is_valid():
		_hint_tween.kill()
	_hint_tween = create_tween()
	_hint_tween.tween_property(_hint, "modulate:a", 0.28, 0.25)
	_hint_tween.tween_interval(2.4)
	_hint_tween.tween_property(_hint, "modulate:a", 1.0, 0.5)


# ------------------------------------------------------------------ test utilities
func _wait(seconds: float) -> void:
	var t0 := Time.get_ticks_usec()
	var target := int(seconds * 1_000_000.0)
	while Time.get_ticks_usec() - t0 < target:
		await get_tree().process_frame


func _send_key(keycode: int) -> void:
	var ev := InputEventKey.new()
	ev.keycode = keycode
	ev.physical_keycode = keycode
	ev.pressed = true
	Input.parse_input_event(ev)
	await get_tree().process_frame
	await get_tree().process_frame
	var up := InputEventKey.new()
	up.keycode = keycode
	up.physical_keycode = keycode
	up.pressed = false
	Input.parse_input_event(up)
	await get_tree().process_frame


func _capture_png(path: String) -> Dictionary:
	await RenderingServer.frame_post_draw
	var tex := get_viewport().get_texture()
	var img := tex.get_image()
	var ok := img.save_png(path)
	var corner := img.get_pixel(4, 4)
	var corner2 := img.get_pixel(img.get_width() - 5, 4)
	return {
		"ok": ok == OK,
		"size": [img.get_width(), img.get_height()],
		"corner_tl": [corner.r8, corner.g8, corner.b8],
		"corner_tr": [corner2.r8, corner2.g8, corner2.b8],
	}


func _viewport_info() -> Dictionary:
	return {
		"window_size": [DisplayServer.window_get_size().x, DisplayServer.window_get_size().y],
		"screen_size": [DisplayServer.screen_get_size().x, DisplayServer.screen_get_size().y],
		"viewport_visible_rect": [int(round(get_viewport().get_visible_rect().size.x)), int(round(get_viewport().get_visible_rect().size.y))],
		"render_size": [int(round(get_viewport().get_visible_rect().size.x * 1.0)), int(round(get_viewport().get_visible_rect().size.y * 1.0))],
		"engine": Engine.get_version_info().get("string", ""),
		"renderer_method": ProjectSettings.get_setting("rendering/renderer/rendering_method", "?"),
		"video_adapter": RenderingServer.get_video_adapter_name(),
		"video_api": RenderingServer.get_video_adapter_api_version(),
		"cpu": OS.get_processor_name(),
		"cpu_threads": OS.get_processor_count(),
		"os": OS.get_name(),
		"max_fps_setting": Engine.max_fps,
	}


func _run_autotest(out_dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(out_dir)
	Engine.max_fps = 30
	var report := _viewport_info()
	report["character_found"] = _character != null
	report["animation_player"] = _anim != null
	report["materials"] = _materials_found
	report["animations"] = []
	report["animation_lengths"] = {}
	report["face_meshes"] = _face_meshes.size()
	report["face_shapes"] = {}
	for mi in _face_meshes:
		for sname in ["identity_mateo", "blink_L", "blink_R", "smile_L", "smile_R", "brow_up_L", "brow_up_R", "jaw_open", "mouth_wide", "mouth_round"]:
			var si := mi.find_blend_shape_by_name(sname)
			if si >= 0:
				report["face_shapes"][sname] = true
	if _anim != null:
		for a in _anim.get_animation_list():
			report["animations"].append(str(a))
			var an := _anim.get_animation(a)
			if an != null:
				report["animation_lengths"][str(a)] = an.length
	report["wave_count_initial"] = _wave_count
	report["current_initial"] = str(_anim.current_animation) if _anim != null else ""
	report["shots"] = {}

	await _wait(0.9)
	report["shots"]["idle_full"] = await _capture_png(out_dir.path_join("godot_idle_full.png"))

	# Trigger via the real key-input pipeline.
	await _send_key(KEY_SPACE)
	await _wait(0.05)
	report["after_space"] = {
		"state": _state,
		"wave_count": _wave_count,
		"current_animation": str(_anim.current_animation) if _anim != null else "",
	}
	await _wait(1.00)
	report["shots"]["wave_a"] = await _capture_png(out_dir.path_join("godot_wave_a.png"))
	await _wait(0.28)
	report["shots"]["wave_b"] = await _capture_png(out_dir.path_join("godot_wave_b.png"))

	var t0 := Time.get_ticks_msec()
	while _state == "wave" and Time.get_ticks_msec() - t0 < 6000:
		await get_tree().process_frame
	report["wave_duration_observed_ms"] = Time.get_ticks_msec() - t0
	await _wait(0.55)
	report["after_wave"] = {
		"state": _state,
		"wave_count": _wave_count,
		"current_animation": str(_anim.current_animation) if _anim != null else "",
		"last_finished": _last_finished,
	}
	report["shots"]["idle_after"] = await _capture_png(out_dir.path_join("godot_idle_after.png"))

	# Second trigger path: ENTER key, verify re-trigger after returning to idle.
	await _send_key(KEY_ENTER)
	await _wait(0.10)
	report["after_enter"] = {
		"state": _state,
		"wave_count": _wave_count,
		"current_animation": str(_anim.current_animation) if _anim != null else "",
	}
	await _wait(0.55)
	report["shots"]["wave_peak"] = await _capture_png(out_dir.path_join("godot_wave_peak.png"))
	# wait for completion again
	t0 = Time.get_ticks_msec()
	while _state == "wave" and Time.get_ticks_msec() - t0 < 6000:
		await get_tree().process_frame
	await _wait(0.40)
	report["after_enter_wave"] = {
		"state": _state,
		"wave_count": _wave_count,
		"current_animation": str(_anim.current_animation) if _anim != null else "",
	}

	var shots_ok := true
	for k in report["shots"].keys():
		var s: Dictionary = report["shots"][k]
		if not s.get("ok", false) or s["size"][0] != VIEWPORT_W or s["size"][1] != VIEWPORT_H:
			shots_ok = false
		var c: Array = s["corner_tl"]
		if c[0] > 2 or c[1] > 2 or c[2] > 2:
			shots_ok = false
	report["checks"] = {
		"shots_800x1280_and_black": shots_ok,
		"space_triggered_wave": report["after_space"]["state"] == "wave" and report["after_space"]["wave_count"] == 1,
		"wave_finished_to_idle": report["after_wave"]["state"] == "idle",
		"enter_triggered_second_wave": report["after_enter"]["state"] == "wave" and report["after_enter"]["wave_count"] == 2,
		"second_wave_finished_to_idle": report["after_enter_wave"]["state"] == "idle",
	}
	var all_ok: bool = bool(shots_ok and report["character_found"] and report["animation_player"]
		and report["checks"]["space_triggered_wave"] and report["checks"]["wave_finished_to_idle"]
		and report["checks"]["enter_triggered_second_wave"] and report["checks"]["second_wave_finished_to_idle"])
	report["passed"] = all_ok
	var f := FileAccess.open(out_dir.path_join("autotest.json"), FileAccess.WRITE)
	if f != null:
		f.store_string(JSON.stringify(report, "  "))
		f.close()
	print("AUTOTEST_RESULT ", JSON.stringify(report))
	get_tree().quit(0 if all_ok else 1)


func _run_capture(out_dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(out_dir)
	var info := _viewport_info()
	await _wait(0.9)
	var view := str(_args.get("view", "full"))
	var shot := await _capture_png(out_dir.path_join("godot_%s_idle.png" % view))
	info["shot"] = shot
	var f := FileAccess.open(out_dir.path_join("capture_%s.json" % view), FileAccess.WRITE)
	if f != null:
		f.store_string(JSON.stringify(info, "  "))
		f.close()
	print("CAPTURE_RESULT ", JSON.stringify(info))
	get_tree().quit(0)


func _percentile(sorted: Array, p: float) -> float:
	if sorted.is_empty():
		return 0.0
	var idx := int(round((sorted.size() - 1) * p))
	return float(sorted[clampi(idx, 0, sorted.size() - 1)])


func _run_benchmark(out_dir: String) -> void:
	DirAccess.make_dir_recursive_absolute(out_dir)
	Engine.max_fps = 0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	await _wait(1.0)
	# trigger a wave during the measurement window so the full animation path is sampled
	trigger_wave()
	var times: Array[float] = []
	var t_start := Time.get_ticks_usec()
	var prev := t_start
	var duration_us := 6_000_000
	while Time.get_ticks_usec() - t_start < duration_us:
		await get_tree().process_frame
		var now := Time.get_ticks_usec()
		times.append(float(now - prev) / 1000.0)
		prev = now
	var elapsed_s := float(Time.get_ticks_usec() - t_start) / 1_000_000.0
	var sorted := times.duplicate()
	sorted.sort()
	var total_ms := 0.0
	for v in times:
		total_ms += v
	var avg_ms := total_ms / maxf(1.0, float(times.size()))
	var info := _viewport_info()
	info["benchmark"] = {
		"duration_s": elapsed_s,
		"frames": times.size(),
		"fps_avg": float(times.size()) / elapsed_s,
		"frame_ms_avg": avg_ms,
		"frame_ms_min": sorted[0] if not sorted.is_empty() else 0.0,
		"frame_ms_p50": _percentile(sorted, 0.50),
		"frame_ms_p95": _percentile(sorted, 0.95),
		"frame_ms_p99": _percentile(sorted, 0.99),
		"frame_ms_max": sorted[sorted.size() - 1] if not sorted.is_empty() else 0.0,
		"vsync_mode": DisplayServer.window_get_vsync_mode(),
		"engine_max_fps": Engine.max_fps,
		"rendering_method": ProjectSettings.get_setting("rendering/renderer/rendering_method", "?"),
		"draw_calls": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_DRAW_CALLS_IN_FRAME),
		"objects": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_OBJECTS_IN_FRAME),
		"primitives": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TOTAL_PRIMITIVES_IN_FRAME),
		"texture_mem_bytes": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_TEXTURE_MEM_USED),
		"video_mem_bytes": RenderingServer.get_rendering_info(RenderingServer.RENDERING_INFO_VIDEO_MEM_USED),
	}
	var f := FileAccess.open(out_dir.path_join("benchmark.json"), FileAccess.WRITE)
	if f != null:
		f.store_string(JSON.stringify(info, "  "))
		f.close()
	print("BENCHMARK_RESULT ", JSON.stringify(info))
	get_tree().quit(0)
