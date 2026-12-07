extends SceneTree
var checks:=0
var failures:=0

func _initialize() -> void: run.call_deferred()
func check(ok: bool, label_: String) -> void:
	checks+=1
	if ok: print("PASS: "+label_)
	else: failures+=1; push_error("FAIL: "+label_)
func ticks(count: int) -> void:
	for i in count: await physics_frame
func press_d(game, echo_: bool=false, pressed_: bool=true) -> void:
	var event:=InputEventKey.new()
	event.keycode=KEY_D
	event.physical_keycode=KEY_D
	event.pressed=pressed_
	event.echo=echo_
	game._unhandled_input(event)

func run() -> void:
	var game=preload("res://scripts/main.gd").new()
	game.listen_port=17043
	root.add_child(game)
	await ticks(3)
	check(not game.demo_mode and game.cube.freeze and not game.map_ready,"default live waits for external map")
	check(game.profile=="camera" and game.display_mask==62,"live displays the received terrain on a bright canvas")
	press_d(game)
	await ticks(3)
	check(game.demo_mode and game.map_ready and game.editable(),"D enables playable demo without debug flag")
	check(game.profile=="night" and game.mechanisms.visible,"demo restores night scene and mechanisms")
	press_d(game,true)
	press_d(game,false,false)
	check(game.demo_mode,"key repeat and key release do not switch again")
	check(game.cube.move_axis==0,"mode key does not move player")
	game.demo_generator.objects[0].rotation=7.0
	game.blocked=true
	game.receiver.last_error="out_of_order"
	press_d(game)
	check(not game.map_ready and game.cube.freeze and not game.cube.visible,"D clears demo immediately before external input")
	await ticks(3)
	check(not game.backend.enabled and not game.blocked and game.receiver.last_error.is_empty(),"live clears errors without enabling legacy HTTP")
	check(game.terrain.rectangles.is_empty(),"live has no leftover demo terrain")
	check(game.mechanisms.bodies.all(func(b): return b.collision_layer==0 and b.collision_mask==0),"live removes all mechanism collisions")
	var packet:=PackedByteArray()
	packet.resize(32+128*72/8)
	packet[0]=83; packet[1]=80; packet[2]=66; packet[3]=51
	packet[4]=3
	packet.encode_u16(6,32)
	packet.encode_u32(8,1234)
	packet.encode_u32(12,1)
	packet.encode_u16(20,128)
	packet.encode_u16(22,72)
	packet.encode_u32(24,1)
	packet.encode_u32(28,128*72/8)
	for i in range(32+60*16,32+62*16): packet[i]=255
	var sender:=PacketPeerUDP.new()
	sender.set_dest_address("127.0.0.1",17043)
	sender.put_packet(packet)
	await ticks(12)
	check(game.map_ready and game.receiver.applied_sequence==1 and not game.cube.freeze,"real UDP resumes live collisions after D switch")
	check(game.terrain.rectangles.size()==1,"only externally supplied floor exists")
	press_d(game)
	await ticks(3)
	check(game.demo_generator.objects[0].rotation==7.0,"demo edits survive live round trip")
	check(game.receiver.applied_sequence==-1,"demo clears previous applied sequence")
	game.automatic_profile=false
	game.profile="night"
	game.custom_view=true
	game.display_mask=4
	press_d(game)
	check(game.profile=="night" and game.display_mask==4,"explicit profile and layer overrides survive switching")
	sender.close()
	game.queue_free()
	await create_timer(0.2).timeout
	print("MODE_SWITCH_TESTS: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)
