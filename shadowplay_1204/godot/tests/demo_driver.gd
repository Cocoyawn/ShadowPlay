extends Node
## Scripted ordinary editor/controller input; no route teleports or synthetic collisions.
var scene
var t:=0.0
var auto_quit:=true
var edit_intro:=true
var landed_positions: Array[Vector2]=[]
var stage:=0
var launched:=false
var air_used:=false
var launch_time:=0.0
var rest_until:=2.8
var destinations: Array[Vector2]=preload("res://scripts/playground_map.gd").ROUTE
var did_begin:=false
var did_end:=false
func _physics_process(delta: float) -> void:
	t+=delta
	var cube=scene.cube
	if edit_intro and t<2.4:
		if not did_begin:
			did_begin=true
			scene.set_building(true)
			scene.start_drag(Vector2(280,602))
		# Move the rod out and return it, demonstrating real bitmap rebuilds.
		var phase:=clampf((t-0.4)/1.6,0,1)
		scene.drag_to(Vector2(280+sin(phase*PI)*52,602-sin(phase*PI)*45))
		return
	if not did_end:
		did_end=true
		scene.set_building(false)
		if not edit_intro: rest_until=0.7
	if scene.completed:
		cube.move_axis=0
		cube.roll_axis=0
	elif stage<destinations.size():
		var target: float=destinations[stage].x
		cube.move_axis=clampf((target-cube.position.x)/48.0,-1,1) if launched else 0.0
		cube.roll_axis=0
		if not launched and t>=rest_until and cube.grounded:
			cube.request_jump()
			launched=true
			launch_time=t
		if launched and not air_used and t-launch_time>0.29:
			cube.request_jump()
			air_used=true
		if launched and t-launch_time>0.60 and cube.grounded and absf(cube.position.x-target)<18 and absf(cube.position.y-(destinations[stage].y-14))<32:
			print("DEMO_LAND stage=",stage," position=",cube.position," time=",t)
			landed_positions.append(cube.position)
			stage+=1
			launched=false
			air_used=false
			rest_until=t+0.30
	else: cube.move_axis=0
	if auto_quit and t>30: get_tree().quit()
