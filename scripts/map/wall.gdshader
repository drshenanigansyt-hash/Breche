shader_type spatial;
// Destructible wall cells (MultiMesh). World-space triplanar texturing so the cells read as one wall.
// The face pointing along front_dir uses set A, the opposite face set B, cut edges use set B darker.
// When reinforced, the defenders' side shows the metal reinforcement (set R).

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
// 0 = not reinforced, 1 = front face is metal, -1 = back face is metal.
uniform float reinforced = 0.0;

varying vec3 wpos;
varying vec3 wnorm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnorm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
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
	if (metal) {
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
	ALBEDO = alb;
	NORMAL_MAP = nrm;
	AO = arm.r;
	ROUGHNESS = arm.g;
	METALLIC = metal ? arm.b : 0.0;
}
