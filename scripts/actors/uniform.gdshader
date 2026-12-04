shader_type spatial;
// Operator body: keeps the face from the base texture and dresses the rest in a combat suit.

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap;
uniform sampler2D normal_tex : hint_normal, filter_linear_mipmap;
uniform vec3 suit : source_color = vec3(0.25, 0.28, 0.3);
uniform vec3 glove : source_color = vec3(0.08, 0.08, 0.09);
uniform float reveal = 0.0;
// UV rectangles (x0, y0, x1, y1) of the face, the back of the head and the hands in the base texture.
uniform vec4 face_rect = vec4(0.0, 0.0, 0.345, 0.36);
uniform vec4 ear_rect = vec4(0.23, 0.31, 0.5, 0.49);
uniform vec4 hand_rect = vec4(0.36, 0.0, 0.76, 0.32);

bool inside(vec2 uv, vec4 r) {
	return uv.x > r.x && uv.x < r.z && uv.y > r.y && uv.y < r.w;
}

float hash(vec2 p) {
	return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

void fragment() {
	vec4 base = texture(albedo_tex, UV);
	bool face = inside(UV, face_rect) || inside(UV, ear_rect);
	bool hand = inside(UV, hand_rect) && !face;
	vec2 cell = floor(UV * 64.0);
	float camo = hash(cell) * 0.5 + hash(floor(UV * 16.0)) * 0.5;
	float weave = hash(floor(UV * 900.0)) * 0.08;
	vec3 suit_col = suit * (0.82 + camo * 0.3 + weave);
	ALBEDO = face ? base.rgb : (hand ? glove : suit_col);
	NORMAL_MAP = texture(normal_tex, UV).rgb;
	NORMAL_MAP_DEPTH = face ? 1.0 : 0.3;
	ROUGHNESS = face ? 0.6 : 0.88;
	EMISSION = vec3(1.0, 0.15, 0.1) * reveal;
}
