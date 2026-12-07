extends SceneTree
func _initialize() -> void: start.call_deferred()
func start() -> void:
	var scene=preload("res://scripts/main.gd").new()
	scene.demo_mode=true
	scene.debug_tools=true
	root.add_child(scene)
	var driver=preload("res://tests/demo_driver.gd").new()
	driver.scene=scene
	driver.process_physics_priority=100
	root.add_child(driver)
