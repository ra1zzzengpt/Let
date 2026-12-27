#version 330 core
// Google Pixel Watch 4 (45mm) — CAD-proportioned raymarched SDF studio model.
// Features the Actua 360 domed 3D Gorilla Glass 5, recycled aluminum pebble case,
// knurled haptic crown + recessed side button (+X), Pixel Watch 4 dual side Quick Charge pins (-X),
// rear multi-path optical HR/SpO2/cEDA sensor dome (-Z), integrated lugless Active Band,
// and live Let Bubble Arcs watchface display.
uniform vec4 view;       // viewport width, height, yaw, pitch
uniform float zoom;
uniform vec3 accent;     // active Let shell palette accent
uniform float u_time;    // seconds for live OLED / status animations
uniform float u_state;   // 0=standby(AOD), 1=connected, 2=pairing/confirm, 3=installing, 4=done
uniform float u_progress;// 0..1 install/build progress
uniform float u_finish;  // 0=Obsidian, 1=Porcelain, 2=Moonstone, 3=Iris, 4=Let Theme
uniform float u_quality; // 0.0=interactive fast, 1.0=cached studio high-detail (4x SSAA + soft shadow)
out vec4 color;

const float mm = 0.0175;
const float CASE_R = 22.5;     // 45mm Pixel Watch 4 diameter
const float HALF_T = 6.15;     // 12.3mm total thickness

// Material IDs
const float M_CASE     = 1.0;
const float M_GLASS    = 2.0;
const float M_BACK     = 3.0;
const float M_CROWN    = 4.0;
const float M_BUTTON   = 5.0;
const float M_BAND     = 6.0;
const float M_PIN_PAD  = 7.0;
const float M_PIN_RING = 8.0;
const float M_SPEAKER  = 9.0;
const float M_GASKET   = 10.0;
const float M_STUD     = 11.0;

mat2 rot2(float a) {
    float c = cos(a), s = sin(a);
    return mat2(c, s, -s, c);
}

float sdRoundRect(vec2 p, vec2 b, float r) {
    vec2 d = abs(p) - b + r;
    return min(max(d.x, d.y), 0.0) + length(max(d, 0.0)) - r;
}

float sdSeg(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a, ba = b - a;
    float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
    return length(pa - ba * h);
}

float sdCappedCylinderX(vec3 p, float h, float r) {
    vec2 d = abs(vec2(length(p.yz), p.x)) - vec2(r, h);
    return min(max(d.x, d.y), 0.0) + length(max(d, 0.0));
}

float smin(float a, float b, float k) {
    float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0);
    return mix(b, a, h) - k * h * (1.0 - h);
}

void addMat(inout vec2 hit, float d, float mat) {
    if (d < hit.x) hit = vec2(d, mat);
}

// Scallop badge contour (Let Bubble Arcs 6- and 8-lobe Material 3 Expressive badges)
float sdScallop(vec2 p, float radius, float lobes) {
    float ang = atan(p.y, p.x);
    float wave = radius * (0.90 + 0.10 * cos(lobes * ang));
    return length(p) - wave;
}

// Procedural studio HDRI environment map matching Let Pixel Updater
vec3 studioEnv(vec3 d) {
    vec3 env = mix(vec3(0.05, 0.055, 0.062), vec3(0.22, 0.235, 0.26), smoothstep(-0.35, 0.85, d.y));
    float horizon = exp(-20.0 * (d.y + 0.04) * (d.y + 0.04));
    env *= (1.0 - 0.68 * horizon);
    float topSoft = smoothstep(0.36, 0.86, d.y) * (1.0 - smoothstep(0.08, 0.92, abs(d.x)));
    env += vec3(0.98, 0.99, 1.00) * (0.96 * topSoft);
    float leftStrip = smoothstep(0.54, 0.94, dot(d, normalize(vec3(-0.72, 0.54, 0.44))));
    env += vec3(1.00, 0.99, 0.96) * (1.32 * leftStrip);
    float rightStrip = smoothstep(0.66, 0.96, dot(d, normalize(vec3(0.86, 0.24, -0.44))));
    env += vec3(0.88, 0.93, 1.00) * (0.90 * rightStrip);
    float bounce = smoothstep(0.18, 0.78, -d.y) * (1.0 - smoothstep(0.0, 0.85, abs(d.x)));
    env += vec3(0.14, 0.15, 0.17) * (0.45 * bounce);
    return env;
}

