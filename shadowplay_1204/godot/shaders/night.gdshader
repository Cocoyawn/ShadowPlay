shader_type canvas_item;
void fragment() {
	vec3 high=vec3(0.057,0.081,0.157);
	vec3 low=vec3(0.28,0.245,0.36);
	vec3 sky=mix(high,low,pow(UV.y,1.35));
	float haze=exp(-pow((UV.x-0.73)*1.8,2.0)-pow((UV.y-0.80)*3.5,2.0));
	sky+=vec3(0.068,0.037,0.055)*haze;
	float vignette=1.0-0.22*pow(length((UV-0.5)*vec2(1.1,0.85)),2.0);
	COLOR=vec4(sky*vignette,1.0);
}
