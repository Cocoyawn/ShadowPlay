extends Node2D
const P=preload("res://scripts/palette.gd")
var game
var part:="effects"
var clock:=0.0
var bursts: Array[Dictionary]=[]
func burst(at: Vector2,color: Color=P.GOLD) -> void:
	bursts.append({"at":at,"life":1.0,"color":color})
func _process(delta: float) -> void:
	clock+=delta
	for i in range(bursts.size()-1,-1,-1):
		bursts[i].life-=delta*1.4
		if bursts[i].life<=0: bursts.remove_at(i)
	queue_redraw()
func panel(r: Rect2,color: Color,radius: int=22) -> void:
	var style:=StyleBoxFlat.new()
	style.bg_color=color
	style.set_corner_radius_all(radius)
	style.border_color=Color(P.INK,0.10)
	style.set_border_width_all(1)
	draw_style_box(style,r)
func diamond(p: Vector2,r: float,color: Color,filled: bool=true) -> void:
	if r<0.35: return
	var points:=PackedVector2Array([p+Vector2(0,-r),p+Vector2(r,0),p+Vector2(0,r),p+Vector2(-r,0)])
	if filled: draw_colored_polygon(points,color)
	else:
		points.append(points[0]); draw_polyline(points,color,1,true)
func glow(p: Vector2,radius: float,color: Color) -> void:
	for i in range(14,0,-1): draw_circle(p,radius+i*2.5,Color(color,0.0017*(15-i)))
func icon(p: Vector2,kind: String,color: Color) -> void:
	match kind:
		"build":
			draw_polyline(PackedVector2Array([p+Vector2(-9,6),p+Vector2(4,-7),p+Vector2(8,-3),p+Vector2(-5,10),p+Vector2(-10,11),p+Vector2(-9,6)]),color,1.6,true)
			draw_line(p+Vector2(1,-4),p+Vector2(5,0),color,1.4,true)
		"play": draw_colored_polygon(PackedVector2Array([p+Vector2(-5,-9),p+Vector2(8,0),p+Vector2(-5,9)]),color)
		"reset":
			draw_arc(p,8,-2.5,2.4,30,color,1.6,true)
			draw_polyline(PackedVector2Array([p+Vector2(-8,-9),p+Vector2(-8,-2),p+Vector2(-1,-4)]),color,1.6,true)
		"full":
			for x in [-1,1]:
				for y in [-1,1]: draw_polyline(PackedVector2Array([p+Vector2(x*4,y*9),p+Vector2(x*9,y*9),p+Vector2(x*9,y*4)]),color,1.5,true)
		"source":
			if game.demo_mode: icon(p,"block",color)
			else:
				draw_rect(Rect2(p-Vector2(10,7),Vector2(20,14)),color,false,1.5)
				draw_circle(p,4,color,false,1.5,true)
		"block":
			draw_polyline(PackedVector2Array([p+Vector2(0,-10),p+Vector2(9,-5),p+Vector2(9,5),p+Vector2(0,10),p+Vector2(-9,5),p+Vector2(-9,-5),p+Vector2(0,-10),p,p+Vector2(9,-5)]),color,1.4,true)
			draw_line(p+Vector2(-9,-5),p,color,1.4,true)
			draw_line(p,p+Vector2(0,10),color,1.4,true)
		"cone":
			draw_polyline(PackedVector2Array([p+Vector2(-10,8),p+Vector2(0,-10),p+Vector2(10,8)]),color,1.5,true)
			draw_arc(p+Vector2(0,6),10,0,PI,24,color,1.5,true)
		"sphere":
			draw_circle(p,9,color,false,1.5,true)
			draw_arc(p+Vector2(3,0),7,2,4,16,Color(color,0.45),1,true)
		"hyperboloid":
			for side in [-1,1]:
				var pts:=PackedVector2Array()
				for i in 17:
					var y: float=(i/16.0)*2-1
					pts.append(p+Vector2(side*sqrt(0.18+0.82*y*y)*9,y*10))
				draw_polyline(pts,color,1.5,true)
			draw_line(p+Vector2(-9,-10),p+Vector2(9,-10),color,1.5,true)
			draw_line(p+Vector2(-9,10),p+Vector2(9,10),color,1.5,true)
		"ring":
			draw_circle(p,10,color,false,1.5,true)
			draw_circle(p,5,color,false,1.5,true)
		"left","right":
			var sign_x:=1 if kind=="right" else -1
			draw_polyline(PackedVector2Array([p+Vector2(-3*sign_x,-7),p+Vector2(4*sign_x,0),p+Vector2(-3*sign_x,7)]),color,1.8,true)
		"jump":
			for y in [-4,4]: draw_polyline(PackedVector2Array([p+Vector2(-7,y+4),p+Vector2(0,y-3),p+Vector2(7,y+4)]),color,1.8,true)
		"delete":
			draw_rect(Rect2(p-Vector2(5,5),Vector2(10,14)),color,false,1.5)
			draw_line(p+Vector2(-8,-8),p+Vector2(8,-8),color,1.5,true)
			draw_line(p+Vector2(-3,-11),p+Vector2(3,-11),color,1.5,true)