// Active Band around an oval wrist. Compress Y into circular coordinates, then
// unwrap the back of the loop into millimetres along the strap. Positive s
// runs toward the 12 o'clock lug. The atan seam lies inside the case opening.
const float WRIST_Z = -24.8;
const float WRIST_R = 28.3;
const float STUD_S = -15.0;
const float BAND_HALF_WIDTH = 10.6;
const float BAND_HALF_THICKNESS = 1.58;

// A strap has a rounded planform AND a soft radius across its cut edges.
float strap(float outline, float depth) {
    float bevel = BAND_HALF_THICKNESS * 0.88;
    vec2 d = vec2(outline, abs(depth) - BAND_HALF_THICKNESS) + bevel;
    return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - bevel;
}

vec2 activeBand(vec3 p) {
    vec2 q = vec2(p.y * 0.865, p.z - WRIST_Z);
    float radial = length(q) - WRIST_R;
    // Cheap lower bound outside the strap; keep the ray steps conservative
    // near the two layers of the clasp and the flared lug shoulders.
    float bound = max(abs(p.x) - 15.5, abs(radial) - 6.0);
    if (bound > 2.0) return vec2(bound, M_BAND);

    if (q.y > 0.0) {
        // Wrap the flared end around the circular case, not a straight cut.
        float shoulder = 1.0 - smoothstep(13.5, 29.5, abs(p.y));
        float halfWidth = BAND_HALF_WIDTH + 4.8 * shoulder;
        float seat = 2.85 * smoothstep(0.0, 21.0, q.y) - 2.2 * (1.0 - smoothstep(13.0, 22.0, abs(p.y)));
        float d = strap(abs(p.x) - halfWidth, radial - seat);
        return vec2(max(d, 20.2 - length(p.xy)) * 0.74, M_BAND);
    }

    float s = 32.0 * atan(q.x, -q.y);
    vec2 uv = vec2(p.x, s);
    // Upper strap with a wide, rounded pass-through. The lower strap bends
    // through this opening and its free end tucks against the wrist.
    float flare = 2.4 * (1.0 - smoothstep(5.5, 14.0, abs(s - 8.0)));
    float upper = sdRoundRect(uv - vec2(0.0, 19.0), vec2(BAND_HALF_WIDTH + flare, 45.0), 8.8);
    float slot = sdRoundRect(uv - vec2(0.0, 8.0), vec2(11.25, 5.2), 3.7);
    float lift = -1.65 * (1.0 - smoothstep(0.0, 16.0, s)) - 1.74 * smoothstep(15.0, 30.0, -s);
    float buckle = strap(max(upper, -slot), radial - lift);

    float lower = sdRoundRect(uv + vec2(0.0, 17.0), vec2(BAND_HALF_WIDTH, 48.0), 8.8);
    float tuck = 1.72 * smoothstep(-30.0, -15.0, s) - 5.15 * smoothstep(1.5, 12.5, s);
    // Nine oval adjustment holes with a small rolled edge.
    float index = clamp(round((s - STUD_S) / 5.4), -6.0, 2.0);
    float hole = sdRoundRect(uv - vec2(0.0, STUD_S + index * 5.4), vec2(3.0, 1.62), 1.6);
    float tail = strap(lower, radial - tuck);
    tail = -smin(-tail, hole, 0.44);
    vec2 hit = vec2(min(buckle, tail) * 0.74, M_BAND);

    // Brushed stud: stem through the selected hole, wide low-profile cap outside.
    float pin = length(uv - vec2(0.0, STUD_S));
    float stem = max(pin - 1.52, abs(radial - 1.0) - 2.45);
    float cap = sdRoundRect(vec2(pin, radial - 3.5), vec2(2.75, 0.45), 0.36);
    addMat(hit, min(stem, cap) * 0.8, M_STUD);
    return hit;
}

