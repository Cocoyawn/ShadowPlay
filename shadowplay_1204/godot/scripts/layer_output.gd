extends Node
## One physics world, independent filtered render targets. PNG is a portable adapter.
const LAYERS: Dictionary={"background":1,"terrain":2,"player":4,"targets":8,"effects":16,"ui":32,"mask":64,"debug":128}
const BEAUTY:=63
var game
var viewports: Dictionary={}
var png_views: Dictionary={}
var native_layers: Dictionary={}
var exporting:=false
var output_dir:=""
var selected: Array[String]=["player","targets","mask"]
var fps:=15.0
var keep_sequence:=false
var timer:=0.0
var pending:=false
var frame_id:=0
var written:=0
var skipped:=0
var last_error:=""
var worker:=Thread.new()
var history: Array[String]=[]
signal frame_written(manifest: Dictionary)

static func parse_layers(value: String) -> Array[String]:
	var names: Array[String]=[]
	for part in value.split(",",false):
		var key:=part.strip_edges()
		if not LAYERS.has(key): return []
		if key not in names: names.append(key)
	return names
static func mask_for(names: Array[String]) -> int:
	var mask:=0
	for key in names: mask |= int(LAYERS.get(key,0))
	return mask
static func assign(node: Node,mask: int) -> void:
	if node is CanvasItem: node.visibility_layer=mask
	for child in node.get_children(): assign(child,mask)

func ensure_view(name_: String) -> SubViewport:
	if not LAYERS.has(name_): return null
	if viewports.has(name_): return viewports[name_]
	var vp:=SubViewport.new()
	vp.name="Output_"+name_
	vp.size=Vector2i(1280,720)
	vp.disable_3d=true
	vp.transparent_bg=true
	vp.canvas_cull_mask=LAYERS[name_]
	vp.render_target_update_mode=SubViewport.UPDATE_DISABLED
	add_child(vp)
	vp.world_2d=game.get_world_2d()
	viewports[name_]=vp
	return vp

func ensure_png_view(key: String) -> SubViewport:
	if png_views.has(key): return png_views[key]
	var source:=ensure_view(key)
	var output:=SubViewport.new()
	output.name="PNG_"+key
	output.size=Vector2i(1280,720)
	output.disable_3d=true
	output.transparent_bg=true
	output.render_target_update_mode=SubViewport.UPDATE_DISABLED
	output.world_2d=World2D.new()
	add_child(output)
	var rect:=TextureRect.new()
	rect.texture=source.get_texture()
	rect.size=Vector2(1280,720)
	rect.mouse_filter=Control.MOUSE_FILTER_IGNORE
	rect.texture_filter=CanvasItem.TEXTURE_FILTER_NEAREST
	var material:=ShaderMaterial.new()
	material.shader=preload("res://shaders/export_alpha.gdshader")
	rect.material=material
	output.add_child(rect)
	png_views[key]=output
	return output

func get_layer_texture(name_: String) -> ViewportTexture:
	# Extension point for a future native Spout / Syphon / NDI adapter.
	var vp:=ensure_view(name_)
	if vp==null: return null
	native_layers[name_]=true
	vp.render_target_update_mode=SubViewport.UPDATE_ALWAYS
	return vp.get_texture()
func release_layer_texture(name_: String) -> void:
	native_layers.erase(name_)
	if viewports.has(name_): viewports[name_].render_target_update_mode=SubViewport.UPDATE_DISABLED

func start_export(directory: String,names: Array[String],rate: float=15,sequence: bool=false) -> Error:
	if DisplayServer.get_name()=="headless":
		last_error="PNG layer export needs a graphical renderer, not --headless"
		return ERR_UNAVAILABLE
	if names.is_empty() or not is_finite(rate) or rate<1 or rate>30:
		last_error="export needs valid layers and a finite rate in 1..30"
		return ERR_INVALID_PARAMETER
	for key in names:
		if not LAYERS.has(key): return ERR_INVALID_PARAMETER
	if pending: return ERR_BUSY
	stop_export()
	var root:=ProjectSettings.globalize_path(directory)
	output_dir=root.path_join("run_%d_%d_%d"%[int(Time.get_unix_time_from_system()),OS.get_process_id(),Time.get_ticks_msec()])
	var err:=DirAccess.make_dir_recursive_absolute(output_dir)
	if err!=OK: last_error=error_string(err); return err
	selected=names.duplicate()
	fps=rate
	keep_sequence=sequence
	frame_id=0
	written=0
	skipped=0
	history.clear()
	last_error=""
	for key in selected: ensure_png_view(key)
	exporting=true
	timer=1.0/fps
	print("SHADOWPLAY_LAYER_EXPORT "+output_dir)
	return OK
