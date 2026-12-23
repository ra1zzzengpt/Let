// Dual-channel DDR4 DIMM memory kit with sculpted anodized heatspreaders.
// X = length, Y = height, Z = thickness (paired staggered modules).
const float crop = .5, offsetY = 0.;
const float SPREADER = 1., DIFFUSER = 2., PCB = 3., GOLD = 4., TRIM = 5., CHIP = 6.;

float box3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.) + length(max(d, 0.)) - r;
}

void addStick(inout vec2 hit, vec3 p) {
    // 1. Multi-faceted anodized aluminum heatspreader shell.
    float shell = box3(p - vec3(0., .03, 0.), vec3(.865, .212, .044), .015);
    // Clean stepped angular bevel notches along the upper crown.
    float cutTop = box3(vec3(abs(p.x) - .34, p.y - .244, p.z), vec3(.078, .034, .062), .010);
    float cutOuter = box3(vec3(abs(p.x) - .76, p.y - .235, p.z), vec3(.062, .028, .062), .010);
    shell = max(shell, -min(cutTop, cutOuter));
    // Sculpted horizontal embossed grooves & diagonal side facets.
    float groove1 = box3(vec3(p.x, p.y - .038, abs(p.z) - .044), vec3(.69, .014, .010), .004);
    float groove2 = box3(vec3(abs(p.x) - .46, p.y - .132, abs(p.z) - .044), vec3(.14, .010, .009), .003);
    shell = max(shell, -min(groove1, groove2));
    // Side mounting cutouts in the spreader flanks matching PCB retention notches.
    float sideNotch = box3(vec3(abs(p.x) - .865, p.y + .06, p.z), vec3(.024, .028, .052), .006);
    shell = max(shell, -sideNotch);
    add(hit, shell, SPREADER);

    // Brushed metallic emblem plate + sculpted side wing ribs.
    add(hit, box3(vec3(p.x, p.y - .10, abs(p.z) - .042), vec3(.19, .036, .007), .004), TRIM);
    add(hit, box3(vec3(abs(p.x) - .59, p.y - .085, abs(p.z) - .041), vec3(.095, .052, .007), .004), TRIM);

    // 2. Top diffuser lightbar with subtle chamfered end caps.
    float bar = box3(p - vec3(0., .248, 0.), vec3(.822, .019, .027), .010);
    add(hit, bar, DIFFUSER);
    add(hit, box3(vec3(abs(p.x) - .822, p.y - .248, p.z), vec3(.022, .020, .030), .006), SPREADER);

    // 3. Internal DRAM IC silicon packages visible from the side seam edge.
    float chipRow = max(box3(p - vec3(0., -.08, 0.), vec3(.78, .07, .026), .004),
                        abs(mod(p.x + .09, .18) - .09) - .072);
    add(hit, chipRow, CHIP);

    // 4. Exposed bottom PCB with authentic DDR4 slightly curved lower profile & key notch.
    float arch = .012 * (1. - min(1., p.x * p.x / .68));
    float pcb = box3(p + vec3(0., .192 + arch, 0.), vec3(.832, .058, .015), .006);
    float notch = box3(p + vec3(-.042, .240, 0.), vec3(.022, .038, .032), .004);
    float endNotch = box3(vec3(abs(p.x) - .832, p.y + .155, p.z), vec3(.022, .022, .032), .005);
    pcb = max(pcb, -min(notch, endNotch));
    add(hit, pcb, PCB);

    // 5. Fine-pitch 288-pin gold contact fingers along the bottom edge.
    float pins = max(pcb, abs(p.y + .216 + arch) - .030);
    add(hit, max(pins, abs(p.z) - .0175), GOLD);
}

vec2 model(vec3 p) {
    vec2 hit = vec2(1e4, SPREADER);
    addStick(hit, p - vec3(-.022, .072, .148));
    addStick(hit, p - vec3(.022, -.072, -.148));
    hit.x *= .86;
    return hit;
}

void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    // 1 = heatspreader, 2 = top diffuser, 3 = gold edge connector.
    bool highlighted = (feature == 1. && (id == SPREADER || id == TRIM))
                    || (feature == 2. && id == DIFFUSER)
                    || (feature == 3. && id == GOLD);
    if (highlighted) {
        base = mix(accent, vec3(1.), .32) * (.56 + .56 * light);
        shine = .45 * gloss + .68 * rim;
        return;
    }

    if (id == SPREADER) {
        float brush = fract(sin(p.x * 230.) * 43758.5453) - .5;
        base = vec3(.135, .142, .160) * (.44 + .80 * light + .05 * brush + .04 * grain);
        shine = .44 * gloss + .48 * rim;
    } else if (id == TRIM) {
        float bevel = smoothstep(.01, .0, abs(fract(p.x * 16.) - .5));
        base = vec3(.36, .38, .42) * (.46 + .78 * light + .08 * bevel);
        shine = .72 * gloss + .52 * rim;
    } else if (id == DIFFUSER) {
        // Subtle segmented lightbar glow across the length of the module.
        float seg = .85 + .15 * cos(p.x * 11.);
        base = mix(accent, vec3(1.), .30) * seg * (.84 + .36 * light);
        shine = .52 * gloss + .68 * rim;
    } else if (id == CHIP) {
        base = vec3(.055, .058, .064) * (.44 + .72 * light);
        shine = .20 * gloss + .22 * rim;
    } else if (id == PCB) {
        base = vec3(.050, .095, .080) * (.48 + .74 * light + .05 * grain);
        shine = .20 * gloss + .24 * rim;
    } else if (id == GOLD) {
        float pads = smoothstep(.16, .38, abs(fract(p.x * 54.) - .5));
        base = mix(vec3(.08, .12, .10), vec3(.95, .76, .28), pads) * (.48 + .74 * light);
        shine = .78 * gloss + .46 * rim;
    }
}