vec2 modelMM(vec3 p) {
    vec2 hit = activeBand(p);
    // Skip the detailed watch head while tracing the far side of the loop.
    float bound = max(abs(p.z) - HALF_T, length(p.xy) - 25.0);
    if (bound > 2.0) return vec2(min(hit.x, bound), hit.y);

    // Revolved case section. A shallow convex centre blends continuously
    // into the much tighter radius of the 360 glass at the perimeter.
    float r = length(p.xy);
    float sag = 0.0026 * r * r;
    float body = sdRoundRect(vec2(r, abs(p.z) + sag), vec2(CASE_R, HALF_T), 4.55);
    float mat = p.z > 1.75 ? M_GLASS : M_CASE;
    if (abs(p.z - 1.75) < 0.10) mat = M_GASKET;
    if (p.z < -2.5 && r < 19.55) mat = r > 19.32 ? M_GASKET : M_BACK;
    addMat(hit, body, mat);

    if (p.x > 16.0) {
        // Haptic crown with a short neck, knurled barrel and softly domed cap.
        vec3 cp = p - vec3(23.1, 0.0, -0.2);
        float knurl = 0.105 * cos(32.0 * atan(cp.z, cp.y + 0.00001)) * (1.0 - smoothstep(0.6, 1.2, abs(cp.x)));
        float crown = sdRoundRect(vec2(length(cp.yz), cp.x), vec2(3.12 + knurl, 1.32), 0.68);
        addMat(hit, crown * 0.78, M_CROWN);
        addMat(hit, sdCappedCylinderX(cp + vec3(1.65, 0.0, 0.0), 0.95, 1.92), M_GASKET);
        // Button follows the shoulder rather than sitting on a tangent plane.
        vec2 side = vec2(22.5 * atan(p.y, p.x), p.z + 0.32);
        float key = sdRoundRect(side - vec2(10.5, 0.0), vec2(4.5, 1.24), 1.22);
        addMat(hit, max(body - 0.08, key - 0.22), M_GASKET);
        addMat(hit, max(body - 0.28, key), M_BUTTON);
        float mic = length(side + vec2(7.5, 0.2)) - 0.46;
        addMat(hit, max(body - 0.06, mic), M_SPEAKER);
    }
    if (p.x < -16.0) {
        // Two flush charging pads and the recessed speaker grille.
        float pad = sdRoundRect(vec2(abs(p.y) - 4.2, p.z + 0.45), vec2(1.22, 0.72), 0.65);
        addMat(hit, max(body - 0.06, pad - 0.24), M_PIN_RING);
        addMat(hit, max(body - 0.14, pad), M_PIN_PAD);
        float grille = sdRoundRect(p.yz + vec2(0.0, 2.28), vec2(5.4, 0.42), 0.38);
        addMat(hit, max(body - 0.05, grille), M_SPEAKER);
    }
    return hit;
}

vec2 model(vec3 p) {
    vec2 h = modelMM(p / mm);
    h.x *= mm * 0.85;
    return h;
}

vec3 calcNormal(vec3 p) {
    vec2 e = vec2(0.00075, 0.0);
    return normalize(vec3(
        model(p + e.xyy).x - model(p - e.xyy).x,
        model(p + e.yxy).x - model(p - e.yxy).x,
        model(p + e.yyx).x - model(p - e.yyx).x
    ));
}

float softShadow(vec3 ro, vec3 rd, float mint, float maxt, float k) {
    float res = 1.0;
    float t = mint;
    for (int i = 0; i < 24; i++) {
        float h = model(ro + rd * t).x;
        if (h < 0.0004) return 0.24;
        res = min(res, k * h / t);
        t += clamp(h, 0.008, 0.09);
        if (t > maxt) break;
    }
    return clamp(0.24 + 0.76 * res, 0.24, 1.0);
}

float calcAO(vec3 p, vec3 n) {
    if (u_quality < 0.5) {
        return clamp(0.72 + 3.0 * model(p + n * 0.055).x + 1.4 * model(p + n * 0.14).x, 0.38, 1.0);
    }
    float occ = 0.0;
    float sca = 1.0;
    for (int i = 1; i <= 5; i++) {
        float h = 0.015 * float(i) * float(i);
        float d = model(p + n * h).x;
        occ += max(0.0, h - 1.65 * d) * sca;
        sca *= 0.68;
    }
    return clamp(1.0 - 3.1 * occ, 0.34, 1.0);
}

