// GeForce RTX 5060 dual-fan reference (MSI-inspired two-slot shroud).
// X = length, Y = height, Z = thickness (+Z fan face, -Z backplate).
const float crop = .5, offsetY = 0.;
const float SHROUD = 1., FAN = 2., HUB = 3., FINS = 4., PIPE = 5.,
            BACKPLATE = 6., PCB = 7., GOLD = 8., POWER = 9., IO = 10.,
            ACCENT = 11., SCREW = 12., DARK = 13., LABEL = 14.;

float box3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.) + length(max(d, 0.)) - r;
}

float cylZ(vec3 p, float r, float h, float bev) {
    return rounded(vec2(length(p.xy), p.z), vec2(r, h), bev);
}

float cylY(vec3 p, float r, float h, float bev) {
    return rounded(vec2(length(p.xz), p.y), vec2(r, h), bev);
}

float cylX(vec3 p, float r, float h, float bev) {
    return rounded(vec2(length(p.yz), p.x), vec2(r, h), bev);
}

// Ringed 9-blade swept axial fan (TORX-inspired linked blade tips).
float fanWheel(vec3 p, float r, float spin) {
    float rad = length(p.xy);
    float dHub = cylZ(p - vec3(0., 0., .014), r * .285, .034, .011);
    // Concave stepped collar around the center bearing cap.
    float collar = max(abs(rad - r * .285) - .009, abs(p.z - .022) - .022);
    float ang = atan(p.y, p.x) + spin - rad * 1.95;
    float sector = mod(ang + .349066, .698132) - .349066; // 9 blades
    float pitchZ = .003 - sin(sector) * .022;
    float bladeW = mix(.034, .021, smoothstep(r * .25, r, rad));
    float blade = max(abs(sin(sector) * rad) - bladeW, abs(p.z - pitchZ) - .010);
    blade = max(blade, max(r * .24 - rad, rad - (r - .015)));
    // Paired outer ring linking blade tips for high static pressure look.
    float ring = max(abs(rad - (r - .011)) - .011, abs(p.z - .008) - .020);
    return min(min(dHub, collar), min(blade * .56, ring));
}

// Crisp 30x5 bitmap imprint for "RTX 5060" along the top edge.
float rtxLabel(vec2 xy) {
    vec2 cell = (xy - vec2(-.53, .318)) / .013;
    if (cell.x < 0. || cell.x >= 39. || cell.y < 0. || cell.y >= 5.) return 0.;
    int col = int(cell.x);
    int row = int(cell.y);
    // Glyphs encoded 3 bits wide x 5 rows high: R T X _ 5 0 6 0
    int g = col / 5;
    int cx = col - g * 5;
    if (cx >= 3) return 0.;
    int bits = 0;
    if (g == 0) { // R
        const int r[5] = int[5](5, 5, 3, 5, 3);
        bits = r[row];
    } else if (g == 1) { // T
        const int t[5] = int[5](2, 2, 2, 2, 7);
        bits = t[row];
    } else if (g == 2) { // X
        const int x[5] = int[5](5, 5, 2, 5, 5);
        bits = x[row];
    } else if (g == 4) { // 5
        const int n5[5] = int[5](7, 4, 7, 1, 7);
        bits = n5[row];
    } else if (g == 5 || g == 7) { // 0
        const int n0[5] = int[5](7, 5, 5, 5, 7);
        bits = n0[row];
    } else if (g == 6) { // 6
        const int n6[5] = int[5](7, 5, 7, 1, 7);
        bits = n6[row];
    }
    return float((bits >> cx) & 1);
}

