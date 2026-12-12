shader_type canvas_item;
// Over the 3D view, under the HUD: a soft lens vignette (deeper while aiming down sights) and a
// faint moving film grain, so the picture reads as seen through a lens rather than a clean render.

uniform float vignette = 0.3;
uniform float aim = 0.0;
uniform float grain = 0.045;

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

void fragment() {
	vec2 uv = SCREEN_UV - 0.5;
	uv.x *= SCREEN_PIXEL_SIZE.y / SCREEN_PIXEL_SIZE.x * 0.75;
	float v = smoothstep(0.32, 0.95, length(uv) * 1.25) * (vignette + aim * 0.22);
	float n = hash(floor(FRAGCOORD.xy * 0.5) + floor(TIME * 24.0) * vec2(17.0, 31.0)) - 0.5;
	float g = abs(n) * grain;
	float a = v + g * (1.0 - v);
	vec3 rgb = n > 0.0 ? vec3(g / max(a, 0.0001)) : vec3(0.0);
	COLOR = vec4(rgb, a);
}