// Authentic Pixel Watch 4 finishes (case aluminum + crown + active band color)
void finishPalette(float f, out vec3 caseCol, out vec3 bandCol, out vec3 crownCol) {
    if (f < 0.5) {
        // Obsidian — Matte Black aluminum case + Obsidian band
        caseCol  = vec3(0.097, 0.098, 0.103);
        bandCol  = vec3(0.235, 0.230, 0.235);
        crownCol = vec3(0.30, 0.30, 0.31);
    } else if (f < 1.5) {
        // Porcelain — Polished Silver aluminum + warm Porcelain band
        caseCol  = vec3(0.84, 0.85, 0.86);
        bandCol  = vec3(0.96, 0.915, 0.895);
        crownCol = vec3(0.90, 0.90, 0.91);
    } else if (f < 2.5) {
        // Moonstone — Satin Slate-Blue aluminum + Moonstone band
        caseCol  = vec3(0.52, 0.58, 0.65);
        bandCol  = vec3(0.36, 0.42, 0.49);
        crownCol = vec3(0.62, 0.68, 0.74);
    } else if (f < 3.5) {
        // Iris — Polished Silver aluminum + soft Iris/Lavender-grey band
        caseCol  = vec3(0.84, 0.85, 0.86);
        bandCol  = vec3(0.47, 0.44, 0.56);
        crownCol = vec3(0.90, 0.90, 0.91);
    } else {
        // Let Theme — harmonizes directly with the active desktop palette
        caseCol  = mix(vec3(0.30, 0.32, 0.35), accent, 0.55);
        bandCol  = mix(vec3(0.14, 0.15, 0.17), accent, 0.42);
        crownCol = mix(vec3(0.45, 0.47, 0.50), accent, 0.65);
    }
}

// Rounded Pixel Inflate Bubble digits for "10:09" on the watchface
float sdDigit1(vec2 p) {
    float stem = sdRoundRect(p - vec2(0.2, 0.0), vec2(1.05, 3.8), 1.0);
    float flag = sdSeg(p, vec2(-1.2, 2.2), vec2(0.2, 3.6)) - 0.9;
    return min(stem, flag);
}

float sdDigit0(vec2 p) {
    float outer = sdRoundRect(p, vec2(2.65, 3.85), 2.55);
    float inner = sdRoundRect(p, vec2(0.95, 1.95), 0.90);
    return max(outer, -inner);
}

float sdDigit9(vec2 p) {
    float headOuter = length(p - vec2(0.0, 1.45)) - 2.45;
    float headInner = length(p - vec2(0.0, 1.45)) - 0.85;
    float head = max(headOuter, -headInner);
    float tail = sdSeg(p, vec2(1.65, 1.2), vec2(-0.55, -3.1)) - 1.02;
    return min(head, tail);
}

