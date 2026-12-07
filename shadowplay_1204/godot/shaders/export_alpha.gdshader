shader_type canvas_item;
render_mode blend_disabled;
// Transparent ViewportTexture is premultiplied. Standard PNG needs straight alpha.
void fragment() {
	vec4 c=texture(TEXTURE,UV);
	COLOR=vec4(c.a>0.0 ? clamp(c.rgb/c.a,vec3(0.0),vec3(1.0)) : vec3(0.0),c.a);
}
