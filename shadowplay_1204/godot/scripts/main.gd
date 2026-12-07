extends Node2D
## Application state only. Physics, map processing, HTTP, and presentation are separate.
const Palette=preload("res://scripts/palette.gd")
const ReferenceMap=preload("res://scripts/atelier_map.gd")
const DemoMap=preload("res://scripts/playground_map.gd")
const Terrain=preload("res://scripts/terrain.gd")
const Cube=preload("res://scripts/cube.gd")
const Receiver=preload("res://scripts/receiver.gd")
var demo_generator=DemoMap.new()
var terrain=Terrain.new()
var cube=Cube.new()
var receiver=Receiver.new()
var backend=preload("res://scripts/backend_client.gd").new()
var backdrop=preload("res://scripts/night_scene.gd").new()
var view=preload("res://scripts/atelier_view.gd").new()
var demo_mode:=false
var debug_tools:=false
var backend_requested:=false
var local_demo_objects: Array=[]
var profile:="auto"
var automatic_profile:=false
var custom_view:=false
var display_mask:=63
var export_directory:="user://exports"
var export_names: Array[String]=["player","targets","mask"]
var export_fps:=15.0
var export_sequence:=false
var export_requested:=false
const Layers=preload("res://scripts/layer_output.gd")
var layers=Layers.new()
var cube_fx=preload("res://scripts/cube_effects.gd").new()
var soundscape=preload("res://scripts/soundscape.gd").new()
var mask_view=preload("res://scripts/mask_view.gd").new()
var mechanisms=preload("res://scripts/playground_motion.gd").new()
var debug_mode:=false
var hud_visible:=true
var calibration_mode:=false
var blank_mode:=false
var building:=false
var paused:=false
var map_ready:=false
var waiting_support:=true
var blocked:=false
var spawn_point:=ReferenceMap.SPAWN
var seed_points: Array[Vector2]=ReferenceMap.SEEDS.duplicate()
var goal_point:=ReferenceMap.GOAL
var respawns:=0
var relocations:=0
var stage_time:=0.0
var demo_timer:=0.0
var status_timer:=0.0
var last_mesh_ms:=0.0
var last_applied_sequence:=-1
var last_applied_ms:=-1
var listen_port:=7001
var calibration_id:=1
var screenshot_path:=""
var screenshot_done:=false
var auto_quit:=0.0
var selected:=-1
var dragging:=false
var drag_offset:=Vector2.ZERO
var dirty_map:=false
var held_pointers: Dictionary={}
var gamepad=preload("res://scripts/gamepad_input.gd").new()
var mouse_action:=""
var collected: Array[bool]=[false,false,false]
var checkpoint_active:=false
var completed:=false
var win_time:=0.0

