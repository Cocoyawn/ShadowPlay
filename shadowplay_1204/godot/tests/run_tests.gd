extends SceneTree
const Protocol = preload("res://scripts/map_protocol.gd")
const Terrain = preload("res://scripts/terrain.gd")
const Receiver = preload("res://scripts/receiver.gd")
const Cube = preload("res://scripts/cube.gd")
var checks := 0
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(condition: bool,message: String) -> void:
	checks += 1
	if not condition:
		failures += 1
		push_error("FAIL: "+message)
	else:
		print("PASS: "+message)

func ticks(n: int) -> void:
	for i in n:
		await physics_frame

func run() -> void:
	var fixture := FileAccess.get_file_as_bytes("res://tests/map_fixture.bin")
	var decoded: Dictionary = Protocol.decode(fixture,1)
	check(not decoded.has("error"),"decode Python packet in GDScript")
	if decoded.has("error"):
		quit(1)
		return
	check(decoded.cells[0]==1 and decoded.cells[127]==0 and decoded.cells[-1]==1,"MSB-first / top-left orientation")
	check(Protocol.decode(fixture,2).has("error"),"reject wrong calibration")
	check(Protocol.decode(PackedByteArray([0,1]),1).has("error"),"reject truncated packets")
	var v3:=FileAccess.get_file_as_bytes("res://tests/map_v3_fixture.bin")
	var decoded_v3:=Protocol.decode(v3,1)
	check(not decoded_v3.has("error") and decoded_v3.width==512 and decoded_v3.height==288,"SPB3 high-resolution header is decoded")
	var model=preload("res://scripts/atelier_map.gd").new()
	check(decoded_v3.cells==model.make_mask(),"Python and Godot silhouette rasterizers match cell-for-cell")
	var malformed:=v3.duplicate()
	malformed.encode_u16(20,511)
	check(Protocol.decode(malformed,1).has("error"),"SPB3 rejects unsupported dimensions")
	check(Protocol.decode(v3.slice(0,v3.size()-1),1).has("error"),"SPB3 rejects truncated full snapshot")
	check(Protocol.decode(v3,2).has("error"),"SPB3 rejects different calibration")
	malformed=v3.duplicate()
	malformed.encode_u8(5,1)
	check(Protocol.decode(malformed,1).has("error"),"SPB3 rejects unknown flags")
	var rx := Receiver.new()
	check(rx.ingest(fixture,1000),"first packet accepted")
	check(not rx.ingest(fixture,1001),"duplicate rejected")
	var newer := fixture.duplicate()
	newer.encode_u32(12,43)
	check(rx.ingest(newer,1002),"newer packet accepted")
	check(rx.take_latest().sequence==43,"latest-wins queue")
	var restart := fixture.duplicate()
	restart.encode_u32(8,456)
	check(not rx.ingest(restart,1100),"active-session conflict rejected")
	check(rx.ingest(restart,2200),"restart after lease timeout")
	rx.free()
	var terrain := Terrain.new()
	root.add_child(terrain)
	var hole := PackedByteArray()
	hole.resize(128*72)
	hole.fill(0)
	for y in range(20,50):
		for x in range(20,50):
			if x<24 or x>=46 or y<24 or y>=46: hole[y*128+x]=1
	check(terrain.apply_map(hole),"bitmap terrain applied")
	var area := 0
	for rect in terrain.rectangles: area += rect.get_area()
	check(area==900-22*22,"meshing exactly preserves occupied area and hole")
	check(not terrain.overlaps_box(Vector2(350,350),0),"hole is genuinely empty")
	check(terrain.overlaps_box(Vector2(215,350),0),"ring wall is solid")
	var before: int = terrain.mesh_updates
	terrain.apply_map(hole)
	check(terrain.mesh_updates==before,"unchanged maps do not rebuild geometry")
	var bad := PackedByteArray()
	bad.resize(128*72)
	for i in bad.size(): bad[i]=1 if (i%128+int(i/128))%2==0 else 0
	check(not terrain.apply_map(bad) and terrain.cells==hole,"noisy map preserves previous geometry")
	var floor_mask := PackedByteArray()
	floor_mask.resize(128*72)
	floor_mask.fill(0)
	for x in range(5,123): floor_mask[56*128+x]=1
	terrain.apply_map(floor_mask)
	check(terrain.overlaps_box(Vector2(250,565),0,5,true),"newly occupied cells are detected")
	terrain.apply_map(floor_mask)
	check(terrain.overlaps_box(Vector2(250,565),0,5) and not terrain.overlaps_box(Vector2(250,565),0,5,true),"unchanged support is not treated as new player occlusion")
	var remote_change:=floor_mask.duplicate()
	remote_change[10*128+100]=1
	terrain.apply_map(remote_change)
	check(not terrain.overlaps_box(Vector2(250,565),0,5,true) and terrain.overlaps_box(Vector2(1005,105),0,3,true),"remote map changes do not reclassify existing support")
	terrain.apply_map(floor_mask)
	var cube := Cube.new()
	cube.position=Vector2(250,420)
	root.add_child(cube)
	await ticks(150)
	print("GROUND: position=",cube.position," normal=",cube.last_contact_normal," grounded=",cube.grounded)
	check(cube.position.y>540 and cube.position.y<550 and cube.grounded,"cube lands on one-cell shadow platform")
	cube.request_jump()
	await ticks(4)
	check(cube.linear_velocity.y < -500 and cube.jump_count==1,"grounded jump impulse")
	cube.request_jump()
	await ticks(10)
	check(cube.jump_count==2 and cube.jumps_used==2,"second jump available in midair")
	cube.request_jump()
	await ticks(20)
	check(cube.jump_count==2,"third jump rejected while airborne")
	await ticks(130)
	var rotation_before: float = cube.rotation
	cube.roll_axis=1
	cube.move_axis=1
	await ticks(90)
	check(absf(cube.rotation-rotation_before)>.6,"physical cube rolls with torque")
	check(cube.position.x>270,"cube runs with force motor")
	cube.roll_axis=0
	cube.move_axis=0
	cube.request_reset(Vector2(250,420))
	await ticks(140)
	var height: float = cube.position.y
	floor_mask.fill(0)
	terrain.apply_map(floor_mask)
	await ticks(30)
	check(cube.position.y>height+20,"removing shadow removes supporting collision")
	print("GODOT_TESTS: ",checks," checks, ",failures," failures")
	cube.queue_free()
	terrain.queue_free()
	await process_frame
	quit(0 if failures==0 else 1)
