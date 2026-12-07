extends SceneTree
func _initialize() -> void: run.call_deferred()
func run() -> void:
	var scene=preload("res://scripts/main.gd").new()
	root.add_child(scene)
	for i in 720:
		await physics_frame
		if scene.editable() and not scene.backend.want_scene and scene.map_ready: break
	if not scene.editable() or scene.backend.want_scene:
		push_error("remote editor did not connect")
		quit(1); return
	scene.set_building(true)
	scene.start_drag(Vector2(340,538))
	scene.drag_to(Vector2(400,500))
	var changed:=false
	for i in 360:
		await physics_frame
		if scene.terrain.overlaps_box(Vector2(400,500),0,4) and not scene.terrain.overlaps_box(Vector2(255,538),0,3):
			changed=true
			break
	if not changed or not scene.backend.last_error.is_empty():
		push_error("remote drag did not roundtrip through HTTP and UDP: "+scene.backend.last_error)
		quit(1); return
	scene.set_building(false)
	await physics_frame
	print("REMOTE_EDITOR_PASS: Godot drag -> HTTP PUT -> Python raster -> UDP -> collision")
	scene.queue_free()
	await process_frame
	quit(0)
