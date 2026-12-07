extends RefCounted
## Versioned full snapshots. SPB2 stays compatible with the TouchDesigner sender.
const GRID_W := 128
const GRID_H := 72
const HEADER_SIZE := 32
const PAYLOAD_SIZE := 1152
const PACKET_SIZE := 1184
static func decode(bytes: PackedByteArray, calibration: int) -> Dictionary:
	if bytes.size()<HEADER_SIZE or bytes.size()>18464: return {"error":"packet_size"}
	var magic:=bytes.slice(0,4).get_string_from_ascii()
	var version:=bytes.decode_u8(4)
	if not ((magic=="SPB2" and version==2) or (magic=="SPB3" and version==3)):
		return {"error":"magic_or_version"}
	if bytes.decode_u8(5)!=0 or bytes.decode_u16(6)!=HEADER_SIZE: return {"error":"flags_or_header"}
	var w:=bytes.decode_u16(20)
	var h:=bytes.decode_u16(22)
	if Vector2i(w,h) not in [Vector2i(128,72),Vector2i(256,144),Vector2i(512,288)] or (version==2 and w!=128):
		return {"error":"dimensions"}
	var size:=w*h/8
	if bytes.size()!=HEADER_SIZE+size: return {"error":"packet_size"}
	if bytes.decode_u32(24)!=calibration or bytes.decode_u32(28)!=size: return {"error":"calibration_or_payload"}
	var bits:=bytes.slice(HEADER_SIZE)
	var cells:=PackedByteArray()
	cells.resize(w*h)
	for i in cells.size(): cells[i]=(bits[i>>3]>>(7-(i&7)))&1
	return {"session":bytes.decode_u32(8),"sequence":bytes.decode_u32(12),"capture_ms":bytes.decode_u32(16),"cells":cells,"width":w,"height":h,"version":version}
