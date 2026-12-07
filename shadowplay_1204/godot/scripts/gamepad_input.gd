extends RefCounted
## Godot's standardized Xbox-style layout; one active controller at a time.
const DEADZONE:=0.22
var device:=-1
var focused:=true
var axes: Dictionary={}
var held: Dictionary={}
var suppressed: Dictionary={}

static func filtered(value: float) -> float:
	if absf(value)<=DEADZONE: return 0.0
	return signf(value)*clampf((absf(value)-DEADZONE)/(1.0-DEADZONE),0,1)

func clear_motion() -> void:
	axes.clear()
	suppressed=held.duplicate()

func set_focused(value: bool) -> void:
	focused=value
	clear_motion()
	if value:
		held.clear()
		suppressed.clear()

func release_device(id: int) -> bool:
	if id!=device: return false
	device=-1
	axes.clear()
	held.clear()
	suppressed.clear()
	return true

func down(button: int) -> bool:
	return focused and held.has(button) and not suppressed.has(button)

func axis_pair(left: int,right: int) -> float:
	if not focused: return 0.0
	var a:=filtered(float(axes.get(left,0.0)))
	var b:=filtered(float(axes.get(right,0.0)))
	return b if absf(b)>absf(a) else a

func move_axis() -> float:
	var pad:=float(down(JOY_BUTTON_DPAD_RIGHT))-float(down(JOY_BUTTON_DPAD_LEFT))
	return pad if pad!=0 else axis_pair(JOY_AXIS_LEFT_X,JOY_AXIS_RIGHT_X)

func edit_axis() -> Vector2:
	return Vector2(axis_pair(JOY_AXIS_LEFT_X,JOY_AXIS_RIGHT_X),axis_pair(JOY_AXIS_LEFT_Y,JOY_AXIS_RIGHT_Y)).limit_length(1)

func roll_axis() -> float:
	return float(down(JOY_BUTTON_X) or down(JOY_BUTTON_RIGHT_SHOULDER))-float(down(JOY_BUTTON_LEFT_SHOULDER))

func handle(event: InputEvent) -> String:
	if not focused: return ""
	if event is InputEventJoypadMotion:
		if event.axis not in [JOY_AXIS_LEFT_X,JOY_AXIS_RIGHT_X,JOY_AXIS_LEFT_Y,JOY_AXIS_RIGHT_Y]: return ""
		if device==-1 and absf(event.axis_value)>DEADZONE: device=event.device
		if event.device==device: axes[event.axis]=event.axis_value
		return ""
	if not event is InputEventJoypadButton: return ""
	if device==-1 and event.pressed: device=event.device
	if event.device!=device: return ""
	var was_down:=held.has(event.button_index)
	if not event.pressed:
		held.erase(event.button_index)
		suppressed.erase(event.button_index)
		return "jump_release" if was_down and event.button_index==JOY_BUTTON_A else ""
	if was_down: return "" # A held button can never retrigger a mode toggle.
	held[event.button_index]=true
	match event.button_index:
		JOY_BUTTON_A: return "jump"
		JOY_BUTTON_B: return "build_toggle"
		JOY_BUTTON_Y: return "mode_toggle"
		JOY_BUTTON_START: return "pause_toggle"
		JOY_BUTTON_BACK: return "restart"
		JOY_BUTTON_DPAD_LEFT: return "previous_object"
		JOY_BUTTON_DPAD_RIGHT: return "next_object"
		JOY_BUTTON_DPAD_UP: return "grow_object"
		JOY_BUTTON_DPAD_DOWN: return "shrink_object"
	return ""
