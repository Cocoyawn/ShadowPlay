extends SceneTree
var scene
func _initialize() -> void: run.call_deferred()
func run() -> void:
	scene=preload("res://scripts/main.gd").new()
	scene.demo_mode=true
	scene.debug_tools=true
	scene.profile="optical"
	scene.debug_mode=true
	root.add_child(scene)
	for i in 90: await physics_frame
	var names: Array[String]=["background","terrain","player","targets","effects","ui","mask","debug"]
	var directory:="user://layer-test"
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--test-output="): directory=arg.get_slice("=",1)
	var err: Error=scene.layers.start_export(directory,names,3,false)
	if err!=OK: push_error("export start failed"); quit(1); return
	var start:=Time.get_ticks_msec()
	while scene.layers.written<4 and Time.get_ticks_msec()-start<25000:
		await process_frame
	scene.layers.stop_export()
	if scene.layers.written<4 or not scene.layers.last_error.is_empty():
		push_error("export failed: "+scene.layers.last_error)
		quit(1); return
	if DirAccess.get_directories_at(scene.layers.output_dir).size()!=2:
		push_error("retention failed"); quit(1); return
	print("LAYER_TEST_OUTPUT "+scene.layers.output_dir)
	print("LAYER_TEST_WRITTEN ",scene.layers.written," history=",scene.layers.history)
	if (root.canvas_cull_mask & 2)!=0: push_error("optical display leaked terrain"); quit(1); return
	if scene.terrain.cells.is_empty(): push_error("render masking changed physics"); quit(1); return
	# Capture the independently filtered main display for visual verification.
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(directory.path_join("optical-main.png"))
	scene.queue_free()
	await process_frame
	quit(0)
