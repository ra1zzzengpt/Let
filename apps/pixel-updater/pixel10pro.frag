#version 330 core
// Google Pixel 10 Pro — Reference-matched CAD-proportioned (152.8 x 72.0 x 8.5 mm) raymarched SDF model.
// Authentic asymmetric Pixel 10 Pro Camera Bar: full-width matte/polished metal pill with
// left-shifted obsidian glass lens bay (Wide + Ultrawide + 5x Periscope) and right metal bay (Flash + Temp sensor).
// Supports adaptive quality (u_quality = 0 fast 60fps interactive; u_quality = 1 cached 4x SSAA + soft shadows).
uniform vec4 view;       // viewport width, height, yaw, pitch
uniform float zoom;
uniform vec3 accent;     // active Let shell palette accent
uniform float u_time;    // seconds for live OLED / status animations
uniform float u_state;   // 0=standby, 1=connected, 2=confirm, 3=installing, 4=done
uniform float u_progress;// 0..1 install/build progress
uniform float u_finish;  // 0=Obsidian, 1=Porcelain, 2=Jade, 3=Moonstone, 4=Let Theme
uniform float u_quality; // 0.0=interactive fast, 1.0=cached studio high-detail (4x SSAA + soft shadow)
out vec4 color;

const float mm = 0.0108;
const float HALF_W = 36.0;
const float HALF_H = 76.4;
const float HALF_T = 4.25;
const float CORNER_R = 13.4;  // Large concentric Pixel 10 Pro corners

// Iconic Pixel 10 Pro Camera Bar (rear -Z; in rear view +X is viewer-left, -X is viewer-right)
const float BAR_Y = 50.0;
const float BAR_HALF_W = 32.3;
const float BAR_HALF_H = 12.1;
const float BAR_DEPTH = 3.55;

// Left-shifted glossy black glass lens pill inside the metallic Camera Bar
// Spans x in [-20.0, +31.0] (viewer left..mid-right), leaving open metal bay [-32.3, -20.0] on viewer-right!
const float BAY_CX = 5.5;
const float BAY_HALF_W = 25.5;
const float BAY_HALF_H = 10.9;

// Material IDs
const float M_FRAME     = 1.0;
const float M_BACK      = 2.0;
const float M_FRONT     = 3.0;
const float M_CAM_METAL = 4.0;
const float M_CAM_RIM   = 5.0;
const float M_VISOR     = 6.0;
const float M_FLASH     = 7.0;
const float M_SENSOR    = 8.0;
const float M_ANTENNA   = 9.0;
const float M_PORT      = 10.0;
const float M_TONGUE    = 11.0;
const float M_BUTTON    = 12.0;
const float M_SPEAKER   = 13.0;
const float M_GASKET    = 14.0;
const float M_GOLD_PIN  = 15.0;

mat2 rot2(float a) {
    float c = cos(a), s = sin(a);
    return mat2(c, s, -s, c);
}

float sdRoundRect(vec2 p, vec2 b, float r) {
    vec2 d = abs(p) - b + r;
    return min(max(d.x, d.y), 0.0) + length(max(d, 0.0)) - r;
}

float sdExtrude(float d2, float z, float h, float bev) {
    vec2 w = vec2(d2, abs(z) - h) + bev;
    return min(max(w.x, w.y), 0.0) + length(max(w, 0.0)) - bev;
}

float sdBox3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.0) + length(max(d, 0.0)) - r;
}

float sdSeg(vec2 p, vec2 a, vec2 b) {
    vec2 pa = p - a, ba = b - a;
    float h = clamp(dot(pa, ba) / dot(ba, ba), 0.0, 1.0);
    return length(pa - ba * h);
}

float smin(float a, float b, float k) {
    float h = clamp(0.5 + 0.5 * (b - a) / k, 0.0, 1.0);
    return mix(b, a, h) - k * h * (1.0 - h);
}

void addMat(inout vec2 hit, float d, float mat) {
    if (d < hit.x) hit = vec2(d, mat);
}

// Reference-matched Google 'G' (centered at origin of rear face; diameter ~17.6 mm).
float sdGoogleG(vec2 uv) {
    float r = length(uv);
    float ring = abs(r - 7.15) - 1.65;
    // Upper-right wedge opening (~2 deg to ~44 deg)
    float belowDiag = dot(uv, normalize(vec2(-0.695, 0.719)));
    float aboveHoriz = -uv.y + 0.20;
    float rightHalf = -uv.x;
    float wedge = max(belowDiag, max(aboveHoriz, rightHalf));
    float gRing = max(ring, -wedge);
    // Horizontal bar extending from slightly past center to outer right radius
    float bar = sdRoundRect(uv - vec2(4.45, -0.10), vec2(4.35, 1.55), 0.14);
    bar = max(bar, r - 8.80);
    return min(gRing, bar);
}

// 12-wave scallop contour (LetWidgets 4.9 Pixel analog clock).
float sdScallop(vec2 p, float radius) {
    float ang = atan(p.y, p.x);
    float wave = radius * (0.935 + 0.065 * cos(12.0 * ang));
    return length(p) - wave;
}

// Procedural studio HDRI environment map for authentic polished metal & glass reflections.
vec3 studioEnv(vec3 d) {
    vec3 env = mix(vec3(0.05, 0.055, 0.062), vec3(0.22, 0.235, 0.26), smoothstep(-0.35, 0.85, d.y));
    float horizon = exp(-20.0 * (d.y + 0.04) * (d.y + 0.04));
    env *= (1.0 - 0.68 * horizon);
    // Overhead softbox diffuser
    float topSoft = smoothstep(0.36, 0.86, d.y) * smoothstep(0.92, 0.08, abs(d.x));
    env += vec3(0.98, 0.99, 1.00) * (0.95 * topSoft);
    // Upper-left key light strip
    float leftStrip = smoothstep(0.54, 0.94, dot(d, normalize(vec3(-0.72, 0.54, 0.44))));
    env += vec3(1.00, 0.99, 0.96) * (1.30 * leftStrip);
    // Right rim strip
    float rightStrip = smoothstep(0.66, 0.96, dot(d, normalize(vec3(0.86, 0.24, -0.44))));
    env += vec3(0.88, 0.93, 1.00) * (0.92 * rightStrip);
    // Subtle lower bounce
    float bounce = smoothstep(-0.18, -0.78, d.y) * smoothstep(0.85, 0.0, abs(d.x));
    env += vec3(0.14, 0.15, 0.17) * (0.45 * bounce);
    return env;
}