func _ready() -> void:
	Input.joy_connection_changed.connect(_on_joy_connection_changed)
	for arg in OS.get_cmdline_user_args():
		if arg=="--live": demo_mode=false
		elif arg=="--demo": demo_mode=true; debug_tools=true
		elif arg=="--debug-tools": debug_tools=true; backend_requested=true
		elif arg=="--debug": debug_mode=true
		elif arg=="--mute": soundscape.muted=true
		elif arg=="--build": building=true; demo_mode=true; debug_tools=true
		elif arg.begins_with("--profile="): profile=arg.get_slice("=",1)
		elif arg.begins_with("--view="):
			custom_view=true
			var names:=Layers.parse_layers(arg.get_slice("=",1))
			if names.is_empty(): push_error("Unknown display layer"); get_tree().quit(2); return
			display_mask=Layers.mask_for(names)
		elif arg.begins_with("--export-layers="):
			export_names=Layers.parse_layers(arg.get_slice("=",1))
			if export_names.is_empty(): push_error("Unknown export layer"); get_tree().quit(2); return
			export_requested=true
		elif arg.begins_with("--export-dir="): export_directory=arg.get_slice("=",1)
		elif arg.begins_with("--export-fps="): export_fps=float(arg.get_slice("=",1))
		elif arg=="--export-sequence": export_sequence=true
		elif arg.begins_with("--port="): listen_port=int(arg.get_slice("=",1))
		elif arg.begins_with("--api-port="): backend.base_url="http://127.0.0.1:"+arg.get_slice("=",1)
		elif arg.begins_with("--calibration="): calibration_id=int(arg.get_slice("=",1))
		elif arg.begins_with("--screenshot="): screenshot_path=arg.get_slice("=",1)
		elif arg.begins_with("--quit-after="): auto_quit=float(arg.get_slice("=",1))
		elif arg.begins_with("--screen="):
			var screen:=int(arg.get_slice("=",1))
			if screen>=0 and screen<DisplayServer.get_screen_count(): DisplayServer.window_set_current_screen(screen)
		elif arg=="--fullscreen": DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_FULLSCREEN)
	if profile not in ["auto","night","camera","optical"]:
		push_error("profile must be auto, night, camera or optical"); get_tree().quit(2); return
	automatic_profile=profile=="auto"
	local_demo_objects=demo_generator.objects.duplicate(true)
	configure_level()
	visibility_layer=255
	backdrop.z_index=-30
	add_child(backdrop)
	terrain.z_index=-10
	add_child(terrain)
	mechanisms.z_index=-5
	add_child(mechanisms)
	mechanisms.set_active(demo_mode,building or paused)
	cube.position=spawn_point
	cube.z_index=5
	add_child(cube)
	view.game=self
	view.part="effects"
	view.z_index=4
	add_child(view)
	cube_fx.cube=cube
	cube_fx.z_index=4
	add_child(cube_fx)
	soundscape.game=self
	add_child(soundscape)
	mask_view.terrain=terrain
	mask_view.mechanisms=mechanisms
	mask_view.z_index=-100
	add_child(mask_view)
	Layers.assign(backdrop,1)
	Layers.assign(terrain,2)
	Layers.assign(mechanisms,2)
	Layers.assign(cube,4)
	Layers.assign(view,16)
	Layers.assign(cube_fx,16)
	Layers.assign(mask_view,64)
	for item in [["targets",8,3],["ui",32,100],["debug",128,200]]:
		var visual=preload("res://scripts/atelier_view.gd").new()
		visual.game=self
		visual.part=item[0]
		visual.z_index=item[2]
		add_child(visual)
		Layers.assign(visual,item[1])
	layers.game=self
	add_child(layers)
	add_child(receiver)
	add_child(backend)
	backend.scene_loaded.connect(_on_scene_loaded)
	backend.enabled=backend_requested and not demo_mode
	if backend.enabled: backend.reset()
	var error: Error=receiver.start(listen_port,calibration_id)
	if error!=OK:
		push_error("Cannot bind UDP: "+error_string(error))
		get_tree().quit(2)
		return
	if demo_mode:
		apply_cells(demo_generator.make_mask(),-1,DemoMap.WIDTH,DemoMap.HEIGHT)
		cube.request_reset(spawn_point)
	if export_requested:
		var export_error:=layers.start_export(export_directory,export_names,export_fps,export_sequence)
		if export_error!=OK: push_error("Layer export: "+error_string(export_error)); get_tree().quit(2); return
	print("SHADOWPLAY_READY UDP=127.0.0.1:%d calibration=%d"%[listen_port,calibration_id])

func _on_scene_loaded(objects: Array) -> void:
	if backend.enabled and not demo_mode and not dragging:
		demo_generator.objects=objects.duplicate(true)
		selected=-1

func source_label() -> String:
	if demo_mode: return "LOCAL"
	if backend.enabled and backend.online and backend.state.get("session",-2)==receiver.session: return "BACKEND "+str(backend.state.get("source","")).to_upper()
	return "EXTERNAL"

func night_mode() -> bool:
	return not blank_mode and not calibration_mode and profile=="night"

func editable() -> bool:
	return demo_mode or (backend.enabled and backend.online and backend.state.get("source","")=="mock" and backend.state.get("session",-2)==receiver.session)

