shader_type spatial;
// Floors and ceilings: world-space texture, one set for upward faces, another for the rest.

uniform sampler2D albedo_top : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_top : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D arm_top : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D albedo_bottom : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D normal_bottom : hint_normal, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D arm_bottom : hint_default_white, filter_linear_mipmap_anisotropic, repeat_enable;
uniform float scale_top = 0.5;
uniform float scale_bottom = 0.4;
uniform vec3 tint_top : source_color = vec3(1.0);
uniform float ground_variation = 0.0;
// Ceilings: white matte paint over the plaster texture (0: raw texture).
uniform float paint_bottom = 0.0;

varying vec3 wpos;
varying vec3 wnorm;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wnorm = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
}

void fragment() {
	vec3 a = abs(wnorm);
	vec2 uv = a.y > 0.5 ? wpos.xz : (a.x > a.z ? vec2(wpos.z, -wpos.y) : vec2(wpos.x, -wpos.y));
	vec3 alb;
	vec3 nrm;
	vec3 arm;
	if (wnorm.y > 0.5) {
		vec2 u = uv * scale_top;
		alb = texture(albedo_top, u).rgb * tint_top;
		float shade = 0.57 * cos(wpos.x * 0.28 + wpos.z * 0.36) + 0.43 * sin(wpos.x * 0.51 - wpos.z * 0.17);
		alb *= 1.0 + ground_variation * shade;
		nrm = texture(normal_top, u).rgb;
		arm = texture(arm_top, u).rgb;
	} else {
		vec2 u = uv * scale_bottom;
		alb = texture(albedo_bottom, u).rgb * 1.1;
		nrm = texture(normal_bottom, u).rgb;
		arm = texture(arm_bottom, u).rgb;
		alb = mix(alb, vec3(0.80, 0.79, 0.76) * mix(0.97, 1.02, alb.g), paint_bottom);
		nrm = mix(nrm, vec3(0.5, 0.5, 1.0), paint_bottom * 0.6);
		arm.g = mix(arm.g, 0.92, paint_bottom);
	}
	ALBEDO = alb;
	NORMAL_MAP = nrm;
	AO = arm.r;
	ROUGHNESS = arm.g;
	METALLIC = 0.0;
}
