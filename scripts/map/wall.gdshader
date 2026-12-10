shader_type spatial;
// Continuous paint and brick on the faces, distinct layers exposed by a fracture.

uniform sampler2D albedo_a : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_a : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D arm_a : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D albedo_b : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_b : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D arm_b : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D albedo_r : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_r : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D arm_r : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform vec3 tint_a : source_color = vec3(1.0);
uniform vec3 tint_b : source_color = vec3(1.0);
uniform vec3 front_dir = vec3(0.0, 0.0, 1.0);
uniform float scale_a = 0.5;
uniform float scale_b = 0.5;
uniform float scale_r = 0.5;
uniform int wall_kind = 0;
uniform float half_depth = 0.1;
uniform float course_height = 0.25;
// 0 = not reinforced, 1 = front face is metal, -1 = back face is metal.
uniform float reinforced = 0.0;
// Room finishes per side: height of a glazed tile band (0: none), its colour, and wallpaper stripes.
uniform float tile_h_a = 0.0;
uniform float tile_h_b = 0.0;
uniform vec3 tile_tint_a : source_color = vec3(0.86);
uniform vec3 tile_tint_b : source_color = vec3(0.86);
uniform float paper_a = 0.0;
uniform float paper_b = 0.0;

varying vec3 wpos;
varying vec3 wnorm;
varying vec3 wall_point;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnorm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	wall_point = VERTEX;
}

float grain(vec3 p) {
	vec3 a = floor(p);
	vec3 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	vec4 o = vec4(0.0, 1.0, 113.0, 114.0);
	vec4 h0 = fract(sin(dot(a, vec3(1.0, 113.0, 57.0)) + o) * 43758.5453);
	vec4 h1 = fract(sin(dot(a, vec3(1.0, 113.0, 57.0)) + o + 57.0) * 43758.5453);
	vec4 h = mix(h0, h1, f.z);
	return mix(mix(h.x, h.y, f.x), mix(h.z, h.w, f.x), f.y);
}

vec2 plane_uv(vec3 p, vec3 n) {
	vec3 a = abs(n);
	if (a.x > a.y && a.x > a.z) {
		return vec2(p.z * sign(n.x), -p.y);
	} else if (a.z > a.y) {
		return vec2(-p.x * sign(n.z), -p.y);
	}
	return p.xz;
}