vec2 modelMM(vec3 p) {
    float bound = sdBox3(p - vec3(0.0, 0.0, -1.8), vec3(39.0, 79.0, 8.0), 4.0);
    if (bound > 5.0) return vec2(bound, M_FRAME);

    float body2D = sdRoundRect(p.xy, vec2(HALF_W, HALF_H), CORNER_R);

    // Main flat-rail machined aluminum/titanium frame with crisp Pixel 10 Pro outer border.
    float frame = sdExtrude(body2D, p.z, HALF_T, 0.92);
    vec2 hit = vec2(frame, M_FRAME);

    // Antenna band breaks (visible on left/right rails near top & bottom, plus top-left & mmWave pill)
    if (abs(p.z) < 3.1) {
        float sideTop = abs(p.y - 59.5) - 0.85;
        float sideBot = abs(p.y + 61.0) - 0.85;
        float sideBands = min(sideTop, sideBot);
        float topLeftBand = max(abs(p.x + 21.0) - 0.85, -(p.y - (HALF_H - 1.6)));
        float onRail = max(abs(body2D + 0.22) - 0.36, abs(p.z) - 2.85);
        float ant = min(max(sideBands, onRail), max(topLeftBand, onRail));
        float mmWave = sdBox3(p - vec3(0.0, HALF_H - 0.12, 0.0), vec3(9.4, 0.45, 1.35), 0.36);
        ant = min(ant, mmWave);
        addMat(hit, max(frame - 0.015, ant), M_ANTENNA);
    }

    // Thin dark gasket parting line separating polished frame from glass panels (1.25mm visible metallic bezel)
    float glass2D = sdRoundRect(p.xy, vec2(HALF_W - 1.25, HALF_H - 1.25), CORNER_R - 1.25);
    if (abs(p.z) > HALF_T - 0.65) {
        float gasket2D = abs(glass2D - 0.12) - 0.16;
        float gFront = max(gasket2D, abs(p.z - (HALF_T - 0.12)) - 0.22);
        float gBack  = max(gasket2D, abs(p.z + (HALF_T - 0.12)) - 0.22);
        addMat(hit, min(gFront, gBack), M_GASKET);
    }

    // Front Gorilla Glass Victus 2 panel (+Z) flush inside the visible polished metallic rail
    float frontGlass = sdExtrude(glass2D, p.z - (HALF_T - 0.34), 0.38, 0.16);
    addMat(hit, frontGlass, M_FRONT);

    // Back silky matte frosted Gorilla Glass panel (-Z)
    float backGlass = sdExtrude(glass2D, p.z + (HALF_T - 0.34), 0.38, 0.18);
    addMat(hit, backGlass, M_BACK);

    // Right rail hardware buttons (Pixel signature: Power ABOVE Volume rocker; visible on left of rear view!)
    if (p.x > HALF_W - 2.2) {
        float pwrRec = sdBox3(p - vec3(HALF_W + 0.04, 21.0, 0.0), vec3(0.32, 6.3, 1.42), 0.42);
        float volRec = sdBox3(p - vec3(HALF_W + 0.04, -2.5, 0.0), vec3(0.32, 12.7, 1.42), 0.42);
        hit.x = max(hit.x, -min(pwrRec, volRec));
        float pwr = sdBox3(p - vec3(HALF_W + 0.46, 21.0, 0.0), vec3(0.94, 5.8, 1.08), 0.52);
        float vol = sdBox3(p - vec3(HALF_W + 0.46, -2.5, 0.0), vec3(0.94, 12.2, 1.08), 0.52);
        addMat(hit, min(pwr, vol), M_BUTTON);
    }

    // Bottom rail: beveled USB-C port with gold-pin contact tongue + speaker slots + SIM tray
    if (p.y < -HALF_H + 5.8) {
        float usbc2D = sdRoundRect(p.xz, vec2(4.45, 1.50), 1.46);
        float usbcBevel = sdRoundRect(p.xz, vec2(4.78, 1.75), 1.70);
        float usbcCut = min(
            max(usbc2D, p.y - (-HALF_H + 3.4)),
            max(usbcBevel, p.y - (-HALF_H + 0.32))
        );
        hit.x = max(hit.x, -usbcCut);
        float usbcFloor = max(usbc2D - 0.15, abs(p.y - (-HALF_H + 3.4)) - 0.24);
        float usbcWall = max(abs(usbc2D) - 0.26, max(p.y - (-HALF_H + 3.4), (-HALF_H + 0.22) - p.y));
        addMat(hit, min(usbcFloor, usbcWall), M_PORT);
        float tongue = sdBox3(p - vec3(0.0, -HALF_H + 1.95, 0.0), vec3(3.15, 1.40, 0.34), 0.13);
        addMat(hit, tongue, M_TONGUE);
        if (abs(p.x) < 2.8 && abs(p.z) < 0.55) {
            float pinX = mod(p.x + 0.25, 0.50) - 0.25;
            float pins = sdBox3(vec3(pinX, p.y - (-HALF_H + 1.45), abs(p.z) - 0.33), vec3(0.12, 0.55, 0.06), 0.03);
            addMat(hit, max(pins, abs(p.x) - 2.65), M_GOLD_PIN);
        }

        float spk2D = sdRoundRect(vec2(abs(p.x) - 14.8, p.z), vec2(4.15, 0.72), 0.68);
        float spkCut = max(spk2D, p.y - (-HALF_H + 1.5));
        hit.x = max(hit.x, -spkCut);
        float spkBack = max(spk2D, abs(p.y - (-HALF_H + 1.5)) - 0.22);
        addMat(hit, spkBack, M_SPEAKER);

        float simPin = length(p.xz - vec2(-23.0, 0.0)) - 0.50;
        hit.x = max(hit.x, -max(simPin, p.y - (-HALF_H + 1.1)));
        float simTray = abs(sdRoundRect(p.xz - vec2(-25.6, 0.0), vec2(4.1, 1.22), 1.18)) - 0.08;
        addMat(hit, max(simTray, abs(p.y + HALF_H) - 0.25), M_GASKET);
    }

    // Top microphone pinhole
    if (p.y > HALF_H - 3.0) {
        float topMic = max(length(p.xz - vec2(17.5, 0.0)) - 0.52, (HALF_H - 1.1) - p.y);
        hit.x = max(hit.x, -topMic);
    }

    // Hairline earpiece speaker slit tucked right at the top bezel edge
    if (p.z > HALF_T - 0.9 && p.y > HALF_H - 3.6) {
        float ear = sdRoundRect(p.xy - vec2(0.0, HALF_H - 1.85), vec2(6.0, 0.28), 0.26);
        hit.x = max(hit.x, -max(ear, (HALF_T - 0.55) - p.z));
        addMat(hit, max(ear, abs(p.z - (HALF_T - 0.55)) - 0.08), M_SPEAKER);
    }

    // ===== Iconic Google Pixel 10 Pro Asymmetric Camera Bar (-Z) =====
    if (p.z < -HALF_T + 1.6 && p.y > BAR_Y - BAR_HALF_H - 3.5 && p.y < BAR_Y + BAR_HALF_H + 3.5) {
        vec2 bp = p.xy - vec2(0.0, BAR_Y);
        float barZ0 = -HALF_T;
        float barZ1 = -HALF_T - BAR_DEPTH;
        float barMidZ = 0.5 * (barZ0 + barZ1);
        float barHalfZ = 0.5 * BAR_DEPTH;

        // Wide, bold machined aluminum stadium island with subtle taper and smooth base fillet
        float taper = clamp((-p.z - HALF_T) / BAR_DEPTH, 0.0, 1.0);
        float outerPill = sdRoundRect(bp, vec2(BAR_HALF_W, BAR_HALF_H) - 0.28 * taper, BAR_HALF_H - 0.28 * taper);
        float barBody = sdExtrude(outerPill, p.z - barMidZ, barHalfZ, 0.58);
        float collarPill = sdRoundRect(bp, vec2(BAR_HALF_W + 0.52, BAR_HALF_H + 0.52), BAR_HALF_H + 0.52);
        float collar = sdExtrude(collarPill, p.z - (barZ0 - 0.36), 0.42, 0.38);
        addMat(hit, smin(barBody, collar, 0.28), M_CAM_METAL);

        // Polished hairline outer edge highlight along the front face of the Camera Bar
        float outerLip = abs(outerPill + 0.45) - 0.45;
        addMat(hit, max(barBody - 0.02, max(outerLip, abs(p.z - barZ1) - 0.55)), M_CAM_RIM);

        // Left-shifted glossy black glass lens pill (x in [-20.0, +31.0]), framed by crisp 0.7mm bright metal lip!
        vec2 bayP = bp - vec2(BAY_CX, 0.0);
        float bay2D = sdRoundRect(bayP, vec2(BAY_HALF_W, BAY_HALF_H), BAY_HALF_H);
        // Fine bright polished chamfer ring right around the black glass capsule
        float bayRim = abs(bay2D - 0.30) - 0.38;
        addMat(hit, sdExtrude(bayRim, p.z - (barZ1 + 0.14), 0.18, 0.08), M_CAM_RIM);

        // Flush glossy black obsidian visor glass covering all 3 lenses cleanly as one unified dark pill!
        float visorGlass = sdExtrude(bay2D, p.z - (barZ1 + 0.18), 0.18, 0.08);
        addMat(hit, visorGlass, M_VISOR);

        // Open metallic right bay (viewer-right = -X, centered around x = -25.6):
        // LED Flash (upper) + Temperature Sensor (lower) + tiny mic pinhole!
        float dFlash = length(bp - vec2(-25.3, 3.85));
        addMat(hit, sdExtrude(abs(dFlash - 2.38) - 0.22, p.z - (barZ1 + 0.10), 0.14, 0.06), M_CAM_RIM);
        addMat(hit, sdExtrude(dFlash - 2.18, p.z - (barZ1 + 0.14), 0.14, 0.06), M_FLASH);

        float dTemp = length(bp - vec2(-25.3, -3.85));
        addMat(hit, sdExtrude(abs(dTemp - 1.85) - 0.20, p.z - (barZ1 + 0.10), 0.14, 0.06), M_CAM_RIM);
        addMat(hit, sdExtrude(dTemp - 1.66, p.z - (barZ1 + 0.15), 0.14, 0.06), M_SENSOR);

        // Rear microphone pinhole in open metal between black lens pill and flash/sensor
        float rMic = length(bp - vec2(-21.6, 0.0)) - 0.56;
        hit.x = max(hit.x, -max(rMic, p.z - (barZ1 + 0.65)));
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
        if (h < 0.0004) return 0.22;
        res = min(res, k * h / t);
        t += clamp(h, 0.008, 0.09);
        if (t > maxt) break;
    }
    return clamp(0.22 + 0.78 * res, 0.22, 1.0);
}