vec2 model(vec3 p) {
    vec3 c = p;
    // Fast outer envelope rejection isn't needed with exact SDFs, keep bounds tight.

    // 1. Multi-step sculpted dual-fan shroud (+Z).
    float shroudOuter = box3(c - vec3(.03, .02, .034), vec3(.895, .362, .132), .032);
    float chamfer = abs(c.x - .03) + abs(c.y - .02) - 1.155;
    float shroud = max(shroudOuter, chamfer);

    // Stepped angular front armor plates framing the two fan intakes.
    float brow = max(box3(c - vec3(.03, .02, .152), vec3(.838, .312, .024), .022), chamfer + .046);
    float shoulderTop = max(box3(c - vec3(.03, .315, .136), vec3(.77, .062, .036), .016), chamfer + .022);
    float shoulderBot = max(box3(c - vec3(.03, -.275, .136), vec3(.77, .062, .036), .016), chamfer + .022);
    shroud = min(shroud, min(brow, min(shoulderTop, shoulderBot)));

    // Beveled diagonal intake ribs on the outer flanks of the front face.
    vec2 flank = vec2(abs(c.x - .03) - .755, abs(c.y - .02) - .17);
    float ribCut = box3(vec3(flank.x + flank.y * .45, flank.y, c.z - .165), vec3(.028, .08, .024), .006);
    shroud = max(shroud, -ribCut);

    // Deep circular fan wells with chamfered entry lips.
    float wellL = cylZ(c - vec3(-.39, .02, .148), .298, .095, .022);
    float wellR = cylZ(c - vec3(.45, .02, .148), .298, .095, .022);
    shroud = max(shroud, -min(wellL, wellR));

    // Recessed center divider seam between the two fan bays.
    float centerSeam = box3(c - vec3(.03, .02, .172), vec3(.012, .25, .016), .004);
    shroud = max(shroud, -centerSeam);

    // Open side ventilation windows along top, bottom, and +X end to expose fins/pipes.
    float ventTopBot = box3(vec3(c.x - .04, abs(c.y - .02) - .358, c.z - .002), vec3(.70, .058, .082), .014);
    float ventEnd = box3(c - vec3(.905, .02, -.002), vec3(.05, .28, .085), .014);
    shroud = max(shroud, -min(ventTopBot, ventEnd));

    vec2 hit = vec2(shroud, SHROUD);

    // Thin top edge illuminated accent strip + subtle inner diagonal slashes.
    add(hit, box3(c - vec3(.04, .368, .125), vec3(.22, .012, .016), .006), ACCENT);
    add(hit, box3(vec3((c.x - .03) + (c.y - .02) * .32, c.y - .02, c.z - .171), vec3(.010, .20, .008), .003), ACCENT);
    // Thin chamfered halo trim inside both fan rims.
    for (int i = 0; i < 2; i++) {
        float fx = i == 0 ? -.39 : .45;
        float rimRing = max(abs(length(c.xy - vec2(fx, .02)) - .297) - .007, abs(c.z - .162) - .008);
        add(hit, rimRing, SCREW);
    }

    // Small raised badge plate along the top edge facing outward for RTX 5060 imprint.
    add(hit, box3(c - vec3(-.28, .348, .156), vec3(.30, .042, .010), .006), LABEL);

    // 6 recessed shroud hex screws on front face corners & center.
    vec2 sc1 = vec2(abs(c.x - .03) - .785, abs(c.y - .02) - .275);
    add(hit, cylZ(vec3(sc1, c.z - .166), .016, .010, .004), SCREW);
    vec2 sc2 = vec2(c.x - .03, abs(c.y - .02) - .285);
    add(hit, cylZ(vec3(sc2, c.z - .166), .016, .010, .004), SCREW);

    // 2. Dual ringed 9-blade axial fans + brushed concentric bearing caps.
    vec3 fL = c - vec3(-.39, .02, .112);
    vec3 fR = c - vec3(.45, .02, .112);
    float blades = min(fanWheel(fL, .284, .22), fanWheel(fR, .284, -.48));
    add(hit, blades, FAN);
    float hubs = min(cylZ(fL - vec3(0., 0., .046), .068, .009, .005),
                     cylZ(fR - vec3(0., 0., .046), .068, .009, .005));
    add(hit, hubs, HUB);

    // 3. Dense aluminum heatsink finstack visible through side vents & backplate cutout.
    float coreBox = box3(c - vec3(.03, .02, -.005), vec3(.858, .332, .106), .01);
    float finPattern = abs(mod(c.x + .012, .024) - .012) - .0045;
    float fins = max(coreBox, finPattern);
    // Solid darker backing behind the left fan so rays stop cleanly.
    float coreInner = box3(c - vec3(-.14, .02, .016), vec3(.63, .29, .052), .01);
    add(hit, min(fins * .68, coreInner), FINS);

    // 4. Three copper/nickel heatpipes along top/bottom edges + U-turns at the +X end.
    for (int i = 0; i < 3; i++) {
        float t = float(i) - 1.;
        float fy = .315 - float(i) * .044;
        float fz = -.025 + t * .028;
        add(hit, cylX(c - vec3(.04, fy, fz), .020, .77, .018), PIPE);
        add(hit, cylX(c - vec3(.04, -fy + .04, fz), .020, .77, .018), PIPE);
        // Rounded U-bend pipe ends peeking from the +X heatsink edge.
        add(hit, cylZ(c - vec3(.845, .02 + t * .135, fz), .036, .022, .018), PIPE);
    }

    // 5. Brushed metallic backplate with flow-through cutout, seams & retention X-bracket.
    float plate = box3(c - vec3(.03, .02, -.126), vec3(.892, .358, .016), .014);
    plate = max(plate, chamfer);
    // Geometric right-side pass-through vent showing real fins underneath!
    float cutout = box3(c - vec3(.585, .02, -.126), vec3(.235, .205, .042), .028);
    // Two angled reinforcing ribs spanning across the flow-through opening.
    float ribBar = box3(vec3(c.x - .585, c.y - .02 + (c.x - .585) * .35, c.z + .126), vec3(.26, .012, .015), .004);
    plate = min(max(plate, -cutout), ribBar);
    // Subtle decorative stamped panel groove across backplate.
    float bpGroove = box3(vec3(c.x + .25, c.y - .09 + (c.x + .25) * .28, c.z + .142), vec3(.40, .010, .006), .002);
    plate = max(plate, -bpGroove);
    add(hit, plate, BACKPLATE);

    // Backplate accent stripe.
    add(hit, box3(c - vec3(-.30, .24, -.142), vec3(.34, .015, .005), .003), ACCENT);
    // Exposed GPU die X-bracket retention frame + 4 spring screws on backplate.
    float xArm1 = box3(vec3((c.x + .22) + (c.y + .02), (c.x + .22) - (c.y + .02), c.z + .144), vec3(.20, .022, .008), .005);
    float xArm2 = box3(vec3((c.x + .22) + (c.y + .02), (c.x + .22) - (c.y + .02), c.z + .144), vec3(.022, .20, .008), .005);
    add(hit, min(xArm1, xArm2), SCREW);
    vec2 bs = vec2(abs(c.x + .22) - .118, abs(c.y + .02) - .118);
    add(hit, cylZ(vec3(bs, c.z + .148), .022, .012, .005), SCREW);
    // Small dark silicon rear capacitor cavity inside the X-bracket center.
    add(hit, box3(c - vec3(-.22, -.02, -.140), vec3(.062, .062, .008), .004), DARK);
    // Backplate perimeter screws.
    vec2 ps = vec2(abs(c.x - .03) - .79, abs(c.y - .02) - .28);
    add(hit, cylZ(vec3(ps, c.z + .143), .015, .008, .004), SCREW);

    // 6. Dark matte PCB layer visible at edges.
    add(hit, box3(c - vec3(.01, .005, -.092), vec3(.865, .34, .015), .008), PCB);

    // 7. Detailed PCIe x16 edge connector tab + gold fingers + retention hook.
    float tab = box3(c - vec3(-.22, -.398, -.092), vec3(.418, .074, .015), .008);
    float notch = box3(c - vec3(-.475, -.432, -.092), vec3(.018, .048, .03), .004);
    float hook = box3(c - vec3(.228, -.402, -.092), vec3(.036, .064, .016), .006);
    float hookNotch = box3(c - vec3(.228, -.43, -.092), vec3(.016, .026, .03), .004);
    add(hit, max(tab, -notch), PCB);
    add(hit, max(hook, -hookNotch), PCB);
    float fingers = max(max(tab, -notch), abs(c.y + .428) - .038);
    add(hit, max(fingers, abs(c.z + .092) - .0175), GOLD);

    // 8. Detailed 8-pin PCIe power header on top edge (2x4 sockets + clip tooth).
    float pwr = box3(c - vec3(.52, .396, -.025), vec3(.132, .052, .068), .010);
    float pwrWell = box3(c - vec3(.52, .424, -.025), vec3(.112, .036, .048), .005);
    add(hit, max(pwr, -pwrWell), POWER);
    // Latch clip ridge on the back side of the 8-pin connector.
    add(hit, box3(c - vec3(.52, .412, -.096), vec3(.038, .028, .012), .004), POWER);
    // Individual 2x4 metal pins deep inside the 8-pin housing.
    vec2 pinXY = vec2(mod(c.x - .43, .054) - .027, c.y - .418);
    float pinZ = abs(c.z + .025) - .022;
    if (abs(c.x - .52) < .105) {
        add(hit, box3(vec3(pinXY.x, pinXY.y, pinZ), vec3(.009, .026, .009), .002), SCREW);
    }

    // 9. Detailed dual-slot stainless steel rear I/O bracket with vented grille & hollow ports.
    float bracket = box3(c - vec3(-.882, -.02, -.018), vec3(.018, .448, .158), .010);
    // Perforated vent slots on the upper half of the bracket (+Z side).
    if (c.z > .02 && c.y > -.26 && c.y < .30) {
        float slotY = abs(mod(c.y + .02, .046) - .023) - .011;
        float slotZ = abs(mod(c.z - .02, .044) - .022) - .010;
        float grille = max(slotY, slotZ);
        bracket = max(bracket, -max(-grille, abs(c.x + .882) - .03));
    }
    // Top mounting ear with two screw notches.
    float ear = box3(c - vec3(-.926, .412, -.018), vec3(.050, .018, .158), .008);
    float earSlot = box3(vec3(c.x + .936, c.y - .412, abs(c.z + .018) - .072), vec3(.026, .03, .020), .008);
    ear = max(ear, -earSlot);
    add(hit, min(bracket, ear), IO);

    // 3x DisplayPort + 1x HDMI shells with recessed dark cavities.
    for (int i = 0; i < 4; i++) {
        float py = -.265 + float(i) * .136;
        float portOuter = box3(c - vec3(-.905, py, -.058), vec3(.024, .046, .024), .005);
        float portCavity = box3(c - vec3(-.922, py, -.058), vec3(.018, .036, .015), .003);
        add(hit, max(portOuter, -portCavity), SCREW);
        // Tiny internal port tongue.
        add(hit, box3(c - vec3(-.908, py, -.058), vec3(.014, .028, .004), .001), DARK);
    }

    hit.x *= .80;
    return hit;
}

