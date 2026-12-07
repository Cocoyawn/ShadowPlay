extends RigidBody2D
## Physical rotating cube with two jumps, variable jump height and buffered landing.
const Palette = preload("res://scripts/palette.gd")
const RUN_SPEED := 280.0
const GROUND_ACCEL := 2200.0
const AIR_ACCEL := 1650.0
const GROUND_BRAKE := 3000.0
const AIR_BRAKE := 850.0
const FIRST_JUMP := 610.0
const AIR_JUMP := 565.0
const COYOTE_TIME := 0.10
const BUFFER_TIME := 0.14
signal impact(speed: float, point: Vector2)
signal reset_requested
var previous_velocity := Vector2.ZERO
var contact_normals: Array[Vector2] = []
var impact_cooldown := 0.0
var move_axis := 0.0
var roll_axis := 0.0
var jump_buffer := 0.0
var coyote := 0.0
var grounded := false
var pending_reset := Vector2(NAN,NAN)
var controls_enabled := true
var jump_count := 0 # Lifetime counter for telemetry/tests.
var jumps_used := 0 # Reset only on a genuine landing/reset.
var jump_held := false
var cut_pending := false
var last_contact_normal := Vector2.ZERO
var jump_flash := 0.0
var land_flash := 0.0
var effect_clock := 0.0
var motes: Array[Dictionary] = []
var rings: Array[Dictionary] = []

func _ready() -> void:
	mass = 1.0
	can_sleep = false
	contact_monitor = true
	max_contacts_reported = 16
	continuous_cd = RigidBody2D.CCD_MODE_CAST_SHAPE
	collision_layer = 2
	collision_mask = 1
	angular_damp = 2.3
	var material := PhysicsMaterial.new()
	material.friction = 0.16
	material.bounce = 0.0
	physics_material_override = material
	var rectangle := ConvexPolygonShape2D.new()
	rectangle.points=PackedVector2Array([Vector2(-10,-14),Vector2(10,-14),Vector2(14,-10),Vector2(14,10),Vector2(10,14),Vector2(-10,14),Vector2(-14,10),Vector2(-14,-10)])
	var collider := CollisionShape2D.new()
	collider.shape = rectangle
	add_child(collider)

func request_jump() -> void:
	if freeze or not controls_enabled: return
	jump_buffer = BUFFER_TIME
	jump_held = true
	cut_pending = false

func release_jump() -> void:
	jump_held = false
	cut_pending = true

func request_reset(point: Vector2) -> void:
	pending_reset = point
	sleeping = false
	motes.clear()
	rings.clear()
	contact_normals.clear()
	previous_velocity=Vector2.ZERO
	impact_cooldown=0.12
	reset_requested.emit()

func clear_input() -> void:
	jump_buffer=0
	jump_held=false
	cut_pending=false