void fragment() {
	float facing = dot(wnorm, normalize(front_dir));
	vec2 uv = plane_uv(wpos, wnorm);
	bool metal = (reinforced > 0.5 && facing > 0.5) || (reinforced < -0.5 && facing < -0.5);
	vec3 alb;
	vec3 nrm;
	vec3 arm;
	if (COLOR.g > 0.5) {
		float z = wall_point.z / half_depth;
		float mottled = grain(wpos * 54.0) * 0.66 + grain(wpos * 195.0) * 0.34;
		if (reinforced * z > 0.80) {
			metal = true;
			alb = mix(vec3(0.18, 0.20, 0.21), vec3(0.46, 0.43, 0.39), mottled);
			arm = vec3(1.0, 0.62, 0.78);
		} else if (wall_kind == 1) {
			float bed = smoothstep(0.013, 0.024, abs(fract((wpos.y + grain(wpos * 11.0) * 0.022) * 12.5) - 0.5) * 0.08);
			vec3 inner = mix(vec3(0.28, 0.24, 0.20), vec3(0.44, 0.18, 0.095), bed);
			alb = inner * mix(0.51, 1.28, mottled);
			arm = vec3(0.86, 0.96, 0.0);
		} else if (wall_kind >= 2) {
			float fiber = grain(wall_point * vec3(11.0, 170.0, 170.0));
			alb = mix(vec3(0.20, 0.095, 0.043), vec3(0.59, 0.38, 0.18), fiber);
			arm = vec3(0.84, 0.89, 0.0);
		} else {
			float paper = smoothstep(0.64, 0.86, abs(z));
			float timber = 1.0 - smoothstep(0.056, 0.080, abs(fract(wall_point.x * 2.6 + 0.3) - 0.5));
			vec3 insulation = mix(vec3(0.25, 0.20, 0.13), vec3(0.49, 0.34, 0.18), timber);
			alb = mix(insulation, vec3(0.78, 0.70, 0.58), max(paper, COLOR.b));
			alb *= mix(0.68, 1.17, mottled);
			if (COLOR.r > 0.5) {
				// Stud: pine with vertical fibres.
				float fibre = grain(wall_point * vec3(150.0, 7.0, 150.0));
				alb = mix(vec3(0.33, 0.22, 0.12), vec3(0.70, 0.53, 0.33), fibre * 0.7 + mottled * 0.3);
			}
			arm = vec3(0.80, 0.94, 0.0);
		}
		nrm = vec3(0.5, 0.5, 1.0);
	} else if (metal) {
		vec2 u = uv * scale_r;
		alb = texture(albedo_r, u).rgb;
		nrm = texture(normal_r, u).rgb;
		arm = texture(arm_r, u).rgb;
	} else if (facing > 0.5) {
		vec2 u = uv * scale_a;
		alb = texture(albedo_a, u).rgb * tint_a;
		nrm = texture(normal_a, u).rgb;
		arm = texture(arm_a, u).rgb;
	} else {
		vec2 u = uv * scale_b;
		alb = texture(albedo_b, u).rgb * tint_b;
		nrm = texture(normal_b, u).rgb;
		arm = texture(arm_b, u).rgb;
		if (facing > -0.5) {
			// Broken edges: rough, darker core.
			alb *= 0.62;
			arm.g = 0.95;
		}
	}
	if (COLOR.g < 0.5 && !metal && abs(facing) > 0.5) {
		bool side_a = facing > 0.5;
		float band = side_a ? tile_h_a : tile_h_b;
		// Along the wall in world space, so the pattern runs on across the ~2 m panels.
		float along = dot(wpos, normalize(cross(vec3(0.0, 1.0, 0.0), front_dir)));
		if (wall_point.y < band) {
			// Glazed 20 cm tiles: grout joints, a slight tone change per tile, a glossy face.
			vec2 t = vec2(along, wall_point.y) / 0.2;
			vec2 f = abs(fract(t) - 0.5);
			float tile = smoothstep(0.488, 0.474, max(f.x, f.y));
			float tone = fract(sin(dot(floor(t), vec2(12.9898, 78.233))) * 43758.5453);
			vec3 glaze = (side_a ? tile_tint_a : tile_tint_b) * mix(0.94, 1.03, tone);
			alb = mix(vec3(0.50, 0.49, 0.46), glaze, tile);
			nrm = mix(vec3(0.5, 0.5, 1.0), nrm, 0.15);
			arm = vec3(mix(0.55, 1.0, tile), mix(0.85, 0.1, tile), 0.0);
		} else if ((side_a ? paper_a : paper_b) > 0.0) {
			// Wallpaper: wide two-tone stripes with a fine pinstripe, the plaster grain under it.
			float st = fract(along / 0.16);
			float wide = smoothstep(0.0, 0.015, st) * smoothstep(0.5, 0.485, st);
			float pin = smoothstep(0.01, 0.0, abs(st - 0.75));
			alb *= mix(0.84, 1.05, wide) * (1.0 - 0.22 * pin);
			nrm = mix(vec3(0.5, 0.5, 1.0), nrm, 0.4);
		}
		// Wear: grime rising from the floor, a grey film under the ceiling, damp blooms low on the walls
		// (fainter on glazed tiles), all from world-space noise so no two walls match.
		float low = 1.0 - smoothstep(0.0, 0.6, wall_point.y);
		float high = smoothstep(2.4, 3.0, wall_point.y);
		float blotch = smoothstep(0.5, 0.8, grain(wpos * 0.8) * 0.65 + grain(wpos * 3.3) * 0.35);
		float damp = blotch * (1.0 - smoothstep(0.2, 1.5, wall_point.y)) * (wall_point.y < band ? 0.3 : 1.0);
		float grime = 0.3 * low * mix(0.55, 1.0, grain(wpos * 5.0)) + 0.16 * high + 0.42 * damp;
		alb *= 1.0 - grime;
		alb = mix(alb, alb * vec3(0.88, 0.93, 0.8), damp * 0.8);
		if (band > 0.0 && abs(wall_point.y - band) < 0.015) {
			alb = vec3(0.62, 0.62, 0.6);  // trim on top of the tiles
			arm.g = 0.3;
		}
	}
	if (COLOR.r > 0.0 && COLOR.g < 0.5 && !metal) {
		// Paint chipped off around a cut: dusty plaster, brick or raw wood shows through.
		float chip = smoothstep(0.3, 0.7, COLOR.r + (grain(wpos * 70.0) - 0.5) * 0.8);
		vec3 dust = wall_kind == 1 ? vec3(0.50, 0.30, 0.22) : (wall_kind >= 2 ? vec3(0.60, 0.44, 0.27) : vec3(0.80, 0.76, 0.68));
		alb = mix(alb, dust * mix(0.78, 1.05, grain(wpos * 150.0)), chip * 0.8);
		nrm = mix(nrm, vec3(0.5, 0.5, 1.0), chip);
		arm.g = mix(arm.g, 0.97, chip);
	}
	if (wall_kind == 3 && COLOR.g < 0.5) {
		float seam = smoothstep(0.0, 0.022, abs(fract(wall_point.y / course_height + 0.5) - 0.5));
		alb *= mix(0.52, 1.0, seam);
	}
	ALBEDO = alb;
	NORMAL_MAP = nrm;
	AO = arm.r;
	ROUGHNESS = arm.g;
	METALLIC = metal ? arm.b : 0.0;
}