func configure_level() -> void:
	if automatic_profile: profile="night" if demo_mode else "camera"
	if not custom_view: display_mask=63 if profile=="night" else (62 if profile=="camera" else 12)
	spawn_point=DemoMap.START if demo_mode else ReferenceMap.SPAWN
	seed_points.assign(DemoMap.LIGHTS if demo_mode else ReferenceMap.SEEDS)
	goal_point=DemoMap.EXIT if demo_mode else ReferenceMap.GOAL

func set_demo(enabled: bool) -> void:
	if enabled==demo_mode: return
	if demo_mode: local_demo_objects=demo_generator.objects.duplicate(true)
	soundscape.reset_run()
	demo_mode=enabled
	waiting_support=not enabled
	if enabled: demo_generator.objects=local_demo_objects.duplicate(true)
	building=false
	paused=false
	blank_mode=false
	calibration_mode=false
	blocked=false
	dirty_map=false
	backend.enabled=backend_requested and not enabled
	dragging=false
	selected=-1
	clear_controls()
	receiver.unlock()
	completed=false
	collected=[false,false,false]
	checkpoint_active=false
	view.bursts.clear()
	last_applied_sequence=-1
	last_applied_ms=-1
	configure_level()
	mechanisms.set_active(demo_mode,false)
	if demo_mode: mechanisms.restart()
	if enabled:
		apply_cells(demo_generator.make_mask(),-1,DemoMap.WIDTH,DemoMap.HEIGHT)
		respawn()
	else:
		if backend.enabled: backend.reset()
		var empty:=PackedByteArray()
		empty.resize(128*72)
		terrain.apply_map(empty,128,72)
		map_ready=false
		cube.freeze=true
		cube.controls_enabled=false
		cube.visible=false
		cube.request_reset(spawn_point)

func clear_controls() -> void:
	gamepad.clear_motion()
	held_pointers.clear()
	mouse_action=""
	cube.move_axis=0
	cube.roll_axis=0
	cube.clear_input()

func set_building(value: bool) -> void:
	if value and not editable(): return
	building=value
	dragging=false
	clear_controls()
	if not value and map_ready and terrain.overlaps_box(cube.position,cube.rotation,12.5): rescue()

func ui_action(point: Vector2) -> String:
	if not hud_visible or blank_mode or calibration_mode or (get_viewport().canvas_cull_mask & 32)==0: return ""
	var items: Array=[[Vector2(55,48),"source"],[Vector2(611,48),"build"],[Vector2(669,48),"play"],[Vector2(1155,48),"reset"],[Vector2(1211,48),"full"]]
	if not editable(): items=items.filter(func(item): return item[1] not in ["build","play"])
	if building and editable():
		for i in 5: items.append([Vector2(500+i*56,667),"add_"+["block","cone","sphere","hyperboloid","ring"][i]])
		items.append([Vector2(780,667),"delete"])
	else: items.append_array([[Vector2(65,660),"left"],[Vector2(122,660),"right"],[Vector2(1196,655),"jump"]])
	for item in items:
		if point.distance_to(item[0])<25: return item[1]
	return ""

func activate(action: String) -> void:
	match action:
		"source":
			set_demo(not demo_mode)
		"build": set_building(true)
		"play": set_building(false)
		"reset": restart()
		"jump": cube.request_jump()
		"delete": delete_selected()
		"full":
			DisplayServer.window_set_mode(DisplayServer.WINDOW_MODE_WINDOWED if DisplayServer.window_get_mode()==DisplayServer.WINDOW_MODE_FULLSCREEN else DisplayServer.WINDOW_MODE_FULLSCREEN)
	if action.begins_with("add_") and building and editable():
		selected=demo_generator.add_object(action.trim_prefix("add_"))
		mark_dirty()

func mark_dirty() -> void:
	if demo_mode: dirty_map=true
	else: backend.submit_objects(demo_generator.objects)

