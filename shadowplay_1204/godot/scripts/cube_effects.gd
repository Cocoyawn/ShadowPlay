extends Node2D
const P=preload("res://scripts/palette.gd")
var cube
const TRAIL_LIFE:=0.48
const TRAIL_SPACING:=4.0
const MAX_TRAIL_POINTS:=100
var trail: Array[Dictionary]=[]

func _ready() -> void:
	cube.reset_requested.connect(clear_trail)

func clear_trail() -> void:
	trail.clear()
	queue_redraw()

func _process(delta: float) -> void:
	for i in range(trail.size()-1,-1,-1):
		trail[i].life-=delta
		if trail[i].life<=0: trail.remove_at(i)
	if cube!=null and cube.visible and not cube.freeze:
		var point: Vector2=cube.global_position
		if not trail.is_empty() and point.distance_to(trail[-1].position)>120:
			trail.clear()
		if cube.linear_velocity.length()>40:
			if trail.is_empty():
				trail.append({"position":point,"life":TRAIL_LIFE})
			else:
				var last: Vector2=trail[-1].position
				var distance:=last.distance_to(point)
				if distance>=TRAIL_SPACING:
					var steps:=mini(24,ceili(distance/TRAIL_SPACING))
					for step in range(1,steps+1):
						var fraction:=float(step)/steps
						trail.append({"position":last.lerp(point,fraction),"life":TRAIL_LIFE-delta*(1.0-fraction)})
	while trail.size()>MAX_TRAIL_POINTS: trail.pop_front()
	queue_redraw()

func draw_trail() -> void:
	# Age controls hue, width and opacity; every sample stays in world space.
	for i in range(1,trail.size()):
		var freshness:=clampf(float(trail[i].life)/TRAIL_LIFE,0,1)
		var opacity:=freshness*freshness
		var tint:=P.TEAL.lerp(P.LIME,pow(freshness,2.0))
		var start:=to_local(trail[i-1].position)
		var end:=to_local(trail[i].position)
		if start.distance_squared_to(end)<0.01: continue
		for band in [[23.0,0.045],[12.0,0.15],[3.0,0.32]]:
			var width: float=maxf(0.4,band[0]*freshness)
			var color:=Color(tint,opacity*band[1])
			draw_line(start,end,color,width,true)
			draw_circle(end,width*0.5,color,true,-1,true)

func _draw() -> void:
	if cube==null or not cube.visible: return
	draw_trail()
	for mote in cube.motes:
		var a: float=mote.life/.18
		draw_circle(mote.position,3.2*a,Color(P.MINT,a*.5))
	for ring in cube.rings:
		var t: float=1-ring.life/.32
		draw_arc(ring.position,lerpf(12,34,t),0,TAU,40,Color(P.MINT,(1-t)*.85),2,true)
	for i in range(14,0,-1):
		var f:=float(i)/14
		draw_circle(cube.position,16+37*f,Color(P.MINT,(1-f)*.028))
	if cube.land_flash>0: draw_arc(cube.position,19,0,TAU,24,Color(P.MINT,cube.land_flash*.55),1.4,true)