float calcAO(vec3 p, vec3 n) {
    if (u_quality < 0.5) {
        return clamp(0.50 + 2.4 * model(p + n * 0.055).x + 1.0 * model(p + n * 0.14).x, 0.38, 1.0);
    }
    float occ = 0.0;
    float sca = 1.0;
    for (int i = 1; i <= 5; i++) {
        float h = 0.015 * float(i) * float(i);
        float d = model(p + n * h).x;
        occ += (h - d) * sca;
        sca *= 0.68;
    }
    return clamp(1.0 - 2.4 * occ, 0.34, 1.0);
}

// Reference-tuned Pixel 10 Pro finishes (matte frosted glass + satin/polished metal rails & Camera Bar).
void finishPalette(float f, out vec3 backCol, out vec3 railCol, out vec3 barCol, out vec3 antCol) {
    if (f < 0.5) {
        // Obsidian — matches the reference photo: slate-graphite matte glass + bright satin aluminum/titanium bar
        backCol = vec3(0.218, 0.228, 0.238);
        railCol = vec3(0.390, 0.405, 0.422);
        barCol  = vec3(0.370, 0.386, 0.404);
        antCol  = vec3(0.240, 0.252, 0.264);
    } else if (f < 1.5) {
        // Porcelain — warm ceramic off-white matte glass + polished silver-champagne frame & bar
        backCol = vec3(0.875, 0.858, 0.822);
        railCol = vec3(0.845, 0.828, 0.790);
        barCol  = vec3(0.820, 0.805, 0.770);
        antCol  = vec3(0.680, 0.662, 0.625);
    } else if (f < 2.5) {
        // Jade — pistachio-sage matte glass + warm soft-gold polished rails & bar
        backCol = vec3(0.635, 0.720, 0.628);
        railCol = vec3(0.825, 0.780, 0.650);
        barCol  = vec3(0.785, 0.745, 0.628);
        antCol  = vec3(0.545, 0.585, 0.520);
    } else if (f < 3.5) {
        // Moonstone — cool slate-blue matte glass + brushed titanium-blue rails & bar
        backCol = vec3(0.445, 0.505, 0.580);
        railCol = vec3(0.615, 0.660, 0.725);
        barCol  = vec3(0.575, 0.620, 0.685);
        antCol  = vec3(0.350, 0.398, 0.460);
    } else {
        // Let Theme — harmonizes directly with active desktop palette
        backCol = mix(vec3(0.16, 0.17, 0.19), accent, 0.44);
        railCol = mix(vec3(0.36, 0.38, 0.41), accent, 0.60);
        barCol  = mix(vec3(0.32, 0.34, 0.37), accent, 0.54);
        antCol  = backCol * 0.76;
    }
}

