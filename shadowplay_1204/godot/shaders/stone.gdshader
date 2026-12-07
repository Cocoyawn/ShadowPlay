shader_type canvas_item;
uniform sampler2D occupancy_map : filter_linear, repeat_disable;
uniform vec2 player = vec2(-1000.0);
uniform bool building = false;
uniform bool camera_view = false;
float solid(vec2 uv) {
	if (uv.x<0.0 || uv.x>1.0 || uv.y<0.0 || uv.y>1.0) {return 0.0;}
	vec2 d=vec2(0.65/1280.0,0.65/720.0);
	float s=texture(occupancy_map,uv).r*0.5;
	s+=(texture(occupancy_map,uv+d).r+texture(occupancy_map,uv-d).r+texture(occupancy_map,uv+vec2(d.x,-d.y)).r+texture(occupancy_map,uv+vec2(-d.x,d.y)).r)*0.125;
	return smoothstep(0.18,0.82,s);
}
void fragment() {
	vec2 px=vec2(1.0/1280.0,1.0/720.0);
	float s=solid(UV);
	float top=clamp(s-solid(UV-vec2(0.0,1.25)*px),0.0,1.0);
	float sides=clamp(s-solid(UV+vec2(1.0,0.0)*px),0.0,1.0);
	float rim=clamp(max(max(solid(UV+vec2(1.5,0.0)*px),solid(UV-vec2(1.5,0.0)*px)),max(solid(UV+vec2(0.0,1.5)*px),solid(UV-vec2(0.0,1.5)*px)))-s,0.0,1.0);
	float near=exp(-distance(UV/px,player)/90.0);
	vec3 ink=mix(vec3(0.22,0.16,0.34),vec3(0.135,0.095,0.235),UV.y);
	ink+=vec3(0.13,0.10,0.16)*(1.0-UV.y)*0.7;
	ink=mix(ink,vec3(0.73,0.65,0.77),top*0.82);
	ink=mix(ink,vec3(0.48,0.39,0.61),sides*0.28);
	ink+=vec3(0.22,0.35,0.09)*near*0.45;
	vec3 edge=mix(vec3(0.47,0.39,0.62),vec3(0.64,0.91,0.50),near);
	float alpha=max(s,rim*(building?0.32:0.12));
	COLOR=vec4(mix(edge,ink,s),alpha);
	if (camera_view) {
		// Visible on the monitor; a bright palette avoids painting new dark shadows.
		vec3 fill=mix(vec3(0.55,0.70,0.73),vec3(0.88,0.99,0.79),top);
		COLOR=vec4(fill,s);
	}
}
