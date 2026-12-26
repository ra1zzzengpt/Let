// Kingston FURY Beast DDR4 pair. Dimensions in mm from the KF432C16BB/16 drawing:
// 133.35 x 34 x 7.2 including the stamped black aluminium heat spreaders.
const float crop = .5, offsetY = 0.;
const float SPREADER = 1., FINS = 2., PCB = 3., GOLD = 4., RELIEF = 5., CHIP = 6.;
const float mm = .013;
const vec3 stagger = vec3(-.018, -.137, .155);

float box3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.) + length(max(d, 0.)) - r;
}

// Coordinates from the lower left of the face. Mirror the stamp, not the PCB key.
vec2 face(vec3 p) {
    return vec2(66.675 + (p.z < 0. ? -p.x : p.x), p.y + 17.);
}

void addStick(inout vec2 hit, vec3 p) {
    float bound = box3(p, vec3(66.675, 17., 3.6), 0.);
    if (bound > hit.x) return;
    if (bound > 3.) {
        add(hit, bound, SPREADER);
        return;
    }
    vec2 f = face(p);
    float x = f.x, y = f.y, z = abs(p.z);

    // DDR4: shallow ramps at the ends of the contact edge, offset key and two
    // latch recesses per end. Eight packages sit between the card and front plate.
    float edge = .65 * clamp((abs(p.x) - 24.) / 10., 0., 1.);
    float pcb = box3(vec3(p.x, y - 15.625, p.z), vec3(66.675, 15.625, .68), .22);
    float key = rounded(vec2(p.x + 5.6, y - 1.), vec2(.78, 2.8), .74);
    float latch = rounded(vec2(abs(p.x) - 66.675, abs(y - 12.8) - 3.3), vec2(2.1, 1.5), .58);
    pcb = max(max(pcb, edge - y), -min(key, latch));
    add(hit, pcb, PCB);
    // Two banks of 67 and 77 contacts per face, at 0.85 mm pitch.
    float banks = min(abs(p.x + 35.275) - 28.475, abs(p.x - 31.025) - 32.725);
    float fingers = max(max(pcb - .12, banks), max(y - 3.1, edge + .16 - y));
    add(hit, fingers, GOLD);
    float chip = abs(p.x) - 25.;
    chip -= 10.5 * clamp(round(chip / 10.5), 0., 3.);
    add(hit, box3(vec3(chip, y - 12.8, p.z - 1.55), vec3(4.65, 6.6, .94), .24), CHIP);

    // Folded side plates with six recessed, angled vents under the lettering.
    float plate = box3(vec3(p.x, y - 18.4, z - 2.37), vec3(63.25, 12.84, .77), .36);
    float bevel = .64 * (x + 1.20 * y);
    float rib = max(abs(bevel - 65.85) - .53, y - 24.35);
    float groove = max(abs(bevel - 64.4) - .34, y - 23.35);
    float slots = x - 96.8;
    slots -= 4.68 * clamp(round(slots / 4.68), 0., 5.);
    float vent = rounded(turn(.69) * vec2(slots, y - 14.05), vec2(2.05, .53), .52);
    plate = max(plate, -max(min(vent, groove), 2.48 - z));
    add(hit, plate, SPREADER);

    // Raised BEAST field, three diagonal teeth along the skirt and a lower lip.
    float field = max(10.55 - y, min(25.85 - y, 67.15 - bevel));
    field = max(field, min(x - 112., y - 27.05));
    float tooth = bevel - 73.4;
    tooth -= 6.96 * clamp(round(tooth / 6.96), 0., 2.);
    float skirt = max(abs(tooth) - 2., y - 9.1);
    float lip = max(max(9. - x, bevel - 60.25), y - 7.55);
    float stamp = min(min(field, rib), min(skirt, lip));
    stamp = max(stamp, max(-vent, 2.85 - z));
    add(hit, max(stamp, max(plate - .46, z - 3.6)), RELIEF);

    // Four swept fins, a sloping central spine and the short right-hand cap.
    float u = x + .70 * (y - 34.);
    float fin = u - 11.;
    fin -= 6.16 * clamp(round(fin / 6.16), 0., 3.);
    float crown = max(max(4.8 - x, u - 35.8), abs(y - 32.) - 2.);
    crown = max(crown, min(abs(fin) - 1.27, y - 33.12));
    float spine = max(max(59.4 - u, u - 111.3), max(29.05 - y, y - 32.25 - .03 * (x - 60.)));
    float cap = max(abs(u - 119.4) - 7.55, abs(y - 31.5) - 2.5);
    float top = min(min(crown, spine), cap);
    float blades = max(abs(fin) - 1.26, abs(y - 31.2) - 2.8);
    top = min(max(top, z - 3.38), max(blades, z - 3.6));
    add(hit, max(top, .14 - z), FINS);
}

vec2 model(vec3 p) {
    vec2 hit = vec2(1e4, SPREADER);
    addStick(hit, (p - stagger) / mm);
    addStick(hit, (p + stagger) / mm);
    hit.x *= mm * .80;
    return hit;
}

