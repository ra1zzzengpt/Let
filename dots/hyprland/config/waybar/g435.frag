// G435: Y up, Z forward. Positive X is the wearer’s left.
const float crop = .44, offsetY = .023;
const float SHELL = 0., CLOTH = 1., RUBBER = 2., CABLE = 3., RAIL = 4., MESH = 5., RIM = 6.;

// Circular crown, cut above its equator so the shoulders flare outwards.
const float BAND_RADIUS = .911, BAND_Y = -.035, JOINT_Y = .262;
const float JOINT_X = sqrt(BAND_RADIUS * BAND_RADIUS - (JOINT_Y - BAND_Y) * (JOINT_Y - BAND_Y));

vec3 cupSpace(vec3 p) {
    vec3 q = vec3(abs(p.x) - .657, p.y + .376, p.z);
    q.xy = turn(.402) * q.xy;
    // Keep ports, seams and the rocker on the same tapered shell as the pad.
    q /= vec3(1.17, 1.035, 1.01 + .075 * smoothstep(-.36, .12, q.y));
    return q;
}

// A fillet around the extrusion of a signed 2D profile.
float bevel(float profile, float depth, float r) {
    vec2 d = vec2(profile, depth) + r;
    return min(max(d.x, d.y), 0.) + length(max(d, 0.)) - r;
}

// Only the left cup carries the microphone housing and controls.
void leftCup(inout vec2 hit, vec3 q) {
    // The short raised nose follows the rounded lower front corner. Its
    // slotted end is angled downwards, not flush with the side of the cup.
    vec3 nose = q - vec3(.032, -.300, .338);
    nose.yz = turn(-.345) * nose.yz;
    float flare = clamp(.028 - nose.z, 0., .076);
    float hood = rounded(nose.xy, vec2(.065, .080) + vec2(.20, .39) * flare, .042);
    float lip = bevel(hood, abs(nose.z + .034) - .068, .024);
    // Blend the root into the housing, preserving a flat face for the slot.
    const float fillet = .046;
    float blend = max(fillet - abs(hit.x - lip), 0.);
    if (lip < hit.x) hit.y = SHELL;
    hit.x = min(hit.x, lip) - blend * blend / (4. * fillet);
    float vent = rounded(nose.xy, vec2(.014, .054), .014);
    hit.x = max(hit.x, min(nose.z - .016, -vent));
    add(hit, max(vent, abs(nose.z - .019) - .002), RUBBER);

    // Rear edge, top to bottom: status lens, power, volume rocker and mute.
    vec2 strip = q.xy - vec2(.021, 0.);
    float power = rounded(strip - vec2(0., .15), vec2(.033, .061), .031);
    float rocker = rounded(strip - vec2(0., -.061), vec2(.033, .109), .030);
    float mute = rounded(strip - vec2(0., -.245), vec2(.033, .039), .029);
    float keys = min(power, min(rocker, mute));
    float back = -q.z + .014 * smoothstep(.18, .30, abs(q.y));
    add(hit, bevel(keys - .007, abs(back - .351) - .016, .009), RUBBER);
    add(hit, bevel(keys, abs(back - .362) - .019, .011), RAIL);
    add(hit, length(vec3(strip - vec2(0., .251), back - .362)) - .012, CABLE);
    add(hit, max(rounded(strip - vec2(0., -.061), vec2(.029, .008), .006),
                 abs(back - .381) - .006), RUBBER);
}