// Unified glossy black glass visor with recessed subtle optics (matching the reference photo!).
vec3 renderCameraVisor(vec2 bp, vec3 ray, vec3 nWorld, vec3 env, float fresnel, float gloss) {
    // Deep jet-black monolithic optical glass base
    vec3 col = vec3(0.008, 0.009, 0.012);

    // Refracted parallax vector inside the protective glass cover
    vec3 refr = refract(ray, nWorld, 1.0 / 1.52);
    vec2 deepOff = refr.xy / max(0.35, abs(refr.z));

    // Three optical assemblies inside the left-shifted black pill (rear view: +X left, -X right):
    // 1) Wide 50MP at x=+20.2, 2) Ultrawide 48MP at x=+5.5, 3) 5x Periscope Telephoto at x=-9.5
    vec2 pWide  = bp - vec2(20.2, 0.0);
    vec2 pUltra = bp - vec2(5.5, 0.0);
    vec2 pTele  = bp - vec2(-9.5, 0.0);

    // --- 1. Wide Lens (viewer-left, subtle dark barrel + blue/violet optical depth) ---
    float rW = length(pWide);
    if (rW < 5.6) {
        vec2 wm = pWide + deepOff * 0.85;
        vec2 wd = pWide + deepOff * 1.65;
        float rimW = abs(rW - 4.7) - 0.32;
        col = mix(col, vec3(0.042, 0.046, 0.056), smoothstep(0.30, -0.30, rimW));
        float baffleW = 0.5 + 0.5 * sin(length(wm) * 6.5);
        col += vec3(0.014, 0.016, 0.022) * baffleW * smoothstep(4.6, 1.8, rW);
        float pupilW = length(wd) - 1.85;
        col = mix(col, vec3(0.016, 0.028, 0.062), smoothstep(0.35, -0.35, pupilW));
        float gW = exp(-0.85 * dot(wm - vec2(-1.1, 1.0), wm - vec2(-1.1, 1.0)));
        col += vec3(0.28, 0.34, 0.72) * (0.42 * gW);
    }

    // --- 2. Main/Ultrawide Center Lens (larger, prominent dark multi-element barrel like reference!) ---
    float rU = length(pUltra);
    if (rU < 6.4) {
        vec2 um = pUltra + deepOff * 0.90;
        vec2 ud = pUltra + deepOff * 1.80;
        float outerU = abs(rU - 5.45) - 0.36;
        float midU = abs(length(um) - 3.65) - 0.28;
        col = mix(col, vec3(0.058, 0.064, 0.076), smoothstep(0.30, -0.30, outerU));
        col = mix(col, vec3(0.045, 0.052, 0.068), smoothstep(0.28, -0.28, midU));
        float baffleU = 0.5 + 0.5 * sin(length(um) * 7.2);
        col += vec3(0.016, 0.018, 0.024) * baffleU * smoothstep(5.2, 2.0, rU);
        float domeU = length(um) - 2.65;
        float pupilU = length(ud) - 1.45;
        col = mix(col, vec3(0.018, 0.036, 0.074), smoothstep(0.35, -0.35, domeU));
        col = mix(col, vec3(0.008, 0.014, 0.028), smoothstep(0.28, -0.28, pupilU));
        // Signature subtle blue-cyan arc reflection on the big center lens (visible in reference!)
        float gU1 = exp(-0.70 * dot(um - vec2(-1.25, 1.15), um - vec2(-1.25, 1.15)));
        float gU2 = exp(-1.20 * dot(um - vec2(1.45, -1.20), um - vec2(1.45, -1.20)));
        col += vec3(0.26, 0.42, 0.82) * (0.50 * gU1) + vec3(0.18, 0.52, 0.62) * (0.28 * gU2);
    }

    // --- 3. 5x Periscope Telephoto (rectangular dark optical well + subtle square prism!) ---
    vec2 tm = pTele + deepOff * 0.80;
    vec2 td = pTele + deepOff * 1.65;
    float well = sdRoundRect(pTele, vec2(4.2, 5.1), 1.35);
    if (well < 0.8) {
        float wellRim = abs(well) - 0.25;
        col = mix(col, vec3(0.032, 0.036, 0.046), smoothstep(0.28, -0.28, wellRim));
        col = mix(col, vec3(0.012, 0.015, 0.022), smoothstep(0.25, -0.25, well));
        float prism = sdRoundRect(td, vec2(2.35, 3.15), 0.55);
        float prismEdge = abs(prism) - 0.22;
        float diag = smoothstep(1.5, -1.5, td.x * 0.6 - td.y * 0.8);
        col = mix(col, mix(vec3(0.014, 0.024, 0.048), vec3(0.045, 0.095, 0.165), diag * 0.72), smoothstep(0.25, -0.25, prism));
        col = mix(col, vec3(0.14, 0.18, 0.24), smoothstep(0.22, -0.22, prismEdge) * 0.75);
        float gT = exp(-0.90 * dot(tm - vec2(-0.9, 1.2), tm - vec2(-0.9, 1.2)));
        col += vec3(0.22, 0.46, 0.78) * (0.38 * gT);
    }

    // Smooth monolithic glass reflection across the entire black visor pill
    col += env * (0.07 + 0.28 * fresnel) + vec3(0.88, 0.92, 1.0) * (0.36 * gloss);
    return col;
}

