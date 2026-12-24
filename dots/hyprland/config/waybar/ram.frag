// Dual-channel DDR4 DIMM performance memory kit — sculpted two-tone anodized aluminum heatspreaders.
// X = length, Y = height, Z = thickness (paired staggered modules).
const float crop = .5, offsetY = 0.;
const float SPREADER = 1., DIFFUSER = 2., PCB = 3., GOLD = 4., TRIM = 5., CHIP = 6., SMD = 7.;

float box3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.) + length(max(d, 0.)) - r;
}

void addStick(inout vec2 hit, vec3 p) {
    // 1. Multi-faceted brushed dark-aluminum heatspreader body.
    float shell = box3(p - vec3(0., .032, 0.), vec3(.868, .212, .044), .014);
    // Angular stepped crown notches framing the top light diffuser.
    float cutTop = box3(vec3(abs(p.x) - .33, p.y - .244, p.z), vec3(.076, .034, .064), .009);
    float cutOuter = box3(vec3(abs(p.x) - .76, p.y - .236, p.z), vec3(.062, .028, .064), .009);
    shell = max(shell, -min(cutTop, cutOuter));
    // Sculpted horizontal & angled geometric ventilation channels on both faces.
    float groove1 = box3(vec3(p.x, p.y - .032, abs(p.z) - .044), vec3(.70, .013, .010), .004);
    float groove2 = box3(vec3(abs(p.x) - .46, p.y - .132, abs(p.z) - .044), vec3(.145, .010, .009), .003);
    float diagSlot = box3(vec3(abs(p.x) - .23 + (p.y - .09) * .55, p.y - .09, abs(p.z) - .044), vec3(.012, .065, .010), .003);
    shell = max(shell, -min(min(groove1, groove2), diagSlot));
    // Side retention cutouts matching DIMM latches.
    float sideNotch = box3(vec3(abs(p.x) - .868, p.y + .062, p.z), vec3(.024, .028, .054), .006);
    shell = max(shell, -sideNotch);
    add(hit, shell, SPREADER);

    // 2. Contrasting machined gunmetal-silver armor wings & diamond-cut centerpiece badge.
    float centerPlate = box3(vec3(p.x, p.y - .098, abs(p.z) - .043), vec3(.185, .042, .008), .005);
    float sideWing = box3(vec3(abs(p.x) - .59, p.y - .085, abs(p.z) - .042), vec3(.115, .054, .008), .005);
    float lowerRail = box3(vec3(p.x, p.y + .065, abs(p.z) - .042), vec3(.72, .018, .007), .004);
    add(hit, min(centerPlate, min(sideWing, lowerRail)), TRIM);

    // 3. Frosted translucent top diffuser bar with precision metallic end-caps & light-guide slots.
    float bar = box3(p - vec3(0., .250, 0.), vec3(.822, .020, .028), .010);
    // Subtle translucent light-guide side peek windows below the top crown.
    float peek = box3(vec3(abs(p.x) - .33, p.y - .225, p.z), vec3(.062, .014, .036), .005);
    add(hit, min(bar, peek), DIFFUSER);
    add(hit, box3(vec3(abs(p.x) - .824, p.y - .250, p.z), vec3(.024, .022, .032), .006), TRIM);

    // 4. Internal BGA DRAM silicon ICs visible in the side seam between spreader plates.
    float chipRow = max(box3(p - vec3(0., -.08, 0.), vec3(.78, .068, .026), .004),
                        abs(mod(p.x + .09, .18) - .09) - .072);
    add(hit, chipRow, CHIP);

    // 5. Authentic DDR4 slightly arched bottom PCB + key notch + miniature SMD resistor bank.
    float arch = .012 * (1. - min(1., p.x * p.x / .68));
    float pcb = box3(p + vec3(0., .192 + arch, 0.), vec3(.834, .058, .015), .006);
    float notch = box3(p + vec3(-.042, .240, 0.), vec3(.022, .038, .032), .004);
    float endNotch = box3(vec3(abs(p.x) - .834, p.y + .155, p.z), vec3(.022, .022, .032), .005);
    pcb = max(pcb, -min(notch, endNotch));
    add(hit, pcb, PCB);

    // Tiny decoupling SMD resistors aligned along the exposed PCB above the gold fingers.
    if (abs(p.x) < .78 && p.y < -.13 && p.y > -.19) {
        float rx = mod(p.x + .045, .090) - .045;
        add(hit, box3(vec3(rx, p.y + .162 + arch, abs(p.z) - .017), vec3(.011, .007, .005), .0015), SMD);
    }

    // 6. Crisp 288-pin gleaming gold edge connector fingers.
    float pins = max(pcb - .0025, abs(p.y + .216 + arch) - .030);
    add(hit, max(pins, abs(p.z) - .0175), GOLD);
}

vec2 model(vec3 p) {
    vec2 hit = vec2(1e4, SPREADER);
    addStick(hit, p - vec3(-.022, .072, .148));
    addStick(hit, p - vec3(.022, -.072, -.148));
    hit.x *= .84;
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

    // Register the millwork to each staggered module, including the rear face.
    p -= sign(p.z) * vec3(-.022, .072, .148);
    if (id == SPREADER) {
        float brush = fract(sin(p.x * 240.) * 43758.5453) - .5;
        base = vec3(.175, .185, .208) * (.48 + .82 * light + .05 * brush + .035 * grain);
        shine = .52 * gloss + .52 * rim;
        vec2 vent = vec2(abs(p.x) - .34 + .45 * p.y, p.y - .046);
        vent.x -= .035 * clamp(round(vent.x / .035), -3., 3.);
        float slot = smoothstep(-.002, .002, rounded(vent, vec2(.008, .056), .007));
        base *= .16 + .84 * slot;
        shine *= slot;
    } else if (id == TRIM) {
        // Machined gunmetal-silver contrast accents catching studio highlights.
        float brush = fract(sin(p.x * 300.) * 43758.5453) - .5;
        base = vec3(.48, .50, .55) * (.50 + .80 * light + .05 * brush);
        shine = .80 * gloss + .58 * rim;
        // Inlaid opposing chevrons on the central plate.
        float v = abs(p.x) + .62 * abs(p.y - .098);
        float ink = 1. - smoothstep(.005, .009, abs(abs(v - .086) - .024));
        if (abs(p.y - .098) < .031) base = mix(base, accent * .4, ink);
    } else if (id == DIFFUSER) {
        // Frosted acrylic lightbar with smooth multi-zone internal diffusion.
        float wave = .86 + .14 * cos(p.x * 9.5);
        base = mix(accent, vec3(1.), .34) * wave * (.86 + .36 * light);
        shine = .56 * gloss + .72 * rim;
    } else if (id == CHIP) {
        base = vec3(.062, .066, .074) * (.46 + .72 * light);
        shine = .22 * gloss + .24 * rim;
    } else if (id == SMD) {
        base = vec3(.60, .44, .26) * (.50 + .72 * light);
        shine = .46 * gloss + .28 * rim;
    } else if (id == PCB) {
        base = vec3(.055, .105, .088) * (.48 + .74 * light + .05 * grain);
        shine = .22 * gloss + .26 * rim;
    } else if (id == GOLD) {
        float pads = 1. - smoothstep(.27, .45, abs(fract(p.x * 88.) - .5));
        base = mix(vec3(.08, .12, .10), vec3(.96, .77, .30), pads) * (.50 + .74 * light);
        shine = .82 * gloss + .48 * rim;
    }
}
