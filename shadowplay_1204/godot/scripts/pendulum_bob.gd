extends RigidBody2D
const P=preload("res://scripts/palette.gd")
const RADIUS:=17.0
var initial_transform:=Transform2D.IDENTITY
var reset_pending:=false

func _ready() -> void:
	mass=3.0
	gravity_scale=0.55
	linear_damp=0.012
	angular_damp=0.012
	can_sleep=false
	continuous_cd=RigidBody2D.CCD_MODE_CAST_SHAPE
	var material:=PhysicsMaterial.new()
	material.bounce=0.98
	material.friction=0.0
	physics_material_override=material
	var shape:=CollisionShape2D.new()
	var circle:=CircleShape2D.new()
	circle.radius=RADIUS
	shape.shape=circle
	add_child(shape)

func _integrate_forces(state: PhysicsDirectBodyState2D) -> void:
	if reset_pending:
		state.transform=initial_transform
		state.linear_velocity=Vector2.ZERO
		state.angular_velocity=0
		reset_pending=false

func _draw() -> void:
	draw_circle(Vector2.ZERO,RADIUS,Color("2a454c"),true,-1,true)
	draw_circle(Vector2.ZERO,RADIUS,Color(P.TEAL,0.68),false,1.3,true)
	draw_arc(Vector2.ZERO,12,-2.7,-0.8,24,Color(P.LIME,0.45),1.6,true)
	draw_circle(Vector2(-5,-6),3,Color(P.LIME,0.3),true,-1,true)
