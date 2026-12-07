extends SceneTree
var game
var checks:=0
var failures:=0

func _initialize() -> void: run.call_deferred()
func check(ok: bool,label_: String) -> void:
	checks+=1
	if ok: print("PASS: "+label_)
	else: failures+=1; push_error("FAIL: "+label_)
func ticks(count: int) -> void:
	for i in count: await physics_frame
func button(index: int,pressed: bool=true,device: int=42) -> void:
	var event:=InputEventJoypadButton.new()
	event.device=device
	event.button_index=index
	event.pressed=pressed
	Input.parse_input_event(event)
	Input.flush_buffered_events()
func axis(index: int,value: float,device: int=42) -> void:
	var event:=InputEventJoypadMotion.new()
	event.device=device
	event.axis=index
	event.axis_value=value
	Input.parse_input_event(event)
	Input.flush_buffered_events()
func tap(index: int) -> void:
	button(index)
	button(index,false)

func run() -> void:
	game=preload("res://scripts/main.gd").new()
	game.demo_mode=true
	game.listen_port=17061
	root.add_child(game)
	await ticks(90)
	axis(JOY_AXIS_LEFT_X,0.15)
	await ticks(3)
	check(game.cube.move_axis==0,"stick noise below deadzone cannot move player")
	var start: Vector2=game.cube.position
	axis(JOY_AXIS_LEFT_X,1.0)
	await ticks(30)
	check(game.cube.move_axis==1 and game.cube.position.x>start.x+15,"left stick drives real rightward physics")
	axis(JOY_AXIS_LEFT_X,0)
	axis(JOY_AXIS_RIGHT_X,-1.0)
	await ticks(45)
	check(game.cube.move_axis==-1 and game.cube.linear_velocity.x<0,"right stick also drives leftward movement")
	axis(JOY_AXIS_RIGHT_X,0)
	game.restart()
	await ticks(90)
	button(JOY_BUTTON_A)
	await ticks(3)
	check(game.cube.linear_velocity.y<-400 and game.cube.jump_held,"A jumps through the normal physics controller")
	button(JOY_BUTTON_A,false)
	await ticks(3)
	check(not game.cube.jump_held and game.cube.linear_velocity.y>-400,"releasing A cuts jump height")
	var angle: float=game.cube.rotation
	button(JOY_BUTTON_X)
	await ticks(25)
	check(game.cube.roll_axis==1 and absf(game.cube.rotation-angle)>0.05,"holding X applies real clockwise torque")
	button(JOY_BUTTON_X,false)
	await ticks(3)
	check(game.cube.roll_axis==0,"releasing X stops applying torque")
	button(JOY_BUTTON_B)
	await ticks(3)
	check(game.building and game.selected>=0 and game.cube.freeze,"B enables demo editing and selects an object")
	button(JOY_BUTTON_B)
	check(game.building,"duplicate held B does not leave edit mode")
	button(JOY_BUTTON_B,false)
	var selected: int=game.selected
	var old_x: float=game.demo_generator.objects[selected].x
	var old_y: float=game.demo_generator.objects[selected].y
	axis(JOY_AXIS_RIGHT_X,0.8)
	axis(JOY_AXIS_RIGHT_Y,-0.8)
	await ticks(24)
	check(game.demo_generator.objects[selected].x>old_x and game.demo_generator.objects[selected].y<old_y,"stick moves selected silhouette in two dimensions")
	axis(JOY_AXIS_RIGHT_X,0)
	axis(JOY_AXIS_RIGHT_Y,0)
	var old_rotation: float=game.demo_generator.objects[selected].rotation
	var updates: int=game.terrain.mesh_updates
	button(JOY_BUTTON_X)
	await ticks(24)
	button(JOY_BUTTON_X,false)
	check(game.demo_generator.objects[selected].rotation>old_rotation and game.terrain.mesh_updates>updates,"X rotates edited object and updates collision map")
	old_rotation=game.demo_generator.objects[selected].rotation
	button(JOY_BUTTON_LEFT_SHOULDER)
	await ticks(24)
	button(JOY_BUTTON_LEFT_SHOULDER,false)
	check(game.demo_generator.objects[selected].rotation<old_rotation,"LB rotates in the opposite direction")
	tap(JOY_BUTTON_DPAD_RIGHT)
	check(game.selected==(selected+1)%game.demo_generator.objects.size(),"D-pad selects the next object")
	var old_width: float=game.demo_generator.objects[game.selected].w
	tap(JOY_BUTTON_DPAD_UP)
	check(game.demo_generator.objects[game.selected].w>old_width,"D-pad up enlarges selected object")
	tap(JOY_BUTTON_B)
	await ticks(3)
	check(not game.building,"B returns to play")
	button(JOY_BUTTON_Y)
	await ticks(3)
	check(not game.demo_mode and not game.map_ready and game.cube.freeze,"Y switches to real-camera mode and waits for data")
	button(JOY_BUTTON_Y)
	check(not game.demo_mode,"held Y cannot toggle the mode repeatedly")
	button(JOY_BUTTON_Y,false)
	tap(JOY_BUTTON_B)
	check(not game.building,"B cannot edit camera-generated geometry")
	tap(JOY_BUTTON_Y)
	await ticks(3)
	check(game.demo_mode and game.map_ready,"Y returns to the preserved demo")
	tap(JOY_BUTTON_START)
	await ticks(3)
	check(game.paused and game.cube.freeze,"Menu pauses the game")
	tap(JOY_BUTTON_START)
	await ticks(3)
	check(not game.paused,"Menu resumes the game")
	game.collected[0]=true
	tap(JOY_BUTTON_BACK)
	check(not game.collected[0],"View restarts and clears collected progress")
	axis(JOY_AXIS_LEFT_X,0)
	axis(JOY_AXIS_RIGHT_X,0)
	var key:=InputEventKey.new()
	key.physical_keycode=KEY_E
	key.pressed=true
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	await ticks(3)
	check(game.cube.roll_axis==1,"idle connected controller does not override keyboard rotation")
	key=InputEventKey.new()
	key.physical_keycode=KEY_E
	key.pressed=false
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	button(JOY_BUTTON_X)
	axis(JOY_AXIS_LEFT_X,1)
	game._on_joy_connection_changed(42,false)
	await ticks(3)
	check(game.cube.move_axis==0 and game.cube.roll_axis==0 and not game.cube.jump_held,"disconnect clears movement, rotation and jump")
	axis(JOY_AXIS_RIGHT_X,0.7,43)
	await ticks(3)
	check(game.gamepad.device==43 and game.cube.move_axis>0,"another controller can take over after disconnect")
	game._notification(Node.NOTIFICATION_APPLICATION_FOCUS_OUT)
	button(JOY_BUTTON_Y,true,43)
	axis(JOY_AXIS_RIGHT_X,1,43)
	await ticks(3)
	check(game.demo_mode and game.cube.move_axis==0,"unfocused game ignores controller actions and clears drift")
	game._notification(Node.NOTIFICATION_APPLICATION_FOCUS_IN)
	axis(JOY_AXIS_RIGHT_X,-0.8,43)
	await ticks(3)
	check(game.cube.move_axis<0,"new controller input works after focus returns")
	game.queue_free()
	await create_timer(0.2).timeout
	print("GAMEPAD_TESTS: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)
