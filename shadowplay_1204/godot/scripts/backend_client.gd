extends Node
signal scene_loaded(objects: Array)
var base_url:="http://127.0.0.1:8787"
var online:=false
var state: Dictionary={}
var last_error:=""
var enabled:=false
var timer:=0.0
var poll_busy:=false
var write_busy:=false
var objects_pending: Array=[]
var has_pending:=false
var want_scene:=false
var poll_path:=""
var poll_http:=HTTPRequest.new()
var write_http:=HTTPRequest.new()
func _ready() -> void:
	add_child(poll_http)
	add_child(write_http)
	poll_http.timeout=1.2
	write_http.timeout=1.2
	poll_http.request_completed.connect(_on_poll)
	write_http.request_completed.connect(_on_write)
func reset() -> void:
	want_scene=true
	state={}
	online=false
	timer=1.0
func submit_objects(objects: Array) -> void:
	objects_pending=objects.duplicate(true)
	has_pending=true
func _process(delta: float) -> void:
	if not enabled: return
	timer+=delta
	if not poll_busy and timer>=0.6:
		timer=0
		poll_path="/scene" if want_scene and online else "/status"
		poll_busy=true
		var err:=poll_http.request(base_url+"/api/v1"+poll_path)
		if err!=OK: poll_busy=false; online=false
	if not write_busy and has_pending:
		has_pending=false
		write_busy=true
		var err:=write_http.request(base_url+"/api/v1/objects",["Content-Type: application/json"],HTTPClient.METHOD_PUT,JSON.stringify({"objects":objects_pending}))
		if err!=OK: write_busy=false; last_error=error_string(err)
func _on_poll(result: int,code: int,_headers: PackedStringArray,body: PackedByteArray) -> void:
	poll_busy=false
	if result!=HTTPRequest.RESULT_SUCCESS or code!=200:
		online=false
		return
	var parser:=JSON.new()
	if parser.parse(body.get_string_from_utf8())!=OK or not parser.data is Dictionary:
		online=false
		return
	var parsed: Dictionary=parser.data
	online=true
	if poll_path=="/scene":
		want_scene=false
		if parsed.get("objects") is Array: scene_loaded.emit(parsed.objects)
	else: state=parsed
func _on_write(result: int,code: int,_headers: PackedStringArray,body: PackedByteArray) -> void:
	write_busy=false
	last_error="" if result==HTTPRequest.RESULT_SUCCESS and code==200 else body.get_string_from_utf8()
