extends Node2D
const P=preload("res://scripts/palette.gd")
var clock:=0.0
var foreground:=false
var stars: Array[Vector3]=[]
func _ready() -> void:
	var rect:=ColorRect.new()
	rect.size=Vector2(1280,720)
	rect.mouse_filter=Control.MOUSE_FILTER_IGNORE
	var mat:=ShaderMaterial.new()
	mat.shader=preload("res://shaders/night.gdshader")
	rect.material=mat
	rect.z_index=-1
	add_child(rect)
	var rng:=RandomNumberGenerator.new()
	rng.seed=1174
	for i in 62: stars.append(Vector3(rng.randf_range(50,1230),rng.randf_range(60,535),rng.randf_range(0.4,1.5)))
func _process(delta: float) -> void:
	clock+=delta
	queue_redraw()
func _draw() -> void:
	for i in stars.size():
		var p:=stars[i]
		draw_circle(Vector2(p.x,p.y),p.z,Color(P.INK,0.12+0.13*(0.5+0.5*sin(clock*0.35+i))))
	# Matte moon, a faint orbital engraving, and mist. The playable silhouette stays distinct.
	var moon:=Vector2(1022,132)
	for i in range(24,0,-1): draw_circle(moon,42+i*2,Color(P.GOLD,0.0015))
	draw_circle(moon,32,Color("c8bbc3"),true,-1,true)
	draw_circle(moon+Vector2(10,-8),31,Color("22283e"),true,-1,true)
	draw_arc(moon,49,0.1,2.9,80,Color(P.INK,0.10),1,true)
	draw_circle(moon+Vector2(-47,14),2,Color(P.GOLD,0.4))
	for i in 4:
		var y:=660+i*14
		draw_line(Vector2(74,y),Vector2(1206,y),Color(P.INK,0.012*(4-i)),1,true)
	# A distant, non-solid horizon well below the route.
	draw_polyline(PackedVector2Array([Vector2(0,700),Vector2(140,684),Vector2(350,696),Vector2(595,675),Vector2(850,690),Vector2(1100,667),Vector2(1280,685)]),Color("51445d"),1,true)
