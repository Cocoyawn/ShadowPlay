extends SceneTree
## Run with a graphical display; saves a real jumping/trail frame for review.
func _initialize() -> void: run.call_deferred()

func run() -> void:
	var scene=preload("res://scripts/main.gd").new()
	scene.demo_mode=true
	scene.debug_tools=true
	root.add_child(scene)
	var driver=preload("res://tests/demo_driver.gd").new()
	driver.scene=scene
	driver.edit_intro=false
	driver.auto_quit=false
	driver.process_physics_priority=100
	root.add_child(driver)
	while driver.t<1.18: await physics_frame
	await RenderingServer.frame_post_draw
	var destination:="/tmp/shadowplay-trail.png"
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--preview="): destination=arg.get_slice("=",1)
	root.get_texture().get_image().save_png(destination)
	print("FEEDBACK_PREVIEW ",destination)
	while driver.t<4.5: await physics_frame
	driver.queue_free()
	scene.queue_free()
	await process_frame
	quit()
