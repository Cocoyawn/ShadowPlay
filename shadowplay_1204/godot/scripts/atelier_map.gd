extends RefCounted
## Projected silhouettes, NOT a 3D light simulation. Mirrors backend/geometry.py.
const WIDTH:=512
const HEIGHT:=288
const CELL:=2.5
const SPAWN:=Vector2(128,563)
const GOAL:=Vector2(640,360)
const SEEDS: Array[Vector2]=[Vector2(567,384),Vector2(765,339),Vector2(964,298)]
var objects: Array=[
	{"id":"bridge","kind":"block","x":340.0,"y":538.0,"w":190.0,"h":28.0,"rotation":0.0},
	{"id":"block","kind":"block","x":567.0,"y":500.0,"w":136.0,"h":144.0,"rotation":0.0},
	{"id":"cone","kind":"cone","x":765.0,"y":517.0,"w":158.0,"h":260.0,"rotation":0.0},
	{"id":"hyper","kind":"hyperboloid","x":964.0,"y":456.0,"w":142.0,"h":228.0,"rotation":0.0},
	{"id":"ring","kind":"ring","x":1095.0,"y":574.0,"w":110.0,"h":110.0,"rotation":0.0},
	{"id":"orb","kind":"sphere","x":423.0,"y":634.0,"w":74.0,"h":74.0,"rotation":0.0}]

static func contains(o: Dictionary,point: Vector2) -> bool:
	var local: Vector2=(point-Vector2(o.x,o.y)).rotated(-deg_to_rad(o.rotation))
	var u: float=local.x/(o.w*0.5)
	var v: float=local.y/(o.h*0.5)
	match o.kind:
		"cone": return absf(v)<=1 and absf(u)<=(v+1)*0.5
		"sphere": return u*u+v*v<=1
		"ring": return u*u+v*v<=1 and u*u+v*v>=0.46
		"hyperboloid": return absf(v)<=1 and absf(u)<=sqrt(0.18+0.82*v*v)
	return absf(u)<=1 and absf(v)<=1

func hit(point: Vector2) -> int:
	for i in range(objects.size()-1,-1,-1):
		if contains(objects[i],point): return i
	return -1

func make_mask(_time: float=0) -> PackedByteArray:
	var mask:=PackedByteArray()
	mask.resize(WIDTH*HEIGHT)
	for r in [Rect2(72,584,142,18),Rect2(1124,290,90,18)]:
		for y in range(int(r.position.y/CELL),int(ceil(r.end.y/CELL))):
			for x in range(int(r.position.x/CELL),int(ceil(r.end.x/CELL))):
				if r.has_point(Vector2((x+0.5)*CELL,(y+0.5)*CELL)): mask[y*WIDTH+x]=1
	for o in objects:
		var radius: float=sqrt(o.w*o.w+o.h*o.h)*0.5
		for y in range(maxi(0,int((o.y-radius)/CELL)),mini(HEIGHT,int(ceil((o.y+radius)/CELL)))):
			for x in range(maxi(0,int((o.x-radius)/CELL)),mini(WIDTH,int(ceil((o.x+radius)/CELL)))):
				if contains(o,Vector2((x+0.5)*CELL,(y+0.5)*CELL)): mask[y*WIDTH+x]=1
	return mask

func add_object(kind: String) -> int:
	if objects.size()>=24: return -1
	objects.append({"id":"object_%d"%Time.get_ticks_usec(),"kind":kind,"x":640.0,"y":470.0,"w":120.0,"h":120.0,"rotation":0.0})
	return objects.size()-1