// Sculptural Google Pixel 10 Pro abstract silky-wave wallpaper (matching the reference photo!).
vec3 pixelSilkWallpaper(vec2 suv, vec3 tint) {
    // Three stacked curved organic sculptural silk petals (exact mood of Pixel 10 Pro promo wallpaper!)
    vec3 col = vec3(0.024, 0.026, 0.030);

    // Top curved lobe
    vec2 p1 = suv - vec2(0.16, 0.82);
    float d1 = length(p1 * vec2(0.72, 1.38)) - 0.72;
    if (d1 < 0.06) {
        float sh = smoothstep(0.04, -0.45, d1);
        float grad = clamp(0.18 + 0.82 * smoothstep(-0.75, 0.55, -p1.x * 0.75 - p1.y * 1.1), 0.0, 1.0);
        vec3 petal1 = mix(vec3(0.04, 0.045, 0.05), tint * 0.82, pow(grad, 1.45));
        col = mix(col, petal1, smoothstep(0.04, -0.02, d1) * (0.35 + 0.65 * sh));
    }

    // Middle sweeping silk arch (brightest sculptural highlight across the center-left)
    vec2 p2 = suv - vec2(-0.18, -0.08);
    float d2 = length(p2 * vec2(0.68, 0.96)) - 0.86;
    if (d2 < 0.08) {
        float grad = clamp(smoothstep(0.75, -0.78, p2.x * 0.85 - p2.y * 0.95), 0.0, 1.0);
        vec3 petal2 = mix(vec3(0.035, 0.038, 0.042), tint * 0.96, pow(grad, 1.35));
        // Soft shadow rim along the lower curve
        float rim = smoothstep(-0.18, 0.0, d2);
        petal2 *= (1.0 - 0.45 * rim);
        col = mix(col, petal2, smoothstep(0.03, -0.02, d2));
    }

    // Bottom right curved silk fold
    vec2 p3 = suv - vec2(0.42, -0.92);
    float d3 = length(p3 * vec2(0.86, 0.92)) - 0.74;
    if (d3 < 0.06) {
        float grad = clamp(smoothstep(0.60, -0.55, p3.x * 0.9 - p3.y * 0.85), 0.0, 1.0);
        vec3 petal3 = mix(vec3(0.04, 0.044, 0.05), tint * 0.88, pow(grad, 1.4));
        col = mix(col, petal3, smoothstep(0.03, -0.02, d3));
    }

    return col;
}

