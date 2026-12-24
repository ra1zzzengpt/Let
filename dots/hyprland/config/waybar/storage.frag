// M.2 2280 NVMe SSD (XPG GAMMIX S11 Pro — sports-car contoured red/black aluminum heatsink).
// X = length (80 mm), Y = thickness, Z = width (22 mm).
const float crop = .5, offsetY = 0.;
const float PCB = 1., HEATSINK = 2., STRIPE = 3., GOLD = 4., CHIP = 5., TRIM = 6., SMD = 7., BADGE = 8.;

float box3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.) + length(max(d, 0.)) - r;
}

// Crisp metallic "XPG" bitmap mark centered on the heatsink top badge plate.
float xpgLogo(vec2 xz) {
    vec2 cell = vec2((xz.x - .22) / .018, (xz.y - .046) / .014);
    if (cell.x < 0. || cell.x >= 12. || cell.y < 0. || cell.y >= 5.) return 0.;
    int col = int(cell.x), row = int(cell.y);
    int g = col / 4, cx = col - g * 4;
    if (cx >= 3) return 0.;
    int bits = 0;
    if (g == 0) { const int a[5]=int[5](5,5,2,5,5); bits=a[row]; }      // X
    else if (g == 1) { const int a[5]=int[5](7,5,7,1,1); bits=a[row]; } // P
    else if (g == 2) { const int a[5]=int[5](7,1,5,5,7); bits=a[row]; } // G
    return float((bits >> cx) & 1);
}

vec2 model(vec3 p) {
    // 1. Dark matte 2280 multilayer PCB with rear standoff semicircle & M-key notch.
    float pcb = box3(p + vec3(0., .042, 0.), vec3(.92, .015, .266), .009);
    float mountNotch = length(p.xz - vec2(.92, 0.)) - .048;
    float keyNotch = box3(p - vec3(-.88, -.042, -.12), vec3(.065, .042, .018), .004);
    pcb = max(pcb, -min(mountNotch, keyNotch));
    vec2 hit = vec2(pcb, PCB);

    // Scalloped gold grounding ring around rear mounting screw notch.
    float groundRing = max(abs(length(p.xz - vec2(.92, 0.)) - .064) - .015,
                           max(abs(p.y + .042) - .0175, p.x - .92));
    add(hit, groundRing, GOLD);

    // 2. Precision M-key gold edge contact fingers at -X.
    float pins = max(pcb - .0025, p.x + .815);
    add(hit, max(pins, abs(p.y + .042) - .0175), GOLD);

    // 3. Exposed underside & layered components: metallic NVMe controller, DRAM cache & 3D NAND packages.
    add(hit, box3(p - vec3(-.42, -.014, .008), vec3(.145, .019, .185), .005), TRIM); // Nickel controller
    add(hit, box3(p - vec3(-.14, -.014, .008), vec3(.105, .019, .145), .005), CHIP); // DRAM cache
    add(hit, box3(p - vec3(.22, -.014, .0), vec3(.215, .021, .222), .006), CHIP);   // NAND 1
    add(hit, box3(p - vec3(.60, -.014, .0), vec3(.145, .021, .222), .006), CHIP);   // NAND 2
    // Underside secondary NAND chips for realistic double-sided thickness.
    add(hit, box3(p - vec3(.12, -.064, .0), vec3(.22, .010, .205), .004), CHIP);
    add(hit, box3(p - vec3(-.34, -.064, .0), vec3(.16, .010, .190), .004), CHIP);

    // Dense SMD ceramic capacitor clusters near M-key connector and rear edge.
    for (int i = -3; i <= 3; i++) {
        float cz = float(i) * .062;
        add(hit, box3(p - vec3(-.735, -.023, cz), vec3(.018, .009, .012), .003), SMD);
    }
    for (int i = -2; i <= 2; i++) {
        add(hit, box3(p - vec3(.815, -.023, float(i) * .078), vec3(.015, .008, .011), .002), SMD);
    }

    // 4. Sculpted XPG GAMMIX S11 Pro sports-car contoured aluminum heatsink armor.
    float armor = box3(p - vec3(.04, .054, 0.), vec3(.760, .062, .264), .015);
    // Aggressive angled side wings + aerodynamic nose & tail chamfers.
    float flankCut = abs(p.z) * .38 + p.y - .168;
    float noseCut = (-p.x - .67) * .56 + p.y - .074;
    float tailCut = (p.x - .72) * .48 + p.y - .088;
    armor = max(armor, max(flankCut, max(noseCut, tailCut)));
    // Deep slanted aerodynamic intake channels carved across the dark aluminum body.
    float g = abs(mod(p.x + p.z * .38 + .058, .116) - .058) - .018;
    armor = max(armor, min(-g, p.y - .074));
    // Crisp stepped side wing louvers along +/-Z.
    float sideLouvre = abs(mod(p.x + .042, .084) - .042) - .013;
    float sideBand = max(.238 - abs(p.z), abs(p.y - .034) - .021);
    armor = max(armor, min(-sideLouvre, -sideBand));
    add(hit, armor * .78, HEATSINK);

    // 5. Signature anodized crimson-red racing stripes + brushed silver XPG centerpiece emblem plate.
    add(hit, box3(p - vec3(.05, .115, -.116), vec3(.685, .009, .034), .004), STRIPE);
    add(hit, box3(p - vec3(-.19, .115, .096), vec3(.365, .009, .022), .004), STRIPE);
    // Thin red bevel accent running along both lower side skirts.
    add(hit, box3(vec3(p.x - .04, p.y - .014, abs(p.z) - .263), vec3(.66, .008, .006), .003), STRIPE);
    // Raised centerpiece badge carrying crisp "XPG" metallic lettering.
    add(hit, box3(p - vec3(.33, .116, .082), vec3(.22, .009, .042), .004), BADGE);
    // Sharp angular machined aluminum racing chevron beside the stripe.
    vec2 tri = p.xz - vec2(.55, -.116);
    float arrow = max(tri.x, max(abs(tri.y) * 1.4 - tri.x * .6 - .03, -tri.x - .065));
    add(hit, max(arrow, abs(p.y - .118) - .005), TRIM);

    hit.x *= .82;
    return hit;
}