func delete_selected() -> void:
	if building and editable() and selected>=0:
		demo_generator.objects.remove_at(selected)
		selected=-1
		mark_dirty()

func start_drag(point: Vector2) -> void:
	if not building or not editable(): return
	selected=demo_generator.hit(point)
	dragging=selected>=0
	if dragging:
		var o: Dictionary=demo_generator.objects[selected]
		drag_offset=Vector2(o.x,o.y)-point

func drag_to(point: Vector2) -> void:
	if not dragging or selected<0: return
	var target:=point+drag_offset
	demo_generator.objects[selected].x=clampf(target.x,28,1252)
	demo_generator.objects[selected].y=clampf(target.y,115,625)
	mark_dirty()

func scale_selected(factor: float) -> void:
	if not building or not editable() or selected<0: return
	var o: Dictionary=demo_generator.objects[selected]
	o.w=clampf(o.w*factor,12,480)
	o.h=clampf(o.h*factor,12,480)
	mark_dirty()

func select_with_gamepad(direction: int) -> void:
	if not building or not editable() or demo_generator.objects.is_empty(): return
	selected=posmod(selected+direction,demo_generator.objects.size()) if selected>=0 else 0
	dragging=false

func handle_gamepad(event: InputEvent) -> void:
	match gamepad.handle(event):
		"jump": cube.request_jump()
		"jump_release": cube.release_jump()
		"mode_toggle": set_demo(not demo_mode)
		"build_toggle":
			set_building(not building)
			if building and selected<0: select_with_gamepad(1)
		"pause_toggle": paused=not paused; clear_controls()
		"restart": restart()
		"previous_object": select_with_gamepad(-1)
		"next_object": select_with_gamepad(1)
		"grow_object": scale_selected(1.06)
		"shrink_object": scale_selected(1.0/1.06)

func _on_joy_connection_changed(id: int,connected: bool) -> void:
	if not connected and gamepad.release_device(id): clear_controls()

func _unhandled_input(event: InputEvent) -> void:
	if event is InputEventKey and event.pressed and not event.echo:
		match event.physical_keycode:
			KEY_D: set_demo(not demo_mode)
			KEY_TAB: set_building(not building)
			KEY_ESCAPE: paused=not paused; clear_controls()
			KEY_SPACE,KEY_W,KEY_UP: cube.request_jump()
			KEY_R: restart()
			KEY_M: soundscape.set_muted(not soundscape.muted)
			KEY_DELETE,KEY_BACKSPACE: delete_selected()
			KEY_F1: hud_visible=not hud_visible
			KEY_F2:
				if debug_tools: set_demo(not demo_mode)
			KEY_F4:
				if layers.exporting: layers.stop_export()
				else: layers.start_export(export_directory,export_names,export_fps,export_sequence)
			KEY_F3: debug_mode=not debug_mode
			KEY_C: calibration_mode=not calibration_mode
			KEY_B: blank_mode=not blank_mode
			KEY_U: receiver.unlock()
			KEY_F11: activate("full")
	elif event is InputEventKey and not event.pressed and event.physical_keycode in [KEY_SPACE,KEY_W,KEY_UP]: cube.release_jump()
	elif event is InputEventJoypadButton or event is InputEventJoypadMotion: handle_gamepad(event)
	elif event is InputEventMouseMotion: drag_to(get_global_mouse_position())
	elif event is InputEventMouseButton:
		if event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP,MOUSE_BUTTON_WHEEL_DOWN]: scale_selected(1.06 if event.button_index==MOUSE_BUTTON_WHEEL_UP else 1.0/1.06)
		if event.button_index==MOUSE_BUTTON_LEFT:
			if event.pressed:
				mouse_action=ui_action(get_global_mouse_position())
				activate(mouse_action)
				if mouse_action.is_empty():
					if debug_mode and Input.is_physical_key_pressed(KEY_SHIFT): spawn_point=get_global_mouse_position(); respawn()
					else: start_drag(get_global_mouse_position())
			else:
				if mouse_action=="jump": cube.release_jump()
				mouse_action=""
				dragging=false
	elif event is InputEventScreenTouch:
		if event.pressed:
			var action:=ui_action(event.position)
			held_pointers[event.index]=action
			activate(action)
			if action.is_empty(): start_drag(event.position)
		else:
			if held_pointers.get(event.index,"")=="jump": cube.release_jump()
			held_pointers.erase(event.index)
			dragging=false
	elif event is InputEventScreenDrag: drag_to(event.position)

