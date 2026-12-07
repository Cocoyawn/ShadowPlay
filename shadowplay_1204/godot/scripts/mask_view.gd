extends Node2D
## Exact binary collision visualization, isolated from every art layer.
var terrain
var mechanisms
func _process(_delta: float) -> void: queue_redraw()
func _draw() -> void:
	draw_rect(Rect2(0,0,1280,720),Color.BLACK)
	if terrain==null: return
	for rect in terrain.rectangles:
		draw_rect(Rect2(Vector2(rect.position)*terrain.cell_size,Vector2(rect.size)*terrain.cell_size),Color.WHITE)
	if mechanisms!=null: mechanisms.draw_mask(self)