// Live Super Actua LTPO OLED front display shader (coordinates in mm on front glass).
vec3 renderScreen(vec2 p, vec3 nView, vec3 incident, vec3 reflView, float gloss, vec3 backCol) {
    // Thin uniform symmetrical black bezels (~2.45mm from outer metal edge) with concentric corners
    float screenD = sdRoundRect(p, vec2(33.1, 73.5), 10.6);
    vec3 col = vec3(0.008, 0.009, 0.012);

    if (screenD < 0.0) {
        float inside = smoothstep(0.0, -0.26, screenD);
        vec2 suv = p / vec2(33.1, 73.5);

        // Wallpaper tint harmonizes with the chosen Pixel 10 Pro finish (silver-graphite on Obsidian, subtle accent on Theme!)
        vec3 wallTint = u_finish < 0.5 ? vec3(0.68, 0.70, 0.72)
                      : u_finish < 1.5 ? vec3(0.86, 0.83, 0.78)
                      : u_finish < 2.5 ? vec3(0.64, 0.76, 0.62)
                      : u_finish < 3.5 ? vec3(0.56, 0.66, 0.78)
                      : mix(vec3(0.65), accent, 0.75);

        vec3 ui = pixelSilkWallpaper(suv, wallTint);

        if (u_state < 0.5) {
            // ===== STATE 0: Standby — Iconic clean Pixel 10 Pro sculptural display (just like reference!) =====
            // Subtle bottom gesture bar + quiet USB indicator dot
            float navBar = sdRoundRect(p - vec2(0.0, -70.4), vec2(11.4, 0.58), 0.55);
            ui = mix(ui, vec3(0.82), smoothstep(0.24, -0.24, navBar) * 0.35);
        } else if (u_state < 1.5) {
            // ===== STATE 1: Connected — Sculptural Pixel wallpaper + Let Island + LetWidgets =====
            // Dim wallpaper slightly so LetWidgets & Let Island pop cleanly
            ui *= 0.58;

            // Top status bar
            float sbTime = sdRoundRect(p - vec2(-22.2, 67.2), vec2(4.0, 0.82), 0.68);
            float sbBatt = sdRoundRect(p - vec2(22.8, 67.2), vec2(3.4, 1.20), 0.55);
            ui = mix(ui, vec3(0.88, 0.90, 0.89), smoothstep(0.24, -0.24, min(sbTime, sbBatt)) * 0.78);

            // Let Island pill wrapped seamlessly around punch-hole selfie camera!
            float isl = sdRoundRect(p - vec2(0.0, 67.2), vec2(15.6, 3.35), 3.30);
            float islRim = abs(isl) - 0.28;
            ui = mix(ui, vec3(0.010, 0.011, 0.014), smoothstep(0.26, -0.26, isl));
            ui = mix(ui, accent * 0.85, smoothstep(0.26, -0.26, islRim) * 0.60);
            float artSq = sdRoundRect(p - vec2(-11.4, 67.2), vec2(1.75, 1.75), 0.75);
            ui = mix(ui, accent, smoothstep(0.24, -0.24, artSq));
            for (int i = 0; i < 3; i++) {
                float fi = float(i);
                float eh = 0.85 + 0.90 * abs(sin(u_time * 3.4 + fi * 1.45));
                float eq = sdRoundRect(p - vec2(9.2 + fi * 1.60, 67.2), vec2(0.42, eh), 0.35);
                ui = mix(ui, accent, smoothstep(0.20, -0.20, eq));
            }

            // LetWidgets 4.9 Scallop Analog Clock Widget
            vec2 cp = p - vec2(0.0, 33.5);
            float scallop = sdScallop(cp, 17.6);
            vec3 dialCol = mix(vec3(0.08, 0.11, 0.10), accent * 0.42, 0.78);
            ui = mix(ui, dialCol, smoothstep(0.32, -0.32, scallop) * 0.92);
            float dotT = length(cp - vec2(0.0, 12.2)) - 0.82;
            float dotB = length(cp - vec2(0.0, -12.2)) - 0.82;
            float dotL = length(cp - vec2(-12.2, 0.0)) - 0.82;
            float dotR = length(cp - vec2(12.2, 0.0)) - 0.82;
            ui = mix(ui, accent * 0.8, smoothstep(0.25, -0.25, min(min(dotT, dotB), min(dotL, dotR))) * 0.65);
            float hHand = sdSeg(cp, vec2(0.0), vec2(-6.4, 4.6)) - 1.52;
            float mHand = sdSeg(cp, vec2(0.0), vec2(8.8, 6.2)) - 1.08;
            float sDot  = length(cp - vec2(10.3 * cos(-u_time * 0.4), 10.3 * sin(-u_time * 0.4))) - 1.38;
            float pivot = length(cp) - 1.80;
            ui = mix(ui, mix(accent, vec3(1.0), 0.65), smoothstep(0.28, -0.28, hHand));
            ui = mix(ui, vec3(0.97, 0.99, 0.97), smoothstep(0.28, -0.28, mHand));
            ui = mix(ui, accent, smoothstep(0.28, -0.28, min(sDot, pivot)));

            // LetWidgets GitHub Contribution Card
            vec2 gp = p - vec2(0.0, -5.5);
            float card = sdRoundRect(gp, vec2(27.2, 13.4), 5.6);
            ui = mix(ui, vec3(0.05, 0.07, 0.06), smoothstep(0.3, -0.3, card) * 0.88);
            vec2 cell = (gp - vec2(-22.0, -7.2)) / 4.4;
            if (cell.x >= 0.0 && cell.x < 11.0 && cell.y >= 0.0 && cell.y < 4.0) {
                vec2 idx = floor(cell);
                vec2 f = fract(cell) - 0.5;
                float sq = sdRoundRect(f, vec2(0.35), 0.12);
                float hval = fract(sin(dot(idx, vec2(12.9898, 78.233))) * 43758.5453);
                float level = smoothstep(0.22, 0.95, hval);
                vec3 sqCol = mix(vec3(0.12, 0.15, 0.14), accent * 1.12, 0.24 + 0.76 * level);
                ui = mix(ui, sqCol, smoothstep(0.06, -0.06, sq));
            }

            // Pixel Search Bar + 4 clean dock icons + gesture bar
            float search = sdRoundRect(p - vec2(0.0, -49.0), vec2(26.2, 4.1), 4.0);
            ui = mix(ui, vec3(0.09, 0.11, 0.10), smoothstep(0.3, -0.3, search) * 0.88);
            float searchDot = length(p - vec2(-20.8, -49.0)) - 1.55;
            ui = mix(ui, accent, smoothstep(0.25, -0.25, searchDot) * 0.9);
            for (int i = 0; i < 4; i++) {
                float ix = -17.7 + float(i) * 11.8;
                float ico = length(p - vec2(ix, -60.5)) - 3.85;
                vec3 icoCol = (i == 0 || i == 3) ? accent * 0.52 : vec3(0.16, 0.19, 0.18);
                ui = mix(ui, icoCol, smoothstep(0.3, -0.3, ico) * 0.92);
            }
            float navBar = sdRoundRect(p - vec2(0.0, -70.4), vec2(11.4, 0.58), 0.55);
            ui = mix(ui, vec3(0.86), smoothstep(0.24, -0.24, navBar) * 0.65);
        } else if (u_state < 2.5) {
            // ===== STATE 2: Waiting for Confirmation on Pixel Screen =====
            ui *= 0.35;
            float pulse = 0.55 + 0.45 * sin(u_time * 4.0);
            float dlg = sdRoundRect(p - vec2(0.0, -2.0), vec2(26.5, 22.0), 6.4);
            float dlgRim = abs(dlg) - 0.55;
            ui = mix(ui, vec3(0.08, 0.10, 0.09), smoothstep(0.3, -0.3, dlg));
            ui = mix(ui, accent, smoothstep(0.3, -0.3, dlgRim) * (0.52 + 0.48 * pulse));
            float badge = length(p - vec2(0.0, 10.0)) - 5.2;
            ui = mix(ui, accent * 0.28, smoothstep(0.3, -0.3, badge));
            float markBar = sdRoundRect(p - vec2(0.0, 11.2), vec2(0.75, 2.2), 0.7);
            float markDot = length(p - vec2(0.0, 7.2)) - 0.85;
            ui = mix(ui, accent, smoothstep(0.25, -0.25, min(markBar, markDot)));
            float l1 = sdRoundRect(p - vec2(0.0, -1.0), vec2(16.0, 1.15), 1.0);
            float l2 = sdRoundRect(p - vec2(0.0, -5.2), vec2(12.0, 0.95), 0.9);
            ui = mix(ui, vec3(0.84), smoothstep(0.3, -0.3, l1) * 0.85);
            ui = mix(ui, vec3(0.56), smoothstep(0.3, -0.3, l2) * 0.75);
            float bCancel = sdRoundRect(p - vec2(-11.0, -15.5), vec2(9.2, 3.3), 3.2);
            float bAllow  = sdRoundRect(p - vec2(11.0, -15.5), vec2(9.2, 3.3), 3.2);
            ui = mix(ui, vec3(0.16, 0.19, 0.17), smoothstep(0.3, -0.3, bCancel));
            ui = mix(ui, accent * (0.85 + 0.15 * pulse), smoothstep(0.3, -0.3, bAllow));
        } else if (u_state < 3.5) {
            // ===== STATE 3: Building / Installing Progress Ring =====
            ui *= 0.28;
            float wave = fract(u_time * 0.65);
            float scanY = mix(-72.0, 55.0, wave);
            float scan = exp(-0.008 * (p.y - scanY) * (p.y - scanY)) * (1.0 - wave);
            ui += accent * (0.20 * scan);
            vec2 rp = p - vec2(0.0, 4.0);
            float ring = abs(length(rp) - 16.5) - 2.1;
            ui = mix(ui, accent * 0.24, smoothstep(0.35, -0.35, ring));
            float ang = mod(atan(rp.x, rp.y), 6.2831853);
            float prog = clamp(u_progress, 0.06, 1.0);
            float filled = smoothstep(0.04, -0.04, ang - prog * 6.2831853);
            ui = mix(ui, accent, smoothstep(0.35, -0.35, ring) * filled);
            float bob = sin(u_time * 4.5) * 1.4;
            vec2 ap = rp - vec2(0.0, bob);
            float stem = sdSeg(ap, vec2(0.0, 6.2), vec2(0.0, -5.2)) - 1.15;
            float tipL = sdSeg(ap, vec2(-4.8, -0.8), vec2(0.0, -5.6)) - 1.15;
            float tipR = sdSeg(ap, vec2(4.8, -0.8), vec2(0.0, -5.6)) - 1.15;
            ui = mix(ui, mix(accent, vec3(1.0), 0.45), smoothstep(0.3, -0.3, min(stem, min(tipL, tipR))));
        } else {
            // ===== STATE 4: Update Complete =====
            ui *= 0.30;
            vec2 rp = p - vec2(0.0, 4.0);
            float disc = length(rp) - 18.0;
            float ring = abs(length(rp) - 18.0) - 1.6;
            ui = mix(ui, accent * 0.24, smoothstep(0.35, -0.35, disc));
            ui = mix(ui, accent, smoothstep(0.35, -0.35, ring));
            float chk1 = sdSeg(rp, vec2(-7.2, -0.2), vec2(-1.8, -5.8)) - 1.6;
            float chk2 = sdSeg(rp, vec2(-1.8, -5.8), vec2(8.0, 5.4)) - 1.6;
            ui = mix(ui, mix(accent, vec3(1.0), 0.55), smoothstep(0.3, -0.3, min(chk1, chk2)));
        }

        // Reference-matched centered punch-hole selfie camera (diameter ~4.6mm at y=+67.2)
        vec2 camP = p - vec2(0.0, 67.2);
        float camR = length(camP);
        if (camR < 2.60) {
            vec3 camCol = vec3(0.008, 0.010, 0.014);
            float inner = abs(camR - 1.35) - 0.22;
            camCol = mix(camCol, vec3(0.06, 0.07, 0.09), smoothstep(0.20, -0.20, inner));
            float glint = exp(-2.2 * dot(camP - vec2(-0.55, 0.55), camP - vec2(-0.55, 0.55)));
            camCol += vec3(0.32, 0.52, 0.80) * 0.48 * glint;
            ui = mix(ui, camCol, smoothstep(2.42, 2.15, camR));
        }

        col = mix(col, ui, inside);
    }

    float fresnel = pow(1.0 - clamp(dot(-incident, nView), 0.0, 1.0), 3.8);
    vec3 envRef = studioEnv(reflView);
    col += envRef * (0.055 + 0.22 * fresnel) + vec3(0.92, 0.95, 1.0) * (0.08 * gloss);
    return col;
}