func _notification(what: int) -> void:
	if what==NOTIFICATION_APPLICATION_FOCUS_OUT:
		gamepad.set_focused(false)
		clear_controls()
		dragging=false
	elif what==NOTIFICATION_APPLICATION_FOCUS_IN: gamepad.set_focused(true)

func rescue() -> void:
	var safe: Vector2=terrain.safe_position(cube.position)
	blocked=is_nan(safe.x)
	if not blocked:
		cube.request_reset(safe)
		view.burst(safe,Palette.MINT)
		relocations+=1

func apply_cells(mask: PackedByteArray,sequence: int,w: int=128,h: int=72) -> bool:
	var before:=Time.get_ticks_usec()
	var previous_updates: int=terrain.mesh_updates
	var first_map:=not map_ready
	if not terrain.apply_map(mask,w,h): return false
	last_mesh_ms=(Time.get_ticks_usec()-before)/1000.0
	map_ready=true
	last_applied_sequence=sequence
	last_applied_ms=Time.get_ticks_msec()
	if not demo_mode and waiting_support:
		if first_map or terrain.mesh_updates!=previous_updates: respawn()
	elif terrain.overlaps_box(cube.position,cube.rotation,12.5,true) or blocked: rescue()
	return true

func respawn() -> void:
	var safe: Vector2=terrain.safe_position(spawn_point) if demo_mode else terrain.supported_position(spawn_point)
	waiting_support=not demo_mode and is_nan(safe.x)
	if waiting_support:
		blocked=false
		clear_controls()
		return
	blocked=is_nan(safe.x)
	if not blocked:
		cube.request_reset(safe)
		view.burst(safe,Palette.MINT)
		respawns+=1

func restart() -> void:
	soundscape.reset_run()
	collected=[false,false,false]
	completed=false
	win_time=0
	checkpoint_active=false
	configure_level()
	if demo_mode: mechanisms.restart()
	respawn()

func update_progress() -> void:
	for i in seed_points.size():
		if not collected[i] and cube.position.distance_to(seed_points[i])<34:
			collected[i]=true
			view.burst(seed_points[i])
			if i==1:
				checkpoint_active=true
				spawn_point=cube.position
	if not completed and collected.all(func(x): return x) and cube.position.distance_to(goal_point)<43:
		completed=true
		win_time=0
		view.burst(goal_point)
		soundscape.play_completion()
		clear_controls()

