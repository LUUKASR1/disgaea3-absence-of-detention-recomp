#version 450
layout(set = 2, binding = 0) uniform sampler2D t;
layout(set = 3, binding = 0, std140) uniform PostU { vec2 rcp; vec2 origin; vec4 k; } u;
layout(location = 0) out vec4 o;
vec3 tap(vec2 uv) { return textureLod(t, uv, 0.0).rgb; }
vec3 d3_filter(vec3 c, vec2 pc, vec2 uv, vec2 sz, float mode, float s) {
    float l = dot(c, vec3(0.299, 0.587, 0.114));
    if (mode < 1.5) {
        float pr = max(2.0, floor(sz.y / 272.0 + 0.5));
        float scan = 0.5 + 0.5 * cos(6.2831853 * pc.y / pr);
        float tri = mod(pc.x, 3.0);
        vec3 mask = tri < 1.0 ? vec3(1.08, 0.94, 0.94) : tri < 2.0 ? vec3(0.94, 1.08, 0.94) : vec3(0.94, 0.94, 1.08);
        vec2 q = uv * 2.0 - 1.0;
        float vig = clamp(1.0 - 0.28 * s * dot(q, q), 0.0, 1.0);
        c *= mix(vec3(1.0), mask, s * 0.55);
        c *= 1.0 - s * 0.38 * scan;
        c *= 1.0 + s * 0.10;
        c *= vig;
        c = mix(c, c * c * (3.0 - 2.0 * c), s * 0.18);
    } else if (mode < 2.5) {
        float pr = max(2.0, floor(sz.y / 272.0 + 0.5));
        float scan = 0.5 + 0.5 * cos(6.2831853 * pc.y / pr);
        c *= 1.0 - s * 0.42 * scan;
        c *= 1.0 + s * 0.08;
    } else if (mode < 3.5) {
        float cell = max(2.0, floor(sz.y / 544.0 + 0.5));
        vec2 f = fract(pc / cell);
        float gx = smoothstep(0.0, 0.12, f.x) * smoothstep(1.0, 0.88, f.x);
        float gy = smoothstep(0.0, 0.12, f.y) * smoothstep(1.0, 0.88, f.y);
        c *= 1.0 - s * 0.38 * (1.0 - gx * gy);
        c *= 1.0 + s * 0.06;
    } else if (mode < 4.5) {
        c = mix(vec3(l), c, 1.0 + s * 0.55);
        c = (c - 0.5) * (1.0 + s * 0.22) + 0.5;
    } else if (mode < 5.5) {
        c *= mix(vec3(1.0), vec3(1.12, 1.00, 0.84), s);
        c = (c - 0.5) * (1.0 + s * 0.12) + 0.5;
    } else if (mode < 6.5) {
        c *= mix(vec3(1.0), vec3(0.87, 0.98, 1.14), s);
    } else if (mode < 7.5) {
        c = mix(c, clamp(vec3(l) * vec3(1.07, 0.94, 0.74), 0.0, 1.0), s);
    } else if (mode < 8.5) {
        c = mix(c, vec3(clamp((l - 0.5) * 1.08 + 0.5, 0.0, 1.0)), s);
    } else {
        vec2 q = uv * 2.0 - 1.0;
        c *= clamp(1.0 - 0.65 * s * pow(dot(q, q) * 0.5, 1.3), 0.0, 1.0);
    }
    return clamp(c, 0.0, 1.0);
}
void main() {
    vec2 r = u.rcp, uv = (gl_FragCoord.xy - u.origin) * r;
    vec3 a = tap(uv + vec2(-r.x, -r.y)), b = tap(uv + vec2(0.0, -r.y)), c = tap(uv + vec2(r.x, -r.y));
    vec3 d = tap(uv + vec2(-r.x, 0.0)), e = tap(uv), f = tap(uv + vec2(r.x, 0.0));
    vec3 g = tap(uv + vec2(-r.x, r.y)), h = tap(uv + vec2(0.0, r.y)), i = tap(uv + vec2(r.x, r.y));
    vec3 mn = min(min(min(d, e), min(f, b)), h), mx = max(max(max(d, e), max(f, b)), h);
    mn += min(mn, min(min(a, c), min(g, i))); mx += max(mx, max(max(a, c), max(g, i)));
    vec3 amp = sqrt(clamp(min(mn, 2.0 - mx) / max(mx, vec3(1e-5)), 0.0, 1.0));
    vec3 w = u.k.x > 0.0 ? amp * (-1.0 / mix(8.0, 5.0, clamp(u.k.x, 0.0, 1.0))) : vec3(0.0);
    vec3 col = clamp((b * w + d * w + f * w + h * w + e) / (1.0 + 4.0 * w), 0.0, 1.0);
    if (u.k.y > 0.5 && u.k.z > 0.0) {
        vec2 pc = gl_FragCoord.xy - u.origin;
        col = d3_filter(col, pc, uv, 1.0 / u.rcp, u.k.y, clamp(u.k.z, 0.0, 1.0));
    }
    o = vec4(col, 1.0);
}
