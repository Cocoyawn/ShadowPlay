extends SceneTree
var checks:=0
var failures:=0
var game
var sequence:=0

func _initialize() -> void: run.call_deferred()
func check(ok: bool, label_: String) -> void:
	checks+=1
	if ok: print("PASS: "+label_)
	else: failures+=1; push_error("FAIL: "+label_)
func ticks(count: int) -> void:
	for i in count: await physics_frame
func send_map(cells: PackedByteArray) -> void:
	sequence+=1
	var packet:=PackedByteArray()
	packet.resize(32+256*144/8)
	packet[0]=83; packet[1]=80; packet[2]=66; packet[3]=51
	packet[4]=3; packet.encode_u16(6,32)
	packet.encode_u32(8,9123); packet.encode_u32(12,sequence)
	packet.encode_u16(20,256); packet.encode_u16(22,144)
	packet.encode_u32(24,1); packet.encode_u32(28,256*144/8)
	for i in cells.size():
		if cells[i]: packet[32+(i>>3)]|=1<<(7-(i&7))
	game.receiver.ingest(packet,Time.get_ticks_msec())
func hold_map(cells: PackedByteArray,count: int) -> void:
	for i in count:
		if i%6==0: send_map(cells)
		await physics_frame

func run() -> void:
	game=preload("res://scripts/main.gd").new()
	game.listen_port=17048
	root.add_child(game)
	var empty:=PackedByteArray()
	empty.resize(256*144)
	await hold_map(empty,30)
	check(game.waiting_support and game.cube.freeze and not game.cube.visible,"empty camera map waits without an endless falling loop")
	var cells:=empty.duplicate()
	# Platform is far above AND to the right of the old (128,563) spawn.
	for y in range(58,62):
		for x in range(100,170): cells[y*256+x]=1
	await hold_map(cells,100)
	check(game.cube.grounded and game.cube.position.x>500 and game.cube.position.y<290,"player spawns and stands on floating off-center camera shadow")
	check(game.terrain.cells==cells and game.status().solid_cells==280,"decoded black/white map matches exact collision occupancy")
	check(game.display_mask&2 and game.profile=="camera","default live window shows reconstructed terrain")
	check(game.respawns==1,"stable mask does not continuously reset the player")
	var before: int=game.respawns
	game.cube.request_reset(Vector2(50,800))
	await hold_map(cells,100)
	check(game.cube.grounded and game.respawns==before+1,"falling off respawns on actual shadow, not the old demo coordinates")
	await hold_map(empty,180)
	check(game.terrain.solid_cells==0 and game.waiting_support and game.cube.freeze,"removing support clears collision and eventually waits for a new platform")
	var paused_respawns: int=game.respawns
	await hold_map(empty,120)
	check(game.respawns==paused_respawns,"empty map never loops respawns or adds hidden support")
	var circle:=empty.duplicate()
	for y in range(40,100):
		for x in range(100,160):
			if Vector2(x-130,y-70).length()<28: circle[y*256+x]=1
	await hold_map(circle,45)
	check(not game.waiting_support and game.cube.position.y<300,"curved camera silhouette also offers a valid starting surface")
	var thin:=empty.duplicate()
	for y in range(30,130): thin[y*256+80]=1
	game.terrain.apply_map(thin,256,144)
	check(is_nan(game.terrain.supported_position(Vector2(400,200)).x),"one-cell pole is not mistaken for a stable spawn surface")
	game.queue_free()
	await create_timer(0.2).timeout
	print("LIVE_MAP_TESTS: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)