vec4 tracePixel(vec2 pixel) {
    vec2 pos = (pixel - view.xy * 0.5) / min(view.x, view.y);
    vec2 uv = pos * 2.12 / zoom;

    const float camDist = 7.6;
    vec3 eye = vec3(0.0, 0.0, camDist);
    vec3 incident = normalize(vec3(uv, -camDist));
    vec3 ray = incident;
    eye.yz = rot2(-view.w) * eye.yz;
    ray.yz = rot2(-view.w) * ray.yz;
    eye.zx = rot2(view.z) * eye.zx;
    ray.zx = rot2(view.z) * ray.zx;

    int maxSteps = u_quality > 0.5 ? 140 : 88;
    float eps = u_quality > 0.5 ? 0.00042 : 0.00075;
    float t = camDist - 1.55;
    vec2 hit = vec2(1.0, 0.0);
    vec3 p = eye;
    for (int i = 0; i < 140; i++) {
        if (i >= maxSteps) break;
        p = eye + ray * t;
        hit = model(p);
        if (hit.x < eps || t > camDist + 1.55) break;
        t += hit.x;
    }
    if (hit.x >= eps || t > camDist + 1.55) return vec4(0.0);

    vec3 nWorld = calcNormal(p);
    float ao = calcAO(p, nWorld);

    vec3 nView = nWorld;
    nView.zx = rot2(-view.z) * nView.zx;
    nView.yz = rot2(view.w) * nView.yz;

    vec3 reflView = reflect(incident, nView);
    vec3 env = studioEnv(reflView);
    float ndv = clamp(dot(-incident, nView), 0.0, 1.0);
    float fresnel = pow(1.0 - ndv, 3.6);
    float rim = pow(1.0 - clamp(nView.z, 0.0, 1.0), 3.0);

    vec3 keyView = normalize(vec3(-0.48, 0.74, 0.48));
    vec3 keyWorld = keyView;
    keyWorld.yz = rot2(-view.w) * keyWorld.yz;
    keyWorld.zx = rot2(view.z) * keyWorld.zx;

    float sh = 1.0;
    if (u_quality > 0.5 && (hit.y == M_BACK || hit.y == M_FRAME || hit.y == M_CAM_METAL)) {
        sh = softShadow(p + nWorld * 0.004, keyWorld, 0.008, 0.36, 10.0);
    }

    float diff = clamp(dot(nView, keyView), 0.0, 1.0);
    float keyLight = 0.48 + 0.46 * diff * sh + 0.16 * max(0.0, nView.y);
    float spec1 = pow(max(0.0, dot(reflView, normalize(vec3(-0.58, 0.84, 0.52)))), 24.0) * sh;
    float spec2 = pow(max(0.0, dot(reflView, normalize(vec3(0.88, 0.24, -0.45)))), 32.0);
    float softSpec = pow(max(0.0, dot(reflView, normalize(vec3(-0.54, 0.76, 0.54)))), 6.0) * sh;
    float gloss = spec1 + 0.72 * spec2;

    float grain = fract(52.982 * fract(dot(pixel, vec2(0.06711, 0.00584)))) - 0.5;
    vec3 pMM = p / mm;
    vec3 backCol, railCol, barCol, antCol;
    finishPalette(u_finish, backCol, railCol, barCol, antCol);

    vec3 col;
    float id = hit.y;

    if (id == M_FRONT && pMM.z > HALF_T - 0.9) {
        col = renderScreen(pMM.xy, nView, incident, reflView, gloss, backCol);
    } else if (id == M_BACK) {
        // Silky matte frosted Gorilla Glass back with subtle vertical studio lighting gradient (as in reference!)
        float vGrad = 0.82 + 0.28 * smoothstep(-76.0, 76.0, pMM.y);
        vec3 matte = backCol * vGrad * (0.58 + 0.54 * keyLight + 0.018 * grain);
        matte += mix(backCol, env, 0.50) * (0.10 * softSpec + 0.20 * fresnel);

        // Centered mirror-polished Google 'G' (bright studio top reflection, deep dark lower reflection — exact reference look!)
        vec2 gUV = vec2(-pMM.x, pMM.y);
        float gD = sdGoogleG(gUV);
        float gMask = smoothstep(0.24, -0.24, gD);
        float gGrad = smoothstep(-7.5, 8.5, gUV.y - 0.35 * gUV.x);
        vec3 gDark = u_finish < 0.5 ? vec3(0.045, 0.050, 0.058) : railCol * 0.45;
        vec3 gBright = u_finish < 0.5 ? vec3(0.62, 0.65, 0.69) : mix(railCol * 1.15, vec3(0.98), 0.38);
        vec3 gCol = mix(gDark, gBright, pow(gGrad, 1.15)) + env * 0.45 + vec3(0.55) * gloss;
        col = mix(matte, gCol, gMask * 0.94);
    } else if (id == M_FRAME || id == M_CAM_RIM || id == M_BUTTON) {
        // Mirror-polished machined aluminum/titanium frame, camera bar edge chamfer & side buttons
        vec3 metalBase = railCol * (0.40 + 0.42 * keyLight + 0.012 * grain);
        vec3 metalRefl = mix(railCol, vec3(1.0), 0.48) * env * 0.95;
        vec3 hi = mix(railCol, vec3(1.0), 0.90);
        col = metalBase + metalRefl + hi * (0.82 * gloss + 0.38 * fresnel);
        if (id == M_CAM_RIM) col = mix(col, vec3(0.88, 0.90, 0.93), 0.22);
        if (id == M_BUTTON) col *= 1.06;
    } else if (id == M_CAM_METAL) {
        // Satin-blasted machined aluminum Camera Bar surface (slightly lighter & silky vs back glass, like reference!)
        float barSheen = 0.88 + 0.20 * smoothstep(-32.0, 32.0, -pMM.x);
        col = barCol * barSheen * (0.56 + 0.52 * keyLight + 0.022 * grain);
        col += mix(barCol, env, 0.58) * (0.28 + 0.32 * fresnel) + vec3(0.75) * (0.42 * gloss);
    } else if (id == M_ANTENNA) {
        col = antCol * (0.62 + 0.48 * keyLight) + vec3(0.10) * rim;
    } else if (id == M_GASKET) {
        col = vec3(0.022, 0.024, 0.028) * (0.7 + 0.4 * keyLight);
    } else if (id == M_VISOR) {
        vec2 bp = pMM.xy - vec2(0.0, BAR_Y);
        col = renderCameraVisor(bp, ray, nWorld, env, fresnel, gloss);
    } else if (id == M_FLASH) {
        vec2 fp = (pMM.xy - vec2(0.0, BAR_Y)) - vec2(-25.3, 3.85);
        float fr = length(fp);
        float rings = 0.90 + 0.10 * sin(fr * 11.5);
        vec3 ledTint = mix(vec3(0.98, 0.95, 0.88), vec3(0.99, 0.87, 0.68), smoothstep(-0.8, 0.8, fp.y));
        col = ledTint * rings * (0.68 + 0.36 * keyLight) + env * 0.18 + vec3(0.55) * gloss;
        if (fr > 1.85) col = mix(col, railCol * 0.45, smoothstep(1.85, 2.18, fr));
    } else if (id == M_SENSOR) {
        vec2 sp = (pMM.xy - vec2(0.0, BAR_Y)) - vec2(-25.3, -3.85);
        float sr = length(sp);
        vec3 irCore = vec3(0.05, 0.022, 0.050) + vec3(0.20, 0.07, 0.17) * exp(-2.2 * dot(sp - vec2(-0.35, 0.35), sp - vec2(-0.35, 0.35)));
        col = mix(irCore, vec3(0.22, 0.24, 0.28), smoothstep(0.90, 1.45, sr));
        col += env * 0.22 + vec3(0.58, 0.62, 0.72) * (0.42 * gloss);
    } else if (id == M_PORT || id == M_SPEAKER) {
        col = vec3(0.015, 0.017, 0.021);
        if (id == M_PORT && u_state >= 2.5 && u_state < 3.5) {
            col += accent * (0.38 + 0.36 * sin(u_time * 5.0));
        }
    } else if (id == M_TONGUE) {
        col = mix(vec3(0.36, 0.38, 0.42), accent, 0.20) * (0.65 + 0.40 * keyLight) + env * 0.20;
    } else if (id == M_GOLD_PIN) {
        col = vec3(0.92, 0.70, 0.32) * (0.62 + 0.48 * keyLight) + env * 0.35;
    } else {
        col = railCol * (0.55 + 0.45 * keyLight) + env * 0.35;
    }

    return vec4(col * ao, 1.0);
}

void main() {
    if (u_quality > 0.5) {
        // 4x rotated-grid supersampling (RGSS) for crisp studio cached frames
        vec4 s0 = tracePixel(gl_FragCoord.xy + vec2(-0.375,  0.125));
        vec4 s1 = tracePixel(gl_FragCoord.xy + vec2( 0.125,  0.375));
        vec4 s2 = tracePixel(gl_FragCoord.xy + vec2( 0.375, -0.125));
        vec4 s3 = tracePixel(gl_FragCoord.xy + vec2(-0.125, -0.375));
        color = (s0 + s1 + s2 + s3) * 0.25;
    } else {
        color = tracePixel(gl_FragCoord.xy);
    }
}
