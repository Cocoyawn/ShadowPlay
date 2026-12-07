extends SceneTree
## Records actual gameplay's audio and completion screen for review.
func _initialize() -> void: run.call_deferred()

func run() -> void:
	var recorder:=AudioEffectRecord.new()
	recorder.format=AudioStreamWAV.FORMAT_16_BITS
	AudioServer.add_bus_effect(0,recorder)
	recorder.set_recording_active(true)
	var scene=preload("res://scripts/main.gd").new()
	scene.demo_mode=true
	scene.debug_tools=true
	root.add_child(scene)
	scene.soundscape.rng.seed=4815
	var driver=preload("res://tests/demo_driver.gd").new()
	driver.scene=scene
	driver.edit_intro=false
	driver.auto_quit=false
	driver.process_physics_priority=100
	root.add_child(driver)
	while driver.t<15.0: await physics_frame
	recorder.set_recording_active(false)
	var recording:=recorder.get_recording()
	var err:=recording.save_to_wav("/tmp/shadowplay-piano-preview.wav")
	print("PIANO_PREVIEW audio=",error_string(err)," impacts=",scene.soundscape.played_impacts," completions=",scene.soundscape.played_completions)
	if DisplayServer.get_name()!="headless":
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("/tmp/shadowplay-piano-complete.png")
	AudioServer.remove_bus_effect(0,AudioServer.get_bus_effect_count(0)-1)
	driver.queue_free()
	scene.queue_free()
	await create_timer(0.15).timeout
	quit(0 if err==OK else 1)
