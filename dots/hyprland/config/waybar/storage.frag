// M.2 2280 NVMe SSD (XPG GAMMIX S11 Pro inspired detailed finned armor).
// X = length (80 mm), Y = thickness, Z = width (22 mm).
const float crop = .5, offsetY = 0.;
const float PCB = 1., HEATSINK = 2., STRIPE = 3., GOLD = 4., CHIP = 5., TRIM = 6., SMD = 7.;

float box3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.) + length(max(d, 0.)) - r;
}

float cylY(vec3 p, float r, float h, float bev) {
    return rounded(vec2(length(p.xz), p.y), vec2(r, h), bev);
}

vec2 model(vec3 p) {
    // 1. Dark multilayer 2280 PCB with mounting standoff & M-key notches.
    float pcb = box3(p + vec3(0., .042, 0.), vec3(.92, .016, .266), .010);
    float mountNotch = length(p.xz - vec2(.92, 0.)) - .048;
    float keyNotch = box3(p - vec3(-.88, -.042, -.12), vec3(.065, .042, .018), .004);
    pcb = max(pcb, -min(mountNotch, keyNotch));
    vec2 hit = vec2(pcb, PCB);

    // Gold ground-pad semicircle ring around the rear mounting standoff notch.
    float groundRing = max(abs(length(p.xz - vec2(.92, 0.)) - .062) - .014,
                           max(abs(p.y + .042) - .018, p.x - .92));
    add(hit, groundRing, GOLD);

    // 2. Crisp M-key gold edge fingers at -X.
    float pins = max(pcb, .815 - (-p.x));
    add(hit, max(pins, abs(p.y + .042) - .018), GOLD);

    // 3. Individual visible NAND flash packages, DRAM cache & metallic NVMe controller.
    add(hit, box3(p - vec3(-.42, -.014, .01), vec3(.145, .020, .185), .005), TRIM); // Controller
    add(hit, box3(p - vec3(-.14, -.014, .01), vec3(.105, .020, .145), .005), CHIP); // DRAM cache
    add(hit, box3(p - vec3(.22, -.014, .0), vec3(.215, .022, .222), .006), CHIP);   // NAND 1
    add(hit, box3(p - vec3(.60, -.014, .0), vec3(.145, .022, .222), .006), CHIP);   // NAND 2

    // Tiny SMD capacitors clustered near the M-key connector edge.
    for (int i = -3; i <= 3; i++) {
        float cz = float(i) * .062;
        add(hit, box3(p - vec3(-.735, -.023, cz), vec3(.018, .009, .012), .003), SMD);
    }

    // 4. Sculpted stealth-angular finned heatsink armor (GAMMIX S11 Pro silhouette).
    float armor = box3(p - vec3(.04, .056, 0.), vec3(.755, .062, .262), .016);
    // Tapered chamfered side flanks.
    float flankCut = abs(p.z) * .36 + p.y - .168;
    // Slight angular nose taper at the connector end.
    float noseCut = (-p.x - .68) * .55 + p.y - .075;
    armor = max(armor, max(flankCut, noseCut));
    // Deep slanted aerodynamic cooling channels carved across the top face.
    float g = abs(mod(p.x + p.z * .36 + .062, .124) - .062) - .019;
    armor = max(armor, min(-g, p.y - .076));
    // Crisp stepped side intake louvers along +/-Z.
    float sideLouvre = abs(mod(p.x + .045, .09) - .045) - .014;
    float sideBand = max(.238 - abs(p.z), abs(p.y - .036) - .022);
    armor = max(armor, min(-sideLouvre, -sideBand));
    add(hit, armor * .80, HEATSINK);

    // 5. Signature dual crimson racing stripes + machined aluminum spine badge.
    add(hit, box3(p - vec3(.06, .117, -.118), vec3(.68, .009, .034), .004), STRIPE);
    add(hit, box3(p - vec3(-.18, .117, .095), vec3(.36, .009, .020), .004), STRIPE);
    add(hit, box3(p - vec3(.34, .118, .095), vec3(.22, .008, .030), .004), TRIM);
    // Small triangular emblem relief on the heatsink top spine.
    vec2 tri = p.xz - vec2(.52, -.118);
    float arrow = max(tri.x, max(abs(tri.y) * 1.4 - tri.x * .6 - .03, -tri.x - .06));
    add(hit, max(arrow, abs(p.y - .120) - .005), TRIM);

    hit.x *= .84;
    return hit;
}

void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    // 1 = finned heatsink, 2 = M-key gold connector, 3 = PCB & mounting notch.
    bool highlighted = (feature == 1. && (id == HEATSINK || id == STRIPE || id == TRIM))
                    || (feature == 2. && id == GOLD)
                    || (feature == 3. && (id == PCB || id == SMD));
    if (highlighted) {
        base = mix(accent, vec3(1.), .32) * (.56 + .56 * light);
        shine = .45 * gloss + .68 * rim;
        return;
    }

    if (id == HEATSINK) {
        float brush = fract(sin(p.z * 220.) * 43758.5453) - .5;
        base = vec3(.135, .142, .160) * (.44 + .82 * light + .05 * brush + .04 * grain);
        shine = .54 * gloss + .50 * rim;
    } else if (id == STRIPE) {
        base = mix(vec3(.88, .16, .18), accent, .28) * (.62 + .56 * light);
        shine = .58 * gloss + .50 * rim;
    } else if (id == TRIM) {
        base = vec3(.62, .64, .68) * (.46 + .78 * light + .05 * grain);
        shine = .76 * gloss + .52 * rim;
    } else if (id == PCB) {
        float trace = smoothstep(.42, .5, abs(fract(p.x * 24. + p.z * 24.) - .5));
        base = mix(vec3(.048, .052, .060), vec3(.085, .092, .105), trace * .30)
             * (.46 + .74 * light + .05 * grain);
        shine = .22 * gloss + .24 * rim;
    } else if (id == CHIP) {
        base = vec3(.08, .085, .095) * (.44 + .72 * light);
        shine = .26 * gloss + .26 * rim;
    } else if (id == SMD) {
        base = vec3(.58, .44, .26) * (.48 + .72 * light);
        shine = .45 * gloss + .28 * rim;
    } else if (id == GOLD) {
        float pads = smoothstep(.16, .38, abs(fract(p.z * 38.) - .5));
        base = mix(vec3(.08, .08, .08), vec3(.95, .76, .28), pads) * (.48 + .74 * light);
        shine = .78 * gloss + .48 * rim;
    }
}