func stop_export() -> void:
	exporting=false
	if worker.is_started(): accept_result(worker.wait_to_finish())
	for key in viewports:
		if not native_layers.has(key): viewports[key].render_target_update_mode=SubViewport.UPDATE_DISABLED
	for key in png_views: png_views[key].render_target_update_mode=SubViewport.UPDATE_DISABLED
func accept_result(result: Dictionary) -> void:
	if result.has("error"):
		last_error=result.error
		exporting=false
		push_error("Layer export: "+last_error)
		return
	written+=1
	history.append(result.folder)
	if not keep_sequence and history.size()>2:
		var old: String=history.pop_front()
		for key in selected:
			var remove_error:=DirAccess.remove_absolute(old.path_join(key+".png"))
			if remove_error!=OK: last_error="prune: "+error_string(remove_error)
		var remove_error:=DirAccess.remove_absolute(old)
		if remove_error!=OK: last_error="prune folder: "+error_string(remove_error)
	frame_written.emit(result.manifest)
func _process(delta: float) -> void:
	if worker.is_started() and not worker.is_alive(): accept_result(worker.wait_to_finish())
	if not exporting: return
	timer+=delta
	if timer<1.0/fps or pending: return
	timer=0
	if worker.is_started(): skipped+=1; return
	capture()
func capture() -> void:
	pending=true
	for key in selected:
		viewports[key].render_target_update_mode=SubViewport.UPDATE_ONCE if not native_layers.has(key) else SubViewport.UPDATE_ALWAYS
		png_views[key].render_target_update_mode=SubViewport.UPDATE_ONCE
	await RenderingServer.frame_post_draw
	if not exporting: pending=false; return
	var images: Dictionary={}
	for key in selected:
		var img: Image=png_views[key].get_texture().get_image()
		if img==null or img.is_empty():
			last_error="empty render target: "+key
			exporting=false
			pending=false
			return
		images[key]=img
	frame_id+=1
	var manifest: Dictionary={"version":1,"alpha_mode":"straight","frame_id":frame_id,"timestamp_ms":Time.get_ticks_msec(),"width":1280,"height":720,
		"source":game.source_label(),"source_sequence":game.last_applied_sequence,"stale":not game.demo_mode and game.receiver.stale(Time.get_ticks_msec()),
		"grid":[game.terrain.width,game.terrain.height],"layers":{},"target_fps":fps,"skipped":skipped}
	var folder:=output_dir.path_join("frame_%08d"%frame_id)
	for key in selected: manifest.layers[key]="frame_%08d/%s.png"%[frame_id,key]
	var err:=worker.start(write_snapshot.bind(images,manifest,folder,output_dir))
	if err!=OK: last_error=error_string(err); exporting=false
	pending=false
func write_snapshot(images: Dictionary,manifest: Dictionary,folder: String,root: String) -> Dictionary:
	var err:=DirAccess.make_dir_recursive_absolute(folder)
	if err!=OK: return {"error":error_string(err)}
	for key in images:
		err=images[key].save_png(folder.path_join(key+".png"))
		if err!=OK: return {"error":"PNG "+key+": "+error_string(err)}
	var temp:=root.path_join("latest.json.tmp")
	var file:=FileAccess.open(temp,FileAccess.WRITE)
	if file==null: return {"error":"cannot write manifest"}
	file.store_string(JSON.stringify(manifest,"\t"))
	file.close()
	err=DirAccess.rename_absolute(temp,root.path_join("latest.json"))
	if err!=OK: return {"error":"manifest publish: "+error_string(err)}
	return {"folder":folder,"manifest":manifest}
func _exit_tree() -> void:
	exporting=false
	if worker.is_started(): worker.wait_to_finish()
