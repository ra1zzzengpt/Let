#version 330 core
// Shared turntable, lighting and edge antialiasing.
uniform vec4 view; // viewport pixels, yaw, elevation
uniform float zoom;
uniform vec3 accent;
out vec4 color;

mat2 turn(float a) {
    float c = cos(a), s = sin(a);
    return mat2(c, s, -s, c);
}

// Signed distances to a rounded rectangle and an extruded profile.
float rounded(vec2 p, vec2 size, float r) {
    vec2 d = abs(p) - size + r;
    return min(max(d.x, d.y), 0.) + length(max(d, 0.)) - r;
}

void add(inout vec2 hit, float distance, float material) {
    if (distance < hit.x) hit = vec2(distance, material);
}

uniform float feature;

// DEVICE

vec3 normal(vec3 p) {
    vec2 e = vec2(.001, 0.);
    return normalize(vec3(model(p + e.xyy).x - model(p - e.xyy).x,
                          model(p + e.yxy).x - model(p - e.yxy).x,
                          model(p + e.yyx).x - model(p - e.yyx).x));
}

vec4 render(vec2 pixel) {
    vec2 pos = (pixel - view.xy * .5) / min(view.x, view.y);
    if (length(pos) > crop) return vec4(0.);
    vec2 uv = (pos - vec2(0., offsetY)) * 2.24 / zoom;
    // Longer lens keeps the two cups close in apparent size at three quarters.
    const float camera = 8.;
    vec3 eye = vec3(0., 0., camera);
    vec3 incident = normalize(vec3(uv, -camera));
    vec3 ray = incident;
    eye.yz = turn(-view.w) * eye.yz;
    ray.yz = turn(-view.w) * ray.yz;
    eye.zx = turn(view.z) * eye.zx;
    ray.zx = turn(view.z) * ray.zx;
    float t = camera - 1.35;
    vec2 hit;
    vec3 p;
    for (int i = 0; i < 96; i++) {
        p = eye + ray * t;
        hit = model(p);
        if (hit.x < .0008 || t > camera + 1.35) break;
        t += hit.x * .88;
    }
    if (hit.x >= .0008 || t > camera + 1.35) return vec4(0.);
    vec3 n = normal(p);
    float ao = clamp(.37 + 2.8 * model(p + n * .12).x + 1.1 * model(p + n * .26).x, .3, 1.);
    // Softbox and two narrow highlights on the palette-tinted shell.
    n.zx = turn(-view.z) * n.zx;
    n.yz = turn(view.w) * n.yz;
    vec3 r = reflect(incident, n);
    float rim = pow(1. - clamp(n.z, 0., 1.), 3.);
    float light = .55 + .39 * n.y - .20 * n.x;
    float gloss = pow(max(0., dot(r, normalize(vec3(-.72, .9, .45)))), 9.)
                + .68 * pow(max(0., dot(r, normalize(vec3(.94, .3, -.55)))), 14.);
    vec3 pigment = accent * accent;
    vec3 base = mix(pigment, accent, .35) * (.44 + .65 * light);
    float shine = .42 * gloss + .46 * rim;
    float grain = fract(52.982 * fract(dot(pixel, vec2(.06711, .00584)))) - .5;
    finishMaterial(hit.y, p, grain, gloss, rim, light, base, shine);
    return vec4((base + mix(accent, vec3(1.), .65) * shine) * ao, 1.);
}

void main() {
    // Premultiplied edge coverage for GTK's transparent GL surface.
    color = (render(gl_FragCoord.xy + vec2(-.25, .25)) + render(gl_FragCoord.xy + vec2(.25, -.25))) * .5;
}