// Silver FURY lettering. Shear the strokes together, then cut the pointed tails.
float fury(vec2 p) {
    p.x += .40 * p.y;
    float f = min(rounded(p - vec2(4.85, .98), vec2(4.85, .98), .32),
                  rounded(p - vec2(7.12, 4.05), vec2(2.56, .92), .25));
    f = min(f, max(abs(p.x - 5.42) - 1.22, max(.8 - p.y, p.y + .40 * p.x - 11.3)));
    f = max(f, p.y - p.x - .12);
    f = min(f, max(abs(p.x - 3.) - .6, max(abs(p.y - 6.35) - 3.32, p.x - p.y + .65)));
    float u = rounded(p - vec2(14., 3.15), vec2(3.78, 3.15), .52);
    u = max(u, -rounded(p - vec2(14., 1.5), vec2(1.69, 2.72), .28));
    float r = rounded(p - vec2(22.84, 2.63), vec2(4.32, 2.46), .53);
    r = max(r, -rounded(p - vec2(22.88, 2.65), vec2(2.19, .61), .18));
    r = min(r, rounded(p - vec2(19.57, 3.33), vec2(1.05, 3.33), .24));
    r = max(r, -rounded(p - vec2(21.38, 5.), vec2(.78, 1.98), .15));
    r = min(r, max(abs(.65 * p.x - .76 * p.y - 12.1) - .92, max(4. - p.y, p.x - 28.8)));
    float y = rounded(p - vec2(32.18, 2.55), vec2(4.18, 2.55), .42);
    y = max(y, -rounded(p - vec2(32.18, 1.05), vec2(2.03, 2.15), .28));
    y = min(y, max(abs(p.x - 31.6) - 1.2, max(4.8 - p.y, p.y - .65 * (p.x - 32.8) - 9.95)));
    y = min(y, rounded(p - vec2(33.84, 7.9), vec2(.64, 2.25), .32));
    return min(min(f, u), min(r, y));
}

// Compact lettering on the smaller badges, five rows packed per glyph.
float lettering(vec2 p, int count, float width) {
    const int glyphs[17] = int[17](
        0x5bad, 0x2492, 0x5f6d, 0x796f, 0x79cf, 0x7492, 0x7b6f, 0x5f6d, // KINGSTON
        0x6bae, 0x79a7, 0x2bed, 0x79cf, 0x7492,                         // BEAST
        0x6b6e, 0x6b6e, 0x6bad, 0x5bc9);                               // DDR4
    if (p.x < 0. || p.y < 0. || p.x >= float(count) || p.y >= 5.) return 0.;
    int start = count == 8 ? 0 : count == 5 ? 8 : 13;
    int col = int(fract(p.x) / width * 3.);
    if (col > 2) return 0.;
    return float((glyphs[start + int(p.x)] >> (14 - int(p.y) * 3 - col)) & 1);
}

float badges(vec2 f) {
    if (f.x < 55.) {
        float aa = clamp(.75 / (mm * zoom * min(view.x, view.y)), .06, .36);
        float logo = 1. - smoothstep(-aa, aa, fury(vec2(f.x - 17.4, 22.0 - f.y)));
        return max(logo, lettering(vec2(f.x - 17., 24.94 - f.y) / vec2(2.48, .37), 8, .54));
    }
    float dy = 22. - f.y;
    float beast = lettering(vec2((f.x - 96. + .30 * dy) / 4.38, dy / .71), 5, .88);
    return max(beast, lettering(vec2(f.x - 117., 31.45 - f.y) / vec2(2.42, .53), 4, .80));
}

void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    p = (p - sign(p.z) * stagger) / mm;
    if (id == PCB || id == CHIP) {
        base = vec3(.056, .060, .067) * (.5 + .75 * light);
        shine = .18 * gloss + .22 * rim;
        return;
    }
    if (id == GOLD) {
        float pitch = (63.75 - abs(p.x)) / .85;
        float pads = 1. - smoothstep(.25, .49, abs(fract(pitch) - .5));
        vec3 gold = feature == 3. ? mix(accent, vec3(1.), .4) : vec3(1., .73, .28);
        base = mix(vec3(.09), gold, pads) * (.62 + .75 * light);
        shine = .75 * gloss + .48 * rim;
        return;
    }
    float metal = id == FINS ? .275 : id == RELIEF ? .225 : .156;
    base = vec3(.94, .97, 1.) * metal * (.54 + .85 * light + .14 * grain);
    shine = .39 * gloss + .48 * rim;
    if (feature == (id == FINS ? 2. : 1.)) base = accent * (.26 + metal + .36 * light);
    if (abs(p.z) > 3.) {
        float ink = badges(face(p));
        base = mix(base, vec3(.89, .91, .94) * (.80 + .34 * light), ink);
        shine += ink * .38 * gloss;
    }
}