void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    // 1 = finned heatsink, 2 = M-key gold connector, 3 = PCB & mounting notch.
    bool highlighted = (feature == 1. && (id == HEATSINK || id == STRIPE || id == TRIM || id == BADGE))
                    || (feature == 2. && id == GOLD)
                    || (feature == 3. && (id == PCB || id == SMD));
    if (highlighted) {
        base = mix(accent, vec3(1.), .32) * (.56 + .56 * light);
        shine = .45 * gloss + .68 * rim;
        return;
    }

    if (id == HEATSINK) {
        float brush = fract(sin(p.z * 240.) * 43758.5453) - .5;
        base = vec3(.165, .172, .192) * (.48 + .82 * light + .05 * brush + .035 * grain);
        shine = .60 * gloss + .54 * rim;
    } else if (id == STRIPE) {
        // Rich anodized sports-car crimson aluminum sheen.
        float brush = fract(sin(p.x * 200.) * 43758.5453) - .5;
        base = mix(vec3(.88, .14, .17), accent, .14) * (.58 + .64 * light + .04 * brush);
        shine = .72 * gloss + .56 * rim;
    } else if (id == BADGE) {
        float ink = p.y > .118 ? xpgLogo(p.xz) : 0.;
        base = mix(vec3(.22, .23, .26), vec3(.94, .95, .98), ink) * (.48 + .78 * light + .04 * grain);
        shine = mix(.62 * gloss + .48 * rim, .84 * gloss + .52 * rim, ink);
    } else if (id == TRIM) {
        base = vec3(.70, .72, .76) * (.48 + .80 * light + .04 * grain);
        shine = .82 * gloss + .56 * rim;
    } else if (id == PCB) {
        float trace = smoothstep(.42, .5, abs(fract(p.x * 26. + p.z * 26.) - .5));
        base = mix(vec3(.055, .060, .070), vec3(.095, .105, .120), trace * .34)
             * (.48 + .76 * light + .045 * grain);
        shine = .24 * gloss + .26 * rim;
    } else if (id == CHIP) {
        base = vec3(.085, .092, .104) * (.46 + .74 * light);
        shine = .28 * gloss + .28 * rim;
        // Pin-one dot and laser identification bars on the two rear flash packages.
        if (p.y < -.071) {
            vec2 q = p.xz - vec2(p.x > -.14 ? .12 : -.34, 0.);
            float dotMark = length(q + vec2(.122, .148)) - .012;
            float bars = max(abs(q.x) - .095, abs(q.y) - .059);
            bars = max(bars, abs(mod(q.y + .014, .028) - .014) - .006);
            base += vec3(.32) * (1. - smoothstep(-.001, .002, min(dotMark, bars)));
        }
    } else if (id == SMD) {
        float end = abs(p.x - (p.x < 0. ? -.735 : .815));
        base = mix(vec3(.60, .44, .26), vec3(.8, .81, .86), smoothstep(.008, .012, end)) * (.50 + .72 * light);
        shine = .48 * gloss + .28 * rim;
    } else if (id == GOLD) {
        float pads = p.x > 0. ? 1. : 1. - smoothstep(.27, .44, abs(fract(p.z * 62.) - .5));
        base = mix(vec3(.08, .08, .08), vec3(.96, .77, .30), pads) * (.50 + .74 * light);
        shine = .82 * gloss + .50 * rim;
    }
}