func button(p: Vector2,kind: String,active: bool=false) -> void:
	draw_circle(p,22,Color(P.INK,0.10) if active else Color("172036",0.55))
	draw_arc(p,22,0,TAU,48,Color(P.GOLD,0.38) if active else Color(P.INK,0.10),1,true)
	icon(p,kind,P.GOLD if active else Color(P.INK,0.85))
func selection() -> void:
	if game.selected<0 or game.selected>=game.demo_generator.objects.size(): return
	var o: Dictionary=game.demo_generator.objects[game.selected]
	var center:=Vector2(o.x,o.y)
	var r:=deg_to_rad(o.rotation)
	for x in [-1,1]:
		for y in [-1,1]:
			var corner:=Vector2(x*(o.w*0.5+10),y*(o.h*0.5+10))
			draw_polyline(PackedVector2Array([center+(corner-Vector2(x*10,0)).rotated(r),center+corner.rotated(r),center+(corner-Vector2(0,y*10)).rotated(r)]),P.GOLD,1.5,true)
	var handle:=center+Vector2(0,-o.h*.5-32).rotated(r)
	draw_line(center+Vector2(0,-o.h*.5-10).rotated(r),handle,Color(P.GOLD,0.5),1,true)
	draw_circle(handle,4,P.GOLD,false,1.3,true)
	draw_circle(center,3,Color(P.GOLD,0.6))
	if game.dragging:
		draw_dashed_line(Vector2(center.x,100),Vector2(center.x,614),Color(P.GOLD,0.16),1,5)
		draw_dashed_line(Vector2(50,center.y),Vector2(1230,center.y),Color(P.GOLD,0.16),1,5)
func _draw() -> void:
	if game==null or game.blank_mode: return
	if part=="debug":
		if game.calibration_mode:
			for p in [Vector2(20,20),Vector2(1260,20),Vector2(1260,700),Vector2(20,700),Vector2(640,360)]:
				draw_line(p-Vector2(15,0),p+Vector2(15,0),Color("518fff"),2)
				draw_line(p-Vector2(0,15),p+Vector2(0,15),Color("518fff"),2)
		if game.debug_mode:
			draw_string(ThemeDB.fallback_font,Vector2(220,711),"%s | %dx%d | %d shapes | export %d | %s"%[game.source_label(),game.terrain.width,game.terrain.height,game.terrain.rectangles.size(),game.layers.written,game.layers.last_error],HORIZONTAL_ALIGNMENT_LEFT,-1,13,P.INK)
		return
	if game.calibration_mode: return
	if part=="targets": draw_targets(); return
	if part=="effects": draw_effects(); return
	if part=="ui": draw_ui()

func draw_targets() -> void:
	if not game.map_ready: return
	var beauty: bool=game.night_mode()
	for i in game.seed_points.size():
		if game.collected[i]: continue
		var p: Vector2=game.seed_points[i]+Vector2(0,sin(clock*1.7+i)*3)
		diamond(p,6.5,P.GOLD if beauty else P.MINT)
		draw_arc(p,14,clock*.5,clock*.5+PI*1.3,32,Color(P.GOLD if beauty else P.MINT,0.38),1,true)
	var goal: Vector2=game.goal_point
	var ready: bool=game.collected.all(func(x): return x)
	var color:=P.GOLD if ready else Color(P.INK,0.3)
	draw_arc(goal,32,0,TAU,96,color,1.6,true)
	draw_arc(goal,38,-clock*.2,-clock*.2+PI*1.3,72,Color(color,0.3),1,true)
	for i in 3: diamond(goal+Vector2((i-1)*13,0),3.2,P.GOLD if game.collected[i] else Color(P.INK,0.25),game.collected[i])
	if game.demo_mode:
		draw_circle(Vector2(70,620),3,P.MINT)