// Live Actua 360 OLED front display shader — renders Let Bubble Arcs watchface & updater states.
vec3 renderWatchScreen(vec2 p, vec3 nView, vec3 incident, vec3 reflView, float gloss) {
    float r = length(p);
    // Ultra-thin symmetrical Actua 360 bezel (~2.6mm on the 45mm watch)
    float screenR = 19.3;
    vec3 col = vec3(0.008, 0.009, 0.012);

    if (r < screenR) {
        float inside = smoothstep(screenR, screenR - 0.35, r);
        vec3 ui = vec3(0.010, 0.012, 0.014);
        vec3 faceTint = u_finish < 0.5 ? mix(vec3(0.84, 0.86, 0.88), accent, 0.55)
                      : u_finish < 1.5 ? mix(vec3(0.92, 0.89, 0.84), accent, 0.45)
                      : u_finish < 2.5 ? vec3(0.62, 0.78, 0.94)
                      : u_finish < 3.5 ? vec3(0.82, 0.74, 0.96)
                      : accent;

        if (u_state < 1.5) {
            // STATE 0 (Standby AOD) vs STATE 1 (Connected Active) — Let Bubble Arcs 1.6!
            bool active = u_state >= 0.5;
            float dim = active ? 1.0 : 0.62;

            // Minute track on the curved edge; every fifth marker is longer.
            float sector = atan(p.y, p.x + 0.00001) * (30.0 / 3.14159265);
            float major = 1.0 - step(0.5, mod(round(sector), 5.0));
            float tick = max(abs(fract(sector + 0.5) - 0.5) * 1.9 - 0.14 - 0.09 * major,
                             abs(r - 18.1 + 0.22 * major) - 0.36 - 0.22 * major);
            ui += faceTint * dim * (0.55 + 0.35 * major) * (1.0 - smoothstep(-0.12, 0.12, tick));

            // Subtle radial glow behind bubble digits when connected
            if (active) {
                ui += faceTint * 0.09 * exp(-0.008 * r * r);
            }

            // Top & Bottom horizontal pill complications (2 Material 3 capsules)
            float topPill = sdRoundRect(p - vec2(0.0, 13.0), vec2(7.6, 2.35), 2.30);
            float botPill = sdRoundRect(p - vec2(0.0, -13.0), vec2(7.6, 2.35), 2.30);
            if (active) {
                ui = mix(ui, faceTint * 0.22, smoothstep(0.25, -0.25, topPill));
                ui = mix(ui, faceTint * 0.22, smoothstep(0.25, -0.25, botPill));
                // Live ranged progress bar inside bottom battery pill
                float fill = max(botPill + 0.55, p.x - 4.2);
                ui = mix(ui, faceTint * 0.88, smoothstep(0.22, -0.22, fill));
                // Date text bars in top pill
                float dateBar = sdRoundRect(p - vec2(0.0, 13.0), vec2(4.2, 0.65), 0.6);
                ui = mix(ui, mix(faceTint, vec3(1.0), 0.65), smoothstep(0.20, -0.20, dateBar));
            } else {
                // AOD thin 2px outlines
                float topRim = abs(topPill) - 0.30;
                float botRim = abs(botPill) - 0.30;
                ui = mix(ui, faceTint * 0.52, smoothstep(0.22, -0.22, min(topRim, botRim)));
            }

            // 4 Side Material 3 Expressive Badges:
            // Upper-left squircle, lower-left 6-lobe scallop, upper-right 8-lobe scallop, lower-right squircle
            float ul = sdRoundRect(p - vec2(-12.6, 5.4), vec2(2.9, 2.9), 1.35);
            float ll = sdScallop(p - vec2(-12.6, -5.4), 3.25, 6.0);
            float ur = sdScallop(p - vec2(12.6, 5.4), 3.25, 8.0);
            float lr = sdRoundRect(p - vec2(12.6, -5.4), vec2(2.9, 2.9), 1.35);
            float badges = min(min(ul, ll), min(ur, lr));
            if (active) {
                ui = mix(ui, faceTint * 0.20, smoothstep(0.25, -0.25, badges));
                float bRim = abs(badges) - 0.28;
                ui = mix(ui, faceTint * 0.68, smoothstep(0.22, -0.22, bRim));
                // Tiny inner complication dots/bars
                for (int i = 0; i < 4; i++) {
                    vec2 bc = (i == 0) ? vec2(-12.6, 5.4)
                            : (i == 1) ? vec2(-12.6, -5.4)
                            : (i == 2) ? vec2(12.6, 5.4)
                            : vec2(12.6, -5.4);
                    float dotD = length(p - bc) - 0.95;
                    ui = mix(ui, mix(faceTint, vec3(1.0), 0.55), smoothstep(0.20, -0.20, dotD));
                }
            } else {
                float bRim = abs(badges) - 0.28;
                ui = mix(ui, faceTint * 0.45, smoothstep(0.22, -0.22, bRim));
            }

            // Center large Pixel Inflate Bubble time: "10" / "09" stacked cleanly like Bubble Arcs!
            // Top row: 10 (y = +4.2), Bottom row: 09 (y = -4.2) — bold, overlapping inflated geometry
            float d1 = sdDigit1(p - vec2(-3.2, 4.3));
            float d2 = sdDigit0(p - vec2(2.6, 4.3));
            float d3 = sdDigit0(p - vec2(-2.9, -4.3));
            float d4 = sdDigit9(p - vec2(3.1, -4.3));
            float digits = min(min(d1, d2), min(d3, d4));
            // Black halo separating overlapping digits
            float halo = digits - 0.55;
            ui = mix(ui, vec3(0.008), smoothstep(0.25, -0.25, halo));
            vec3 digitCol = mix(faceTint, vec3(1.0), active ? 0.42 : 0.20) * dim;
            ui = mix(ui, digitCol, smoothstep(0.24, -0.24, digits));
        } else if (u_state < 2.5) {
            // STATE 2: Wireless Debugging / Pairing Confirmation Prompt
            float pulse = 0.55 + 0.45 * sin(u_time * 4.2);
            float ring = abs(r - 16.5) - 0.95;
            ui = mix(ui, accent, smoothstep(0.30, -0.30, ring) * (0.48 + 0.52 * pulse));
            // Wireless icon arcs at top
            vec2 wp = p - vec2(0.0, 5.5);
            for (int i = 0; i < 3; i++) {
                float wr = 2.6 + float(i) * 2.4;
                float arc = max(abs(length(wp) - wr) - 0.55, -(wp.y - abs(wp.x) * 0.72));
                ui = mix(ui, accent, smoothstep(0.25, -0.25, arc));
            }
            // 6 pairing code dots
            for (int i = 0; i < 6; i++) {
                float dx = -8.5 + float(i) * 3.4;
                float dotD = length(p - vec2(dx, -2.5)) - 0.95;
                float lit = 0.55 + 0.45 * sin(u_time * 5.0 - float(i) * 0.7);
                ui = mix(ui, mix(accent, vec3(1.0), 0.35) * lit, smoothstep(0.22, -0.22, dotD));
            }
            float pill = sdRoundRect(p - vec2(0.0, -10.0), vec2(6.5, 2.4), 2.3);
            ui = mix(ui, accent * (0.80 + 0.20 * pulse), smoothstep(0.25, -0.25, pill));
        } else if (u_state < 3.5) {
            // STATE 3: Installing / Building — Circular Wear OS progress ring around Actua 360 bezel
            float track = abs(r - 15.8) - 1.45;
            ui = mix(ui, accent * 0.24, smoothstep(0.32, -0.32, track));
            float ang = mod(atan(p.x, p.y), 6.2831853);
            float prog = clamp(u_progress, 0.08, 1.0);
            float filled = smoothstep(0.05, -0.05, ang - prog * 6.2831853);
            ui = mix(ui, accent, smoothstep(0.32, -0.32, track) * filled);
            // Animated downward arrow in center
            float bob = sin(u_time * 4.5) * 1.1;
            vec2 ap = p - vec2(0.0, bob);
            float stem = sdSeg(ap, vec2(0.0, 5.2), vec2(0.0, -4.4)) - 1.05;
            float tipL = sdSeg(ap, vec2(-4.0, -0.4), vec2(0.0, -4.8)) - 1.05;
            float tipR = sdSeg(ap, vec2(4.0, -0.4), vec2(0.0, -4.8)) - 1.05;
            ui = mix(ui, mix(accent, vec3(1.0), 0.50), smoothstep(0.28, -0.28, min(stem, min(tipL, tipR))));
        } else {
            // STATE 4: Update Complete
            float disc = r - 14.5;
            float ring = abs(r - 14.5) - 1.35;
            ui = mix(ui, accent * 0.22, smoothstep(0.32, -0.32, disc));
            ui = mix(ui, accent, smoothstep(0.32, -0.32, ring));
            float chk1 = sdSeg(p, vec2(-5.8, -0.2), vec2(-1.4, -4.8)) - 1.35;
            float chk2 = sdSeg(p, vec2(-1.4, -4.8), vec2(6.4, 4.4)) - 1.35;
            ui = mix(ui, mix(accent, vec3(1.0), 0.55), smoothstep(0.28, -0.28, min(chk1, chk2)));
        }

        col = mix(col, ui, inside);
    }

    // Long softbox reflections sit mainly on the curved perimeter, leaving
    // the centre of the OLED legible even as the watch turns away.
    float fresnel = pow(1.0 - clamp(dot(-incident, nView), 0.0, 1.0), 3.4);
    float rim = smoothstep(16.8, 22.45, r);
    float strip = smoothstep(0.42, 0.97, dot(reflView, normalize(vec3(0.34, 0.85, 0.36))));
    vec3 highlight = studioEnv(reflView) * (0.05 + 0.16 * rim + 0.27 * fresnel);
    highlight += vec3(0.30 * strip + 0.18 * gloss) * rim;
    return col + highlight;
}

