extends SceneTree
var checks:=0
var failures:=0

func _initialize() -> void: run.call_deferred()
func check(ok: bool, label_: String) -> void:
	checks+=1
	if ok: print("PASS: "+label_)
	else: failures+=1; push_error("FAIL: "+label_)
func ticks(count: int) -> void:
	for i in count: await physics_frame

func run() -> void:
	var game=preload("res://scripts/main.gd").new()
	game.demo_mode=true
	root.add_child(game)
	var motion=game.mechanisms
	var original_angle: float=motion.rotor.rotation
	var lift_y: float=motion.lift.position.y
	var lift_excursion:=0.0
	var last_x: float=motion.bobs[-1].position.x
	var excursion:=0.0
	var rod_error:=0.0
	for i in 480:
		await physics_frame
		lift_excursion=maxf(lift_excursion,absf(motion.lift.position.y-lift_y))
		excursion=maxf(excursion,absf(motion.bobs[-1].position.x-last_x))
		for j in motion.bobs.size():
			rod_error=maxf(rod_error,absf(motion.bobs[j].position.distance_to(motion.anchors[j])-motion.LENGTH))
	check(absf(motion.rotor.rotation-original_angle)>1,"windmill rotates real collision geometry")
	check(lift_excursion>60,"elevator changes physical height")
	check(excursion>10,"Newton cradle transfers motion to the opposite end")
	check(rod_error<6,"pendulum constraints keep the rod lengths stable")
	check(game.terrain.mesh_updates==1,"motion does not rebuild bitmap collision geometry")
	check(game.terrain.occupied(0,250) and game.terrain.occupied(511,125),"expanded map reaches both canvas edges")
	check(game.seed_points[2].y<150 and game.goal_point.x<100,"upper return route has targets and an exit")
	check(motion.bobs.all(func(b): return b.collision_layer==1 and b.collision_mask==3),"moving balls collide with player and each other")
	game.cube.request_reset(motion.lift.position-Vector2(0,40))
	await ticks(90)
	print("LIFT_RIDE player=",game.cube.position," lift=",motion.lift.position," grounded=",game.cube.grounded)
	check(game.cube.grounded and absf(game.cube.position.y-(motion.lift.position.y-23))<8,"player can land on and ride the moving elevator")
	game.blank_mode=true
	await ticks(3)
	check(not motion.visible,"blank display hides mechanism artwork")
	game.blank_mode=false
	game.paused=true
	await ticks(3)
	var ball_position: Vector2=motion.bobs[-1].position
	var angle: float=motion.rotor.rotation
	await ticks(45)
	check(motion.bobs[-1].position.distance_to(ball_position)<0.01 and motion.rotor.rotation==angle,"pause freezes all moving mechanisms")
	game.paused=false
	await ticks(30)
	check(motion.rotor.rotation>angle,"unpause resumes the windmill")
	game.set_demo(false)
	await ticks(3)
	check(not motion.visible and motion.bodies.all(func(b): return b.collision_layer==0 and b.collision_mask==0),"external mode has no hidden demo mechanism collisions")
	check(game.goal_point==Vector2(640,360),"external input retains its independent goal layout")
	print("PLAYGROUND_METRICS excursion=",excursion," rod_error=",rod_error)
	print("PLAYGROUND_TESTS: ",checks," checks, ",failures," failures")
	game.queue_free()
	await create_timer(0.2).timeout
	quit(0 if failures==0 else 1)
