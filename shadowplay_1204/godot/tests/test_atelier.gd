extends SceneTree
const Main=preload("res://scripts/main.gd")
const Driver=preload("res://tests/demo_driver.gd")
var checks:=0
var failures:=0
func _initialize() -> void: run.call_deferred()
func check(ok: bool,description: String) -> void:
	checks+=1
	if ok: print("PASS: "+description)
	else:
		failures+=1
		push_error("FAIL: "+description)
func ticks(n: int) -> void:
	for i in n: await physics_frame
func touch(scene,index: int,point: Vector2,pressed: bool) -> void:
	var event:=InputEventScreenTouch.new()
	event.index=index; event.position=point; event.pressed=pressed
	scene._unhandled_input(event)
func run() -> void:
	var scene=Main.new()
	scene.demo_mode=true
	scene.debug_tools=true
	root.add_child(scene)
	await ticks(90)
	check(scene.demo_mode and scene.night_mode() and not scene.debug_mode,"night launch with diagnostics off")
	check(scene.ui_action(Vector2(1196,655))=="jump" and scene.ui_action(Vector2(611,48))=="build","icons match hit targets")
	var origin: Vector2=scene.cube.position
	touch(scene,0,Vector2(122,660),true)
	await ticks(20)
	check(scene.cube.position.x>origin.x+15,"holding touch movement drives real physics")
	touch(scene,1,Vector2(1196,655),true)
	await ticks(4)
	check(scene.cube.linear_velocity.y<-500,"multi-touch jump works while moving")
	touch(scene,1,Vector2(1196,655),false)
	touch(scene,0,Vector2(122,660),false)
	await ticks(4)
	check(scene.held_pointers.is_empty() and scene.cube.linear_velocity.y>-300,"release cuts jump and clears held controls")
	scene.set_building(true)
	await ticks(3)
	origin=scene.cube.position
	var before: int=scene.terrain.mesh_updates
	scene.start_drag(Vector2(280,602))
	scene.drag_to(Vector2(295,574))
	await ticks(12)
	check(scene.cube.freeze and scene.cube.position.distance_to(origin)<.01,"build mode holds the player still")
	check(scene.terrain.mesh_updates>before and scene.terrain.overlaps_box(Vector2(295,574),0,5),"object dragging changes real collision geometry")
	check(not scene.terrain.overlaps_box(Vector2(195,602),0,3),"previous silhouette cells are removed")
	scene.drag_to(Vector2(280,602))
	await ticks(12)
	scene.set_building(false)
	scene.set_demo(false)
	await ticks(4)
	check(scene.cube.freeze and not scene.editable(),"external mode waits for source on bright optical canvas")
	check(scene.ui_action(Vector2(611,48)).is_empty(),"external production source has no map editing controls")
	scene.set_demo(true)
	scene.restart()
	await ticks(90)
	var relocations_before: int=scene.relocations
	var respawns_before: int=scene.respawns
	var driver=Driver.new()
	driver.scene=scene; driver.auto_quit=false; driver.edit_intro=false
	driver.process_physics_priority=100
	root.add_child(driver)
	await ticks(2800)
	print("ROUTE: stage=",driver.stage," collected=",scene.collected," complete=",scene.completed," at=",scene.cube.position)
	check(driver.landed_positions.size()>=9,"controller crosses the expanded route and upper return")
	check(scene.collected==[true,true,true],"all three light seeds collected through physics")
	check(scene.checkpoint_active,"second light activates checkpoint")
	check(scene.completed and scene.cube.freeze,"exit completes and settles the run")
	check(scene.soundscape.played_completions==1,"physical route plays the completion phrase exactly once")
	check(scene.respawns==respawns_before and scene.relocations==relocations_before,"route has no rescue teleports or respawns")
	var before_objects: int=scene.demo_generator.objects.size()
	scene.set_building(true)
	scene.activate("add_ring")
	await ticks(12)
	check(scene.demo_generator.objects.size()==before_objects+1,"shape tray creates a real silhouette")
	scene.delete_selected()
	await ticks(12)
	check(scene.demo_generator.objects.size()==before_objects,"delete removes selected shape")
	scene.restart()
	check(not scene.completed and not scene.checkpoint_active and scene.collected==[false,false,false],"restart clears game progress")
	check(not scene.soundscape.completion_played and scene.soundscape.ending_queue.is_empty(),"restart rearms completion and cancels pending notes")
	print("ATELIER_TESTS: ",checks," checks, ",failures," failures")
	driver.queue_free(); scene.queue_free()
	await create_timer(0.15).timeout
	quit(0 if failures==0 else 1)