func _physics_process(delta: float) -> void:
	stage_time+=delta
	mechanisms.set_active(demo_mode,paused or building or blank_mode or calibration_mode)
	mechanisms.visible=demo_mode and not blank_mode and not calibration_mode
	receiver.poll()
	var latest: Dictionary=receiver.take_latest()
	if not demo_mode and not latest.is_empty():
		if apply_cells(latest.cells,latest.sequence,latest.width,latest.height): receiver.applied_sequence=latest.sequence
	demo_timer+=delta
	if demo_mode and dirty_map and demo_timer>=0.05:
		dirty_map=false
		demo_timer=0
		apply_cells(demo_generator.make_mask(),-1,DemoMap.WIDTH,DemoMap.HEIGHT)
	var stale: bool=not demo_mode and receiver.stale(Time.get_ticks_msec())
	cube.freeze=not map_ready or (waiting_support and not demo_mode) or blocked or stale or blank_mode or calibration_mode or paused or building or completed or not terrain.last_error.is_empty()
	cube.controls_enabled=not cube.freeze
	if cube.freeze: cube.clear_input()
	cube.visible=map_ready and (demo_mode or not waiting_support) and not blocked and not blank_mode and not calibration_mode
	cube.move_axis=float(Input.is_physical_key_pressed(KEY_RIGHT))-float(Input.is_physical_key_pressed(KEY_A) or Input.is_physical_key_pressed(KEY_LEFT))
	var actions:=held_pointers.values()
	if mouse_action=="left" or "left" in actions: cube.move_axis=-1
	if mouse_action=="right" or "right" in actions: cube.move_axis=1
	cube.roll_axis=float(Input.is_physical_key_pressed(KEY_E))-float(Input.is_physical_key_pressed(KEY_Q))
	var pad_move: float=gamepad.move_axis()
	var pad_roll: float=gamepad.roll_axis()
	if pad_move!=0: cube.move_axis=pad_move
	if pad_roll!=0: cube.roll_axis=pad_roll
	if building and editable() and selected>=0:
		var movement: Vector2=gamepad.edit_axis()
		if movement!=Vector2.ZERO:
			var object: Dictionary=demo_generator.objects[selected]
			object.x=clampf(object.x+movement.x*230*delta,28,1252)
			object.y=clampf(object.y+movement.y*230*delta,28,692)
			mark_dirty()
	if building and editable() and selected>=0 and absf(cube.roll_axis)>0:
		var o: Dictionary=demo_generator.objects[selected]
		o.rotation=wrapf(o.rotation+cube.roll_axis*60*delta,-180,180)
		mark_dirty()
	if not cube.freeze:
		if cube.position.y>770 or cube.position.x < -50 or cube.position.x>1330: respawn()
		else: update_progress()
	if completed: win_time+=delta
	backdrop.visible=not blank_mode and not calibration_mode
	terrain.beauty_mode=not blank_mode and not calibration_mode
	get_viewport().canvas_cull_mask=display_mask | (128 if debug_mode or calibration_mode else 0)
	terrain.debug_draw=debug_mode and not blank_mode and not calibration_mode
	terrain.surface_material.set_shader_parameter("player",cube.position)
	terrain.surface_material.set_shader_parameter("building",building)
	terrain.surface_material.set_shader_parameter("camera_view",profile=="camera")
	RenderingServer.set_default_clear_color(Palette.BACKGROUND if night_mode() else Palette.OPTICAL_BACKGROUND)
	terrain.queue_redraw()
	status_timer+=delta
	if status_timer>=0.1:
		status_timer=0
		receiver.send_status(status())
	if auto_quit>0 and stage_time>=auto_quit: get_tree().quit()

func status() -> Dictionary:
	return {"protocol":"SPB2/SPB3","session":receiver.session,"received_sequence":receiver.sequence,"applied_sequence":receiver.applied_sequence,
		"stale":receiver.stale(Time.get_ticks_msec()),"grid":[terrain.width,terrain.height],"rectangles":terrain.rectangles.size(),"solid_cells":terrain.solid_cells,"waiting_support":waiting_support and not demo_mode,"mesh_updates":terrain.mesh_updates,"mesh_ms":last_mesh_ms,
		"error":terrain.last_error if not terrain.last_error.is_empty() else receiver.last_error,"cube":[cube.position.x,cube.position.y],"rotation":cube.rotation,"grounded":cube.grounded,
		"blocked":blocked,"frozen":cube.freeze,"respawns":respawns,"relocations":relocations,"jumps_used":cube.jumps_used,"jump_count":cube.jump_count,
		"building":building,"collected":collected,"completed":completed,"source":source_label(),"editable":editable(),"night":night_mode(),"display_layers":display_mask,"exporting":layers.exporting,"export_frames":layers.written,"export_error":layers.last_error}

func _process(_delta: float) -> void:
	if not screenshot_path.is_empty() and not screenshot_done and stage_time>1:
		screenshot_done=true
		await RenderingServer.frame_post_draw
		var image:=get_viewport().get_texture().get_image()
		if image: image.save_png(screenshot_path)