vec2 model(vec3 p) {
    bool left = p.x > 0.;
    vec3 q = cupSpace(p);
    p.x = abs(p.x);
    // Wrapped fabric band with a thin inner lip.
    float arc = length(p.xy - vec2(0., BAND_Y)) - BAND_RADIUS;
    float band = rounded(vec2(arc, p.z), vec2(.044, .218), .023);
    vec2 hit = vec2(max(band, JOINT_Y - p.y), CLOTH);
    add(hit, max(rounded(vec2(arc + .043, p.z), vec2(.008, .195), .007), JOINT_Y + .01 - p.y), RUBBER);

    float h = clamp(JOINT_Y - p.y, 0., .32);
    // Centre the cable where it enters the fabric wrap and the cup.
    float radius = .047 * smoothstep(0., .032, h) * (1. - smoothstep(.213, .278, h));
    vec2 wire = vec2(p.x - JOINT_X, p.z) - radius * vec2(cos(h * 60.), sin(h * 60.));
    float coil = max(length(wire) - .018, abs(p.y - JOINT_Y + .16) - .17);
    add(hit, max(coil * .29, length(vec2(p.x - JOINT_X, p.z)) - .066), CABLE);

    // The pads and housings share a rounded oblong profile with flatter
    // sides than an ellipse. Negative X in cup space faces the ear.
    float edge = rounded(q.yz, vec2(.505, .36), .294);
    float opening = length(q.yz * vec2(.565, 1.)) - .161;
    add(hit, bevel(max(edge, -opening), abs(q.x + .151) - .117, .086), CLOTH);
    add(hit, bevel(edge + .055, abs(q.x + .047) - .020, .014), MESH);
    add(hit, bevel(edge, abs(q.x - .007) - .043, .020), RIM);
    add(hit, bevel(edge + .005, abs(q.x + .031) - .010, .008), RUBBER);

    // Slightly crowned outer plates taper away from the glossy slider seat.
    float crown = .196 - .32 * q.y * q.y;
    float face = q.x - crown + .43 * q.z * q.z;
    float seat = abs(q.z) - .068 - .19 * smoothstep(.011, .34, q.y);
    add(hit, bevel(edge + .012, max(face + .018, .029 - q.x), .052), RAIL);
    float plate = bevel(max(edge + .012, -seat), max(face, .043 - q.x), .036);
    add(hit, plate, SHELL);

    // A continuous curved spine splits into two flat arms at the top.
    float fork = smoothstep(.30, .62, q.y);
    float x = mix(q.x - crown - .012, p.x - JOINT_X - .37 * h, smoothstep(.33, .50, q.y));
    float width = .052 + .022 * smoothstep(.15, .37, q.y) - .034 * fork;
    float branch = abs(abs(q.z) - .16 * fork) - width;
    float stem = bevel(branch, -.493 - q.y, .042);
    float yoke = bevel(max(stem, p.y - JOINT_Y - .002), abs(x) - .036, .015);
    add(hit, yoke * .72, RAIL);
    vec2 dots = vec2(q.y - .266, q.z);
    dots.x -= clamp(round(dots.x / .026), -1., 1.) * .026;
    add(hit, length(vec3(x - .036, dots)) - .009, RUBBER);
    if (!left) add(hit, length(vec3(x - .036, q.y - .266, q.z - .026)) - .009, RUBBER);
    if (left) leftCup(hit, q);
    return hit;
}

// Vertical G435 imprint on the front plate. Rows run from bottom to top.
float imprint(vec2 yz) {
    vec2 cell = (yz - vec2(-.237, .089)) / .008;
    if (cell.x < 0. || cell.x >= 24. || cell.y < 0. || cell.y >= 7.) return 0.;
    const int rows[7] = int[7](0x3cf20e, 0x410211, 0x4107d1, 0x3ce25d,
                               0x50281, 0x50311, 0x7cf20e);
    int bits = rows[int(cell.y)];
    return float((bits >> int(cell.x)) & 1);
}

void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    if (id == SHELL && p.x > 0.) {
        vec3 q = cupSpace(p);
        float slit = rounded(q.yz - vec2(-.322, .116), vec2(.054, .011), .011);
        float mask = max(1. - smoothstep(-.003, .003, slit), .76 * imprint(q.yz));
        base *= 1. - .94 * mask;
        shine *= 1. - .87 * mask;
    } else if (id == CLOTH) {
        float fabric = p.y > JOINT_Y - .01 ? .71 : .32;
        base *= fabric * (1. + .24 * grain);
        shine = .26 * gloss + .26 * rim + .025 * grain;
    } else if (id == MESH) {
        vec2 grid = cupSpace(p).yz / .037;
        grid.x += .5 * mod(floor(grid.y), 2.);
        float perforation = smoothstep(.20, .36, length(fract(grid) - .5));
        base *= .04 + .23 * perforation;
        shine *= .25 * perforation;
    } else if (id == RUBBER) {
        base *= .11 + .045 * grain;
        shine *= .28;
    } else if (id == CABLE) {
        base = mix(accent, vec3(1.), .35) * (.88 + .38 * light);
    } else if (id == RIM) {
        base *= .75;
        shine *= .62;
    } else if (id == RAIL) {
        base *= .23;
    }
}