// Four broad metal electrodes on the convex back. The central optical
// window contains a square emitter and eight alternating ports.
vec3 renderSensorBack(vec2 p, vec3 env, float fresnel, float gloss) {
    float r = length(p);
    vec3 col = vec3(0.054, 0.053, 0.058);
    vec2 gaps = vec2(0.88) - abs(p);
    float plate = -smin(-gaps.x, -gaps.y, 0.9);
    plate = -smin(-plate, min(15.6 - r, r - 6.05), 1.3);
    vec3 metal = vec3(0.33, 0.325, 0.32) + env * 0.115 + 0.005 * p.y;
    col = mix(col, metal, 1.0 - smoothstep(-0.09, 0.09, plate));
    col += vec3(0.10) * (1.0 - smoothstep(0.0, 0.16, abs(r - 18.9)));
    if (r < 6.05) {
        vec2 q = abs(p);
        float port = length(vec2(max(q.x, q.y), min(q.x, q.y)) - vec2(4.0, 0.0));
        float led = min(length(q - 2.82) - 0.82, sdRoundRect(p, vec2(1.02), 0.65));
        float power = u_state < 0.5 ? 0.0 : 0.86 + 0.14 * sin(u_time * 3.0);
        col = mix(vec3(0.034), vec3(0.18, 0.21, 0.21), 1.0 - smoothstep(0.8, 1.1, port));
        col += vec3(0.07, 0.38, 0.12) * power * exp(-max(0.0, led) * 0.88);
        vec3 emitter = vec3(0.13, 0.23, 0.18) + vec3(0.72, 0.89, 0.68) * power;
        col = mix(col, emitter, 1.0 - smoothstep(-0.26, 0.05, led));
    }
    return col + env * (0.06 + 0.15 * fresnel) + vec3(0.18) * gloss;
}