func draw_effects() -> void:
	if game.map_ready:
		if game.night_mode():
			for i in game.seed_points.size():
				if not game.collected[i]: glow(game.seed_points[i]+Vector2(0,sin(clock*1.7+i)*3),5,P.GOLD)
			glow(game.goal_point,26,P.GOLD if game.collected.all(func(x): return x) else Color(P.INK,0.3))
		if game.completed:
			var expand: float=minf(game.win_time*90,220)
			draw_arc(game.goal_point,40+expand,0,TAU,128,Color(P.GOLD,maxf(0,0.3-game.win_time*.07)),1.3,true)
			for i in 24:
				var a:=i*TAU/24.0+clock*.1
				var p: Vector2=game.goal_point+Vector2(cos(a),sin(a))*minf(game.win_time*65,115)
				diamond(p,2,Color(P.GOLD,0.6))
	for b in bursts:
		var progress: float=1-b.life
		draw_arc(b.at,8+progress*45,0,TAU,60,Color(b.color,b.life*.55),1.4,true)
		for i in 8:
			var p: Vector2=b.at+Vector2.from_angle(i*TAU/8)*(10+progress*38)
			diamond(p,2*b.life,Color(b.color,b.life))

func draw_ui() -> void:
	if game.building: selection()
	if game.hud_visible:
		panel(Rect2(30,25,163,46),Color("141b30",0.70),23)
		icon(Vector2(55,48),"source",P.INK)
		var health:=P.MINT if (game.demo_mode or (game.map_ready and not game.receiver.stale(Time.get_ticks_msec()))) else Color("ffbc84")
		draw_circle(Vector2(97,48),3.5,health)
		var source_text: String=("DEMO" if game.demo_mode else "LIVE")+" · "+("Y" if game.gamepad.device>=0 else "D")
		draw_string(ThemeDB.fallback_font,Vector2(112,53),source_text,HORIZONTAL_ALIGNMENT_LEFT,-1,13,P.INK)
		if game.editable():
			panel(Rect2(583,25,114,46),Color("141b30",0.70),23)
			button(Vector2(611,48),"build",game.building)
			button(Vector2(669,48),"play",not game.building)
		button(Vector2(1155,48),"reset",game.completed)
		button(Vector2(1211,48),"full")
		for i in 3: diamond(Vector2(543+i*18,48),3.2,P.GOLD if game.collected[i] else Color(P.INK,0.23),game.collected[i])
		if game.building and game.editable():
			panel(Rect2(468,639,344,56),Color("141b30",0.82),28)
			for i in 5: button(Vector2(500+i*56,667),["block","cone","sphere","hyperboloid","ring"][i])
			button(Vector2(780,667),"delete",game.selected>=0)
		else:
			button(Vector2(65,660),"left",game.mouse_action=="left" or "left" in game.held_pointers.values())
			button(Vector2(122,660),"right",game.mouse_action=="right" or "right" in game.held_pointers.values())
			button(Vector2(1196,655),"jump",game.mouse_action=="jump" or "jump" in game.held_pointers.values())
			for i in 2: diamond(Vector2(1185+i*22,695),3.2,P.MINT if i>=game.cube.jumps_used else Color(P.INK,0.2))
		if game.checkpoint_active: draw_circle(Vector2(640,677),3,P.GOLD)
		if game.gamepad.device>=0 and not game.debug_mode:
			var hint:="Sticks Move   A Jump   X Rotate   Y Mode   B Edit   Menu Pause"
			if game.building: hint="Sticks Move Object   X / LB Rotate   D-pad Select / Size   B Play"
			elif not game.editable(): hint="Sticks Move   A Jump   X Rotate   Y Demo   Menu Pause"
			draw_string(ThemeDB.fallback_font,Vector2(280,710),hint,HORIZONTAL_ALIGNMENT_CENTER,720,12,Color(P.INK if game.night_mode() else P.SHADOW,0.72))
