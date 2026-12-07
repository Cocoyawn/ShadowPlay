extends SceneTree
## Real physics contacts: landing, wall, ceiling, silence on sustained contact.
var checks:=0
var failures:=0
var impacts: Array[float]=[]
var game

func _initialize() -> void: run.call_deferred()

func check(ok: bool, description: String) -> void:
	checks+=1
	if not ok:
		failures+=1
		push_error("FAIL: "+description)
	else: print("PASS: "+description)

func ticks(count: int) -> void:
	for i in count: await physics_frame

func record_impact(speed: float, _point: Vector2) -> void:
	impacts.append(speed)

func run() -> void:
	game=preload("res://scripts/main.gd").new()
	root.add_child(game)
	game.set_physics_process(false)
	var cells:=PackedByteArray()
	cells.resize(128*72)
	for x in range(5,120): cells[60*128+x]=1
	for y in range(40,60): cells[y*128+65]=1
	for x in range(25,45): cells[46*128+x]=1
	game.apply_cells(cells,1)
	var cube=game.cube
	cube.freeze=false
	cube.controls_enabled=true
	cube.impact.connect(record_impact)
	cube.request_reset(Vector2(200,490))
	await ticks(100)
	check(impacts.size()==1 and impacts[0]>100,"fall onto floor emits one meaningful impact")
	check(game.soundscape.played_impacts==1,"physical impact plays a chime")
	await ticks(100)
	check(impacts.size()==1,"resting on floor stays silent")
	cube.move_axis=1
	await ticks(55)
	check(game.cube_fx.trail.size()>5,"running creates a continuous sampled trail")
	check(game.cube_fx.visibility_layer==16,"trail belongs to effects export layer")
	await ticks(180)
	var wall_count:=impacts.size()
	check(wall_count>=2,"running into wall emits impact")
	await ticks(100)
	check(impacts.size()==wall_count,"holding movement against wall does not repeat chimes")
	cube.move_axis=0
	cube.request_reset(Vector2(340,530))
	check(game.cube_fx.trail.is_empty(),"reset clears trail immediately")
	await ticks(100)
	var before_jump:=impacts.size()
	cube.request_jump()
	await ticks(100)
	check(impacts.size()>=before_jump+2,"jump hits ceiling and lands with separate chimes")
	cube.move_axis=-1
	await ticks(25)
	cube.freeze=true
	await ticks(90)
	check(game.cube_fx.trail.is_empty(),"trail fades completely while frozen")
	var played: int=game.soundscape.played_impacts
	game.soundscape.set_muted(true)
	cube.freeze=false
	game.soundscape.play_impact(500,Vector2.ZERO)
	check(game.soundscape.played_impacts==played,"mute prevents new chimes")
	check(game.soundscape.voices.all(func(voice): return not voice.playing),"mute stops existing chime tails")
	await ticks(180)
	check(game.soundscape.ambience.volume_linear<0.001,"muting fades ambience to silence")
	game.soundscape.set_muted(false)
	await ticks(180)
	check(game.soundscape.ambience.volume_linear>0.08,"unmuting restores background music")
	game.paused=true
	await ticks(180)
	check(game.soundscape.ambience.volume_linear<0.08,"pause lowers ambience")
	check(game.soundscape.ambience.stream.loop,"background music loops continuously")
	check(game.soundscape.ambience.stream.get_length()>250,"background uses the full recorded composition")
	print("FEEDBACK_TESTS: ",checks," checks, ",failures," failures")
	game.queue_free()
	# Let the audio mixing thread release its playback references before exit.
	await create_timer(0.15).timeout
	quit(0 if failures==0 else 1)