vec4 traceWatch(vec2 pixel) {
    vec2 pos = (pixel - view.xy * 0.5) / min(view.x, view.y);
    vec2 uv = pos * 2.05 / zoom;

    const float camDist = 5.8;
    vec3 eye = vec3(0.0, 0.0, camDist);
    vec3 incident = normalize(vec3(uv, -camDist));
    vec3 ray = incident;
    eye.yz = rot2(-view.w) * eye.yz;
    ray.yz = rot2(-view.w) * ray.yz;
    eye.zx = rot2(view.z) * eye.zx;
    ray.zx = rot2(view.z) * ray.zx;

    // Orbit the buckle and display together. Account for the extra width of
    // the head in oblique views and the projecting clasp in profile.
    float pivotZ = WRIST_Z - 0.4 + 8.0 * cos(view.z) * cos(view.z);
    eye.z += pivotZ * mm;
    int maxSteps = u_quality > 0.5 ? 136 : 84;
    float eps = u_quality > 0.5 ? 0.00042 : 0.00075;
    float t = camDist - 0.76;
    vec2 hit = vec2(1.0, 0.0);
    vec3 p = eye;
    for (int i = 0; i < 136; i++) {
        if (i >= maxSteps) break;
        p = eye + ray * t;
        hit = model(p);
        if (hit.x < eps || t > camDist + 0.76) break;
        t += hit.x;
    }
    if (hit.x >= eps || t > camDist + 0.76) return vec4(0.0);

    vec3 nWorld = calcNormal(p);
    float ao = hit.y == M_GLASS ? 1.0 : calcAO(p, nWorld);

    vec3 nView = nWorld;
    nView.zx = rot2(-view.z) * nView.zx;
    nView.yz = rot2(view.w) * nView.yz;

    vec3 reflView = reflect(incident, nView);
    vec3 env = studioEnv(reflView);
    float ndv = clamp(dot(-incident, nView), 0.0, 1.0);
    float fresnel = pow(1.0 - ndv, 3.4);

    vec3 keyView = normalize(vec3(-0.48, 0.74, 0.48));
    vec3 keyWorld = keyView;
    keyWorld.yz = rot2(-view.w) * keyWorld.yz;
    keyWorld.zx = rot2(view.z) * keyWorld.zx;

    float sh = 1.0;
    if (u_quality > 0.5 && (hit.y == M_CASE || hit.y == M_BAND || hit.y == M_CROWN)) {
        sh = softShadow(p + nWorld * 0.004, keyWorld, 0.008, 0.36, 10.0);
    }

    float diff = clamp(dot(nView, keyView), 0.0, 1.0);
    float keyLight = 0.48 + 0.46 * diff * sh + 0.16 * max(0.0, nView.y);
    float spec1 = pow(max(0.0, dot(reflView, normalize(vec3(-0.58, 0.84, 0.52)))), 26.0) * sh;
    float spec2 = pow(max(0.0, dot(reflView, normalize(vec3(0.88, 0.24, -0.45)))), 34.0);
    float softSpec = pow(max(0.0, dot(reflView, normalize(vec3(-0.54, 0.76, 0.54)))), 6.0) * sh;
    float gloss = spec1 + 0.72 * spec2;

    float grain = fract(52.982 * fract(dot(pixel, vec2(0.06711, 0.00584)))) - 0.5;
    vec3 pMM = p / mm;
    vec3 caseCol, bandCol, crownCol;
    finishPalette(u_finish, caseCol, bandCol, crownCol);

    vec3 col;
    float id = hit.y;

    if (id == M_GLASS) {
        col = renderWatchScreen(pMM.xy, nView, incident, reflView, gloss);
    } else if (id == M_BACK) {
        col = renderSensorBack(pMM.xy, env, fresnel, gloss);
    } else if (id == M_CASE || id == M_CROWN || id == M_BUTTON) {
        vec3 base = (id == M_CROWN) ? crownCol : caseCol;
        float polish = u_finish < 0.5 ? 0.17 : 0.57;
        col = base * (0.25 + 0.62 * keyLight + 0.016 * grain);
        col += (env * 0.62 + vec3(0.45 * gloss + 0.24 * fresnel)) * polish;
        if (id == M_CROWN) col += vec3(0.14 * ndv + 0.16 * gloss);
        if (id == M_BUTTON) col *= 1.18;
    } else if (id == M_BAND) {
        // Matte fluoroelastomer, with broad studio highlights on the round edges.
        float wrap = 0.82 + 0.20 * nView.y - 0.135 * nView.x;
        col = bandCol * (wrap + 0.10 * diff * sh + 0.016 * grain);
        col += vec3(0.105 * softSpec + 0.10 * fresnel);
    } else if (id == M_STUD) {
        col = vec3(0.32 + 0.26 * keyLight + 0.04 * grain) + env * 0.55;
    } else if (id == M_PIN_PAD) {
        // Brushed platinum/gold Quick Charge side contacts
        vec3 pinCol = vec3(0.84, 0.76, 0.58);
        col = pinCol * (0.58 + 0.42 * keyLight) + env * 0.45 + vec3(0.5) * gloss;
        if (u_state >= 2.5 && u_state < 3.5) {
            col += accent * (0.30 + 0.25 * sin(u_time * 5.0));
        }
    } else if (id == M_PIN_RING || id == M_GASKET || id == M_SPEAKER) {
        col = vec3(0.022, 0.024, 0.028) * (0.7 + 0.4 * keyLight);
    } else {
        col = caseCol * (0.55 + 0.45 * keyLight) + env * 0.35;
    }

    return vec4(col * ao, 1.0);
}

void main() {
    if (u_quality > 0.5) {
        // 4x rotated-grid supersampling (RGSS) for crisp studio cached frames
        vec4 s0 = traceWatch(gl_FragCoord.xy + vec2(-0.375,  0.125));
        vec4 s1 = traceWatch(gl_FragCoord.xy + vec2( 0.125,  0.375));
        vec4 s2 = traceWatch(gl_FragCoord.xy + vec2( 0.375, -0.125));
        vec4 s3 = traceWatch(gl_FragCoord.xy + vec2(-0.125, -0.375));
        color = (s0 + s1 + s2 + s3) * 0.25;
    } else {
        color = traceWatch(gl_FragCoord.xy);
    }
}