void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    // 1 = fans, 2 = heatsink & heatpipes, 3 = PCIe x16, 4 = 8-pin power, 5 = rear I/O.
    bool highlighted = (feature == 1. && (id == FAN || id == HUB))
                    || (feature == 2. && (id == FINS || id == PIPE))
                    || (feature == 3. && id == GOLD)
                    || (feature == 4. && (id == POWER && p.y > .2))
                    || (feature == 5. && (id == IO || (id == SCREW && p.x < -.85)));
    if (highlighted) {
        base = mix(accent, vec3(1.), .32) * (.58 + .55 * light);
        shine = .45 * gloss + .68 * rim;
        return;
    }

    if (id == ACCENT) {
        base = mix(accent, vec3(1.), .28) * (.86 + .34 * light);
        shine = .58 * gloss + .68 * rim;
    } else if (id == LABEL) {
        float ink = rtxLabel(p.xy);
        base = mix(vec3(.13, .135, .15), vec3(.88, .90, .94), ink) * (.48 + .72 * light + .05 * grain);
        shine = .35 * gloss + .42 * rim;
    } else if (id == SHROUD) {
        // Fine matte carbon-bead texture with subtle directional anisotropy.
        float tex = fract(sin(dot(floor(p.xy * 180.), vec2(12.989, 78.233))) * 43758.5453) - .5;
        base = vec3(.14, .146, .162) * (.42 + .80 * light + .06 * grain + .035 * tex);
        shine = .32 * gloss + .40 * rim;
    } else if (id == BACKPLATE) {
        float brush = fract(sin(p.x * 220.) * 43758.5453) - .5;
        base = vec3(.215, .222, .244) * (.46 + .76 * light + .055 * brush);
        shine = .46 * gloss + .48 * rim;
    } else if (id == FAN) {
        base = vec3(.078, .082, .092) * (.40 + .82 * light);
        shine = .40 * gloss + .38 * rim;
    } else if (id == HUB) {
        vec2 local = vec2(p.x > 0. ? p.x - .45 : p.x + .39, p.y - .02);
        float spinRing = .5 + .5 * sin(length(local) * 240.);
        float spoke = smoothstep(.85, 1., abs(cos(atan(local.y, local.x) * 3.)));
        base = mix(vec3(.22, .23, .26), vec3(.62, .64, .68), max(spinRing * .65, spoke * .35)) * (.46 + .80 * light);
        shine = .78 * gloss + .52 * rim;
    } else if (id == FINS) {
        base = vec3(.56, .58, .62) * (.32 + .74 * light + .06 * grain);
        shine = .62 * gloss + .38 * rim;
    } else if (id == PIPE) {
        float brush = fract(sin(p.x * 160.) * 43758.5453) - .5;
        base = vec3(.80, .48, .28) * (.38 + .86 * light + .04 * brush);
        shine = .84 * gloss + .56 * rim;
    } else if (id == GOLD) {
        float pads = smoothstep(.16, .38, abs(fract(p.x * 52.) - .5));
        base = mix(vec3(.10, .14, .10), vec3(.95, .75, .28), pads) * (.48 + .74 * light);
        shine = .72 * gloss + .46 * rim;
    } else if (id == PCB) {
        float trace = smoothstep(.42, .5, abs(fract(p.x * 28. + p.y * 28.) - .5));
        base = mix(vec3(.048, .078, .065), vec3(.07, .11, .09), trace * .35) * (.46 + .74 * light);
        shine = .18 * gloss + .22 * rim;
    } else if (id == IO || id == SCREW) {
        base = vec3(.64, .66, .70) * (.44 + .78 * light + .05 * grain);
        shine = .78 * gloss + .52 * rim;
    } else if (id == POWER || id == DARK) {
        base = vec3(.045, .048, .054) * (.45 + .68 * light);
        shine = .14 * gloss + .16 * rim;
    }
}
