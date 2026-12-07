extends SceneTree
const Cube=preload("res://scripts/cube.gd")
const Terrain=preload("res://scripts/terrain.gd")
const Demo=preload("res://scripts/atelier_map.gd")
var checks:=0
var failures:=0
var cube
var terrain
func _initialize() -> void: run.call_deferred()
func check(ok: bool, description: String) -> void:
	checks+=1
	if not ok:
		failures+=1
		push_error("FAIL: "+description)
	else: print("PASS: "+description)
func ticks(n: int) -> void:
	for i in n: await physics_frame
func settle() -> void:
	cube.move_axis=0
	cube.roll_axis=0
	cube.request_reset(Vector2(300,500))
	await ticks(95)
func jump_height(release_after: int) -> float:
	await settle()
	var origin: float=cube.position.y
	var minimum:=origin
	cube.request_jump()
	for i in 95:
		await physics_frame
		if i==release_after: cube.release_jump()
		minimum=minf(minimum,cube.position.y)
	return origin-minimum
func run() -> void:
	terrain=Terrain.new()
	root.add_child(terrain)
	var floor_mask:=PackedByteArray()
	floor_mask.resize(128*72)
	floor_mask.fill(0)
	for x in range(3,123): floor_mask[60*128+x]=1
	terrain.apply_map(floor_mask)
	cube=Cube.new()
	root.add_child(cube)
	var full_height: float=await jump_height(-1)
	var tap_height: float=await jump_height(4)
	print("HEIGHT: hold=",full_height," tap=",tap_height)
	check(full_height>100 and tap_height>15 and tap_height<full_height*0.6,"release gives a distinctly lower jump")
	await settle()
	cube.request_jump()
	await ticks(20)
	cube.request_jump()
	await ticks(20)
	check(cube.jumps_used==2,"two jumps consume both charges")
	await ticks(150)
	check(cube.grounded and cube.jumps_used==0,"landing restores both jumps")
	# Exhaust both jumps, then press within the landing buffer window.
	cube.request_jump()
	await ticks(10)
	cube.request_jump()
	await ticks(12)
	var buffered:=false
	var count_before: int=cube.jump_count
	for i in 170:
		await physics_frame
		if not buffered and cube.linear_velocity.y>100 and cube.position.y>553 and not cube.grounded:
			cube.request_jump()
			buffered=true
		if cube.jump_count>count_before: break
	check(buffered and cube.jump_count==count_before+1 and cube.linear_velocity.y<-450,"pre-landing input triggers a buffered ground jump")
	# Tap (press+release) before landing must stay a short buffered jump.
	await settle()
	cube.request_jump()
	await ticks(10)
	cube.request_jump()
	await ticks(12)
	buffered=false
	count_before=cube.jump_count
	for i in 170:
		await physics_frame
		if not buffered and cube.linear_velocity.y>100 and cube.position.y>553 and not cube.grounded:
			cube.request_jump()
			cube.release_jump()
			buffered=true
		if cube.jump_count>count_before: break
	check(buffered and cube.jump_count==count_before+1 and cube.linear_velocity.y>-300 and cube.linear_velocity.y<-150,"released buffered jump keeps the short-hop height")
	await settle()
	cube.move_axis=1
	await ticks(35)
	check(cube.linear_velocity.x>250,"ground acceleration reaches running speed promptly")
	cube.move_axis=0
	var stop_start: float=cube.position.x
	await ticks(24)
	check(absf(cube.linear_velocity.x)<5 and cube.position.x-stop_start<25,"release brakes within 25 pixels")
	await settle()
	cube.move_axis=1
	var max_tilt:=0.0
	for i in 70:
		await physics_frame
		max_tilt=maxf(max_tilt,absf(wrapf(cube.rotation,-PI/4,PI/4)))
	check(max_tilt<0.20,"ordinary running keeps the cube stable on its face")
	cube.move_axis=0
	await ticks(35)
	check(absf(cube.angular_velocity)<0.12,"release settles unwanted angular motion")
	cube.request_jump()
	cube.move_axis=1
	await ticks(20)
	cube.move_axis=-1
	await ticks(28)
	check(cube.linear_velocity.x<-50,"air control can reverse direction")
	await settle()
	cube.request_reset(Vector2(1205,550))
	await ticks(60)
	cube.move_axis=1
	for i in 80:
		await physics_frame
		if not cube.grounded: break
	await ticks(3)
	count_before=cube.jump_count
	cube.request_jump()
	await ticks(3)
	check(cube.jump_count==count_before+1 and cube.jumps_used==1,"coyote jump retains the air-jump charge")
	cube.move_axis=0
	cube.freeze=true
	cube.clear_input()
	cube.request_jump()
	check(cube.jump_buffer==0,"frozen player does not queue accidental jumps")
	var demo:=Demo.new()
	var bitmap: PackedByteArray=demo.make_mask(0)
	check(terrain.apply_map(bitmap,512,288),"fine demo bitmap builds within geometry budget")
	check(terrain.cell_size==2.5 and terrain.rectangles.size()<1800,"demo uses 2.5 px collision cells")
	check(not terrain.overlaps_box(Vector2(1095,574),0,13),"annulus hole is physically open")
	check(terrain.overlaps_box(Vector2(1095,523),0,5),"annulus rim is solid")
	check(terrain.overlaps_box(Vector2(765,550),0,5),"cone silhouette is solid")
	check(terrain.overlaps_box(Vector2(964,456),0,5) and not terrain.overlaps_box(Vector2(1024,456),0,5),"hyperboloid has a narrow waist")
	var rect_count: int=terrain.rectangles.size()
	var updates: int=terrain.mesh_updates
	terrain.apply_map(bitmap,512,288)
	check(terrain.mesh_updates==updates,"unchanged fine maps reuse geometry")
	demo.objects[0].x+=20
	terrain.apply_map(demo.make_mask(2),512,288)
	check(terrain.mesh_updates==updates+1,"translated rod updates real collision geometry")
	check(terrain.apply_map(floor_mask) and terrain.cell_size==10.0 and terrain.rectangles.size()==1,"switching back to live resolution rebuilds correct shape sizes")
	check(terrain.overlaps_box(Vector2(300,605),0,5) and not terrain.overlaps_box(Vector2(300,550),0,5),"live collision positions remain correct after resolution switch")
	print("DEMO_MESH: ",rect_count," rectangles")
	print("FEEL_TESTS: ",checks," checks, ",failures," failures")
	cube.queue_free()
	terrain.queue_free()
	await process_frame
	quit(0 if failures==0 else 1)