func _integrate_forces(state: PhysicsDirectBodyState2D) -> void:
	if not is_nan(pending_reset.x):
		state.transform = Transform2D(0,pending_reset)
		state.linear_velocity = Vector2.ZERO
		state.angular_velocity = 0
		pending_reset = Vector2(NAN,NAN)
		clear_input()
		coyote = 0
		jumps_used = 0
		grounded = false
		return
	var was_grounded := grounded
	grounded = false
	impact_cooldown=maxf(0.0,impact_cooldown-state.step)
	var current_normals: Array[Vector2] = []
	var impact_speed:=0.0
	var impact_point:=state.transform.origin
	for index in state.get_contact_count():
		var normal := state.get_contact_local_normal(index)
		current_normals.append(normal)
		var existing:=false
		for old_normal in contact_normals:
			if old_normal.dot(normal)>0.8: existing=true; break
		var relative_velocity:=previous_velocity-state.get_contact_collider_velocity_at_position(index)
		var approach_speed:=maxf(0.0,-relative_velocity.dot(normal))
		if not existing and approach_speed>impact_speed:
			impact_speed=approach_speed
			impact_point=state.get_contact_collider_position(index)
		last_contact_normal = normal
		# Ignore residual takeoff contacts, so they cannot refill the air jump.
		var relative_y:=state.linear_velocity.y-state.get_contact_collider_velocity_at_position(index).y
		if normal.dot(Vector2.UP) > 0.55 and relative_y >= -30:
			grounded = true
	contact_normals=current_normals
	if impact_speed>65.0 and impact_cooldown<=0 and controls_enabled and not freeze:
		impact_cooldown=0.16
		impact.emit(impact_speed,impact_point)
	previous_velocity=state.linear_velocity
	if grounded:
		coyote = COYOTE_TIME
		jumps_used = 0
		if not was_grounded:
			land_flash = 1.0
	else:
		coyote = maxf(0,coyote-state.step)
		# Walking off a ledge leaves one air jump, not two extra midair jumps.
		if coyote<=0 and jumps_used==0: jumps_used=1
	if not controls_enabled: return
	var target := clampf(move_axis,-1,1)*RUN_SPEED
	var acceleration := GROUND_ACCEL if grounded else AIR_ACCEL
	if absf(move_axis)<0.05: acceleration=GROUND_BRAKE if grounded else AIR_BRAKE
	var motor := clampf((target-state.linear_velocity.x)/state.step,-acceleration,acceleration)
	state.apply_central_force(Vector2(motor,0))
	if absf(roll_axis)>0.1:
		state.apply_torque(roll_axis*15000.0)
	elif grounded:
		# Settle to the nearest square face, without locking genuine rolling input.
		var angle:=state.transform.get_rotation()
		var target_angle:=roundf(angle/(PI/2.0))*(PI/2.0)
		var angle_error:=wrapf(target_angle-angle,-PI,PI)
		state.apply_torque(clampf(angle_error*17000.0-state.angular_velocity*3600.0,-12000,12000))
	else:
		state.apply_torque(-state.angular_velocity*280.0)
	state.angular_velocity = clampf(state.angular_velocity,-8.0,8.0)
	if jump_buffer>0 and (coyote>0 or jumps_used<2):
		var first := coyote>0
		var speed := FIRST_JUMP if first else AIR_JUMP
		if not jump_held: speed=minf(speed,245.0)
		state.apply_central_impulse(Vector2(0,-speed-state.linear_velocity.y))
		jumps_used = 1 if first else 2
		jump_buffer = 0
		coyote = 0
		grounded = false
		jump_count += 1
		jump_flash = 1.0
		rings.append({"position":state.transform.origin,"life":0.32,"air":not first})
	jump_buffer=maxf(0,jump_buffer-state.step)
	if cut_pending:
		if state.linear_velocity.y < -245.0: state.linear_velocity.y=-245.0
		cut_pending=false
	# Crisp descent; the ascent keeps the original 1500 px/s² gravity.
	if not grounded and state.linear_velocity.y>35:
		state.apply_central_force(Vector2(0,850.0))
	if state.linear_velocity.y>980: state.linear_velocity.y=980
	previous_velocity=state.linear_velocity

func _process(delta: float) -> void:
	jump_flash=maxf(0,jump_flash-delta*4.2)
	land_flash=maxf(0,land_flash-delta*6)
	effect_clock+=delta
	if visible and not freeze and linear_velocity.length()>95 and effect_clock>0.035:
		effect_clock=0
		motes.append({"position":global_position,"life":0.18})
	for i in range(motes.size()-1,-1,-1):
		motes[i].life-=delta
		if motes[i].life<=0: motes.remove_at(i)
	for i in range(rings.size()-1,-1,-1):
		rings[i].life-=delta
		if rings[i].life<=0: rings.remove_at(i)
	queue_redraw()

func _draw() -> void:
	var outline:=PackedVector2Array([Vector2(-10,-14),Vector2(10,-14),Vector2(14,-10),Vector2(14,10),Vector2(10,14),Vector2(-10,14),Vector2(-14,10),Vector2(-14,-10)])
	draw_colored_polygon(outline,Palette.MINT)
	draw_colored_polygon(PackedVector2Array([Vector2(-10,-14),Vector2(10,-14),Vector2(10,-9),Vector2(-10,-9)]),Palette.LIME)
	draw_colored_polygon(PackedVector2Array([Vector2(10,-9),Vector2(14,-10),Vector2(14,10),Vector2(10,14),Vector2(10,9)]),Palette.TEAL)
	draw_rect(Rect2(-8,-8,16,16),Color(Palette.LIME,0.18))
	draw_rect(Rect2(-4,-4,8,8),Palette.LIME,false,1)
	outline.append(outline[0])
	draw_polyline(outline,Color(Palette.LIME,0.8),1,true)
	if jump_flash>0:
		draw_polyline(outline,Color(Palette.LIME,jump_flash),2,true)
