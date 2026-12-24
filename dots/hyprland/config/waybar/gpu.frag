// MSI GeForce RTX 5060 VENTUS 2X OC — dual TORX Fan 5.0 shroud & flow-through backplate.
// X = length, Y = height, Z = thickness (+Z fan face, -Z backplate).
const float crop = .5, offsetY = 0.;
const float SHROUD = 1., ARMOR = 2., FAN = 3., HUB = 4., FINS = 5., PIPE = 6.,
            BACKPLATE = 7., PCB = 8., GOLD = 9., POWER = 10., IO = 11.,
            ACCENT = 12., SCREW = 13., DARK = 14., TOPEDGE = 15., CAP = 16.;

float box3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.) + length(max(d, 0.)) - r;
}

float cylZ(vec3 p, float r, float h, float bev) {
    return rounded(vec2(length(p.xy), p.z), vec2(r, h), bev);
}

float cylX(vec3 p, float r, float h, float bev) {
    return rounded(vec2(length(p.yz), p.x), vec2(r, h), bev);
}

// MSI TORX Fan 5.0: 9 swept blades linked in sets of 3 by outer arc rings (bows).
float torxFan5(vec3 p, float r, float spin) {
    float rad = length(p.xy);
    // Stepped metallic-topped bearing hub with subtle outer bevel ring.
    float dHub = cylZ(p - vec3(0., 0., .015), r * .28, .034, .011);
    float collar = max(abs(rad - r * .282) - .008, abs(p.z - .022) - .021);

    // 9 curved swept airfoil blades (period = 2*pi/9 = 0.698132).
    float ang = atan(p.y, p.x) + spin;
    float swept = ang - rad * 2.15;
    float sector = mod(swept + .349066, .698132) - .349066;
    float pitchZ = .004 - sin(sector) * .026;
    float bladeW = mix(.033, .018, smoothstep(r * .25, r, rad));
    float blade = max(abs(sin(sector) * rad) - bladeW, abs(p.z - pitchZ) - .009);
    blade = max(blade, max(r * .24 - rad, rad - (r - .014)));

    // Signature TORX 5.0 3-blade linked outer arc bows (3 arcs per revolution with clean gaps).
    float trio = mod(ang - r * 2.0 + 1.047197, 2.094395) - 1.047197; // 2*pi/3
    float arcRing = max(abs(rad - (r - .011)) - .011, abs(p.z - .007) - .019);
    arcRing = max(arcRing, abs(trio) * rad - r * .76); // leaves crisp gaps between 3-blade groups

    return min(min(dHub, collar), min(blade * .54, arcRing));
}

// Crisp bitmap silkscreen along the top fascia: "MSI  GEFORCE RTX" (upright viewed from +Z/+Y)
float topSilkscreen(vec2 xz) {
    vec2 cell = vec2((xz.x + .66) / .0135, (xz.y - .050) / .0135);
    if (cell.x < 0. || cell.x >= 68. || cell.y < 0. || cell.y >= 5.) return 0.;
    int col = int(cell.x);
    int row = int(cell.y);
    int g = col / 4;
    int cx = col - g * 4;
    if (cx >= 3) return 0.;
    int bits = 0;
    // "MSI  GEFORCE RTX" (indices 0..15)
    if (g == 0) { const int a[5]=int[5](5,7,5,5,5); bits=a[row]; }       // M
    else if (g == 1) { const int a[5]=int[5](7,1,7,4,7); bits=a[row]; }  // S
    else if (g == 2) { const int a[5]=int[5](7,2,2,2,7); bits=a[row]; }  // I
    else if (g == 4) { const int a[5]=int[5](7,1,5,5,7); bits=a[row]; }  // G
    else if (g == 5 || g == 10) { const int a[5]=int[5](7,1,3,1,7); bits=a[row]; } // E
    else if (g == 6) { const int a[5]=int[5](7,1,3,1,1); bits=a[row]; }  // F
    else if (g == 7) { const int a[5]=int[5](7,5,5,5,7); bits=a[row]; }  // O
    else if (g == 8 || g == 12) { const int a[5]=int[5](3,5,3,5,5); bits=a[row]; } // R
    else if (g == 9) { const int a[5]=int[5](7,1,1,1,7); bits=a[row]; }  // C
    else if (g == 13) { const int a[5]=int[5](7,2,2,2,2); bits=a[row]; } // T
    else if (g == 14) { const int a[5]=int[5](5,5,2,5,5); bits=a[row]; } // X
    return float((bits >> cx) & 1);
}

// Crisp "MSI" crest on backplate (mirrored X because backplate faces -Z).
float msiBackLogo(vec2 xy) {
    vec2 cell = vec2((-.36 - xy.x) / .018, (.272 - xy.y) / .018);
    if (cell.x < 0. || cell.x >= 12. || cell.y < 0. || cell.y >= 5.) return 0.;
    int col = int(cell.x);
    int row = int(cell.y);
    int g = col / 4;
    int cx = col - g * 4;
    if (cx >= 3) return 0.;
    int bits = 0;
    if (g == 0) { const int a[5]=int[5](5,7,5,5,5); bits=a[row]; }       // M
    else if (g == 1) { const int a[5]=int[5](7,1,7,4,7); bits=a[row]; }  // S
    else if (g == 2) { const int a[5]=int[5](7,2,2,2,7); bits=a[row]; }  // I
    return float((bits >> cx) & 1);
}

vec2 model(vec3 p) {
    vec3 c = p;

    // 1. Matte graphite-black core shroud housing with authentic MSI Ventus angular corner chamfers.
    float shroudOuter = box3(c - vec3(.03, .02, .034), vec3(.892, .360, .130), .026);
    float chamfer = abs(c.x - .03) + abs(c.y - .02) - 1.158;
    // Slight angular front bevel tapering cleanly toward +Z.
    float frontSlope = max(abs(c.y - .02) - .358 + max(0., c.z - .11) * .35,
                           abs(c.x - .03) - .890 + max(0., c.z - .11) * .30);
    float shroud = max(shroudOuter, max(chamfer, frontSlope));

    // Deep circular fan wells with precision chamfered intake funnels.
    float wellL = cylZ(c - vec3(-.39, .02, .148), .296, .102, .024);
    float wellR = cylZ(c - vec3(.45, .02, .148), .296, .102, .024);
    float wells = min(wellL, wellR);
    shroud = max(shroud, -wells);

    // Open side ventilation windows (top, bottom, +X end) exposing real finstack & heatpipes.
    float ventTop = box3(c - vec3(.04, .362, -.024), vec3(.72, .054, .062), .012);
    float ventBot = box3(c - vec3(.04, -.328, -.004), vec3(.72, .058, .082), .012);
    float ventEnd = box3(c - vec3(.906, .02, -.002), vec3(.050, .285, .086), .012);
    shroud = max(shroud, -min(min(ventTop, ventBot), ventEnd));

    vec2 hit = vec2(shroud, SHROUD);

    // 2. Signature MSI Ventus 2X brushed gunmetal-silver sculpted armor plates on the front (+Z).
    // Upper & lower stepped trapezoidal silver-gray cowls + angled center bridge chevrons.
    float armorTop = box3(c - vec3(.03, .312, .146), vec3(.765, .058, .024), .014);
    float armorBot = box3(c - vec3(.03, -.272, .146), vec3(.765, .058, .024), .014);
    // Angled faceted center bridge plate between the two fans (iconic Ventus hourglass geometry).
    float bridgeX = abs(c.x - .03) - (.115 + abs(c.y - .02) * .34);
    float bridge = max(box3(c - vec3(.03, .02, .150), vec3(.22, .315, .022), .012), bridgeX);
    // Sculpted angular outer flank armor wings with intake grooves.
    float flankL = box3(c - vec3(-.765, .02, .146), vec3(.095, .255, .022), .012);
    float flankR = box3(c - vec3(.825, .02, .146), vec3(.085, .255, .022), .012);
    float armor = min(min(armorTop, armorBot), min(bridge, min(flankL, flankR)));
    armor = max(armor, max(chamfer + .020, -min(cylZ(c - vec3(-.39, .02, .148), .302, .11, .016),
                                                cylZ(c - vec3(.45, .02, .148), .302, .11, .016))));
    // Crisp MSI Ventus parallel diagonal accent bevels & recessed center seam (sleek industrial look).
    float vGroove1 = box3(vec3((c.x - .008) + (c.y - .02) * .28, c.y - .02, c.z - .171), vec3(.009, .21, .009), .003);
    float vGroove2 = box3(vec3((c.x - .052) + (c.y - .02) * .28, c.y - .02, c.z - .171), vec3(.009, .18, .009), .003);
    vec2 fl = vec2(abs(c.x - .03) - .762, abs(c.y - .02) - .155);
    float flankSlot = box3(vec3(fl.x + fl.y * .45, fl.y, c.z - .167), vec3(.020, .062, .014), .004);
    armor = max(armor, -min(min(vGroove1, vGroove2), flankSlot));
    add(hit, armor, ARMOR);

    // Top-edge fascia plate with crisp "MSI GEFORCE RTX" silkscreen facing +Y.
    add(hit, box3(c - vec3(-.14, .372, .084), vec3(.56, .011, .054), .006), TOPEDGE);
    // Subtle recessed palette accent hairline along the top front lip.
    add(hit, box3(c - vec3(.54, .368, .128), vec3(.14, .008, .010), .004), ACCENT);

    // Precision machined bezel rings framing both TORX fan wells.
    for (int i = 0; i < 2; i++) {
        float fx = i == 0 ? -.39 : .45;
        float rimRing = max(abs(length(c.xy - vec2(fx, .02)) - .297) - .007, abs(c.z - .162) - .008);
        add(hit, rimRing, SCREW);
    }

    // 6 countersunk hex shroud screws on corners & top/bottom bridge.
    vec2 sc1 = vec2(abs(c.x - .03) - .795, abs(c.y - .02) - .278);
    add(hit, cylZ(vec3(sc1, c.z - .164), .015, .009, .004), SCREW);
    vec2 sc2 = vec2(c.x - .03, abs(c.y - .02) - .292);
    add(hit, cylZ(vec3(sc2, c.z - .166), .015, .009, .004), SCREW);

    // 3. Dual MSI TORX Fan 5.0 wheels + brushed metallic MSI dragon-shield center caps.
    vec3 fL = c - vec3(-.39, .02, .112);
    vec3 fR = c - vec3(.45, .02, .112);
    float blades = min(torxFan5(fL, .284, .22), torxFan5(fR, .284, -.44));
    add(hit, blades, FAN);
    float hubs = min(cylZ(fL - vec3(0., 0., .046), .070, .009, .005),
                     cylZ(fR - vec3(0., 0., .046), .070, .009, .005));
    add(hit, hubs, HUB);

    // 4. Dense vertical brushed-aluminum heatsink finstack (visible through top/bottom/end & backplate).
    float coreBox = box3(c - vec3(.03, .02, -.005), vec3(.860, .336, .106), .010);
    float finPattern = abs(mod(c.x + .010, .020) - .010) - .0038;
    float fins = max(coreBox, finPattern);
    float coreInner = box3(c - vec3(-.14, .02, .016), vec3(.62, .288, .050), .010);
    add(hit, min(fins * .64, coreInner), FINS);

    // 5. Four nickel-plated / copper heatpipes running horizontally + crimped U-bends at +X tip.
    for (int i = 0; i < 4; i++) {
        float t = float(i) - 1.5;
        float fy = .318 - float(i) * .038;
        float fz = -.020 + t * .022;
        add(hit, cylX(c - vec3(.04, fy, fz), .018, .78, .016), PIPE);
        if (i < 3) {
            add(hit, cylX(c - vec3(.04, -fy + .04, fz), .018, .78, .016), PIPE);
        }
        // Rounded crimped heatpipe tips emerging at the +X radiator edge.
        add(hit, cylZ(c - vec3(.852, .02 + t * .115, fz), .030, .020, .016), PIPE);
    }

    // 6. Brushed gunmetal MSI Ventus reinforcing backplate (-Z) with trapezoidal flow-through vent.
    float plate = box3(c - vec3(.03, .02, -.126), vec3(.890, .356, .016), .014);
    plate = max(plate, chamfer);
    // Signature Ventus trapezoidal airflow cutout on the right (+X) half.
    float cutBox = box3(c - vec3(.585, .02, -.126), vec3(.232, .208, .042), .024);
    float cutDiag = -(c.x - .36) * .45 + abs(c.y - .02) - .23;
    float cutout = max(cutBox, cutDiag);
    // Three angled metallic louver ribs spanning across the flow-through vent.
    float rib1 = box3(vec3(c.x - .585, (c.y - .02) + (c.x - .585) * .38, c.z + .126), vec3(.25, .011, .014), .004);
    float rib2 = box3(vec3(c.x - .585, (c.y - .13) + (c.x - .585) * .38, c.z + .126), vec3(.25, .010, .014), .004);
    float rib3 = box3(vec3(c.x - .585, (c.y + .09) + (c.x - .585) * .38, c.z + .126), vec3(.25, .010, .014), .004);
    plate = min(max(plate, -cutout), max(min(rib1, min(rib2, rib3)), cutBox - .01));
    // Geometric Ventus stamped panel crease lines across left backplate.
    float bpGroove1 = box3(vec3(c.x + .24, c.y - .11 + (c.x + .24) * .30, c.z + .142), vec3(.42, .009, .006), .002);
    float bpGroove2 = box3(vec3(c.x + .30, c.y + .15 - (c.x + .30) * .22, c.z + .142), vec3(.34, .008, .005), .002);
    plate = max(plate, -min(bpGroove1, bpGroove2));
    add(hit, plate, BACKPLATE);

    // Backplate subtle accent stripe + exposed GPU die spring X-bracket & rear MLCC array.
    add(hit, box3(c - vec3(-.34, .285, -.142), vec3(.26, .012, .004), .002), ACCENT);
    float xArm1 = box3(vec3((c.x + .22) + (c.y + .02), (c.x + .22) - (c.y + .02), c.z + .144), vec3(.21, .021, .008), .005);
    float xArm2 = box3(vec3((c.x + .22) + (c.y + .02), (c.x + .22) - (c.y + .02), c.z + .144), vec3(.021, .21, .008), .005);
    add(hit, min(xArm1, xArm2), SCREW);
    vec2 bs = vec2(abs(c.x + .22) - .118, abs(c.y + .02) - .118);
    add(hit, cylZ(vec3(bs, c.z + .149), .022, .013, .005), SCREW);
    // Recessed silicon back-cavity with real miniature SMD capacitor array!
    add(hit, box3(c - vec3(-.22, -.02, -.138), vec3(.068, .068, .008), .004), DARK);
    if (c.z < -.12 && abs(c.x + .22) < .058 && abs(c.y + .02) < .058) {
        vec2 cg = vec2(mod(c.x + .22 + .014, .028) - .014, mod(c.y + .02 + .012, .024) - .012);
        add(hit, box3(vec3(cg.x, cg.y, c.z + .144), vec3(.008, .005, .005), .0015), CAP);
    }
    vec2 ps = vec2(abs(c.x - .03) - .795, abs(c.y - .02) - .282);
    add(hit, cylZ(vec3(ps, c.z + .143), .014, .008, .004), SCREW);

    // 7. Matte dark PCB layer visible between shroud and backplate.
    add(hit, box3(c - vec3(.01, .005, -.092), vec3(.865, .340, .015), .008), PCB);

    // 8. Detailed PCIe x16 edge connector tab + gold fingers + retention hook.
    float tab = box3(c - vec3(-.22, -.398, -.092), vec3(.418, .074, .015), .008);
    float notch = box3(c - vec3(-.475, -.432, -.092), vec3(.018, .048, .03), .004);
    float hook = box3(c - vec3(.228, -.402, -.092), vec3(.036, .064, .016), .006);
    float hookNotch = box3(c - vec3(.228, -.430, -.092), vec3(.016, .026, .03), .004);
    add(hit, max(tab, -notch), PCB);
    add(hit, max(hook, -hookNotch), PCB);
    float fingers = max(max(tab - .0025, -notch), abs(c.y + .428) - .038);
    add(hit, max(fingers, abs(c.z + .092) - .0175), GOLD);

    // 9. Recessed 8-pin PCIe power header on top edge (2x4 pin sockets + clip latch).
    float pwr = box3(c - vec3(.52, .396, -.025), vec3(.132, .052, .068), .010);
    float pwrWell = box3(c - vec3(.52, .424, -.025), vec3(.112, .036, .048), .005);
    add(hit, max(pwr, -pwrWell), POWER);
    add(hit, box3(c - vec3(.52, .412, -.096), vec3(.038, .028, .012), .004), POWER);
    if (abs(c.x - .52) < .105 && c.y > .38) {
        vec2 pinXY = vec2(mod(c.x - .43, .054) - .027, c.y - .418);
        float pinZ = abs(c.z + .025) - .022;
        add(hit, box3(vec3(pinXY.x, pinXY.y, pinZ), vec3(.009, .026, .009), .002), SCREW);
    }

    // 10. Detailed dual-slot stainless steel rear I/O bracket with vented slots & hollow ports.
    float bracket = box3(c - vec3(-.882, -.02, -.018), vec3(.018, .448, .158), .010);
    if (c.z > .02 && c.y > -.26 && c.y < .30) {
        float slotY = abs(mod(c.y + .02, .044) - .022) - .011;
        float slotZ = abs(mod(c.z - .02, .042) - .021) - .010;
        bracket = max(bracket, -max(-max(slotY, slotZ), abs(c.x + .882) - .03));
    }
    float ear = box3(c - vec3(-.926, .412, -.018), vec3(.050, .018, .158), .008);
    float earSlot = box3(vec3(c.x + .936, c.y - .412, abs(c.z + .018) - .072), vec3(.026, .03, .020), .008);
    add(hit, min(bracket, max(ear, -earSlot)), IO);

    // 3x DisplayPort + 1x HDMI shells with recessed dark cavities & contact tongues.
    for (int i = 0; i < 4; i++) {
        float py = -.265 + float(i) * .136;
        float portOuter = box3(c - vec3(-.905, py, -.058), vec3(.024, .046, .024), .005);
        float portCavity = box3(c - vec3(-.922, py, -.058), vec3(.018, .036, .015), .003);
        add(hit, max(portOuter, -portCavity), SCREW);
        add(hit, box3(c - vec3(-.908, py, -.058), vec3(.014, .028, .004), .001), DARK);
    }

    hit.x *= .78;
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
        base = mix(accent, vec3(1.), .26) * (.86 + .34 * light);
        shine = .58 * gloss + .68 * rim;
    } else if (id == TOPEDGE) {
        float ink = p.y > .365 ? topSilkscreen(p.xz) : 0.;
        float brush = fract(sin(p.x * 210.) * 43758.5453) - .5;
        base = mix(vec3(.24, .25, .28), vec3(.90, .92, .96), ink) * (.48 + .74 * light + .04 * brush);
        shine = mix(.54 * gloss + .46 * rim, .26 * gloss, ink);
    } else if (id == ARMOR) {
        // MSI Ventus brushed anodized gunmetal-silver armor contrast against dark shroud.
        float brush = fract(sin((p.x + p.y * .15) * 240.) * 43758.5453) - .5;
        base = vec3(.34, .355, .385) * (.48 + .82 * light + .05 * brush + .03 * grain);
        shine = .64 * gloss + .56 * rim;
    } else if (id == SHROUD) {
        // Satin matte graphite carbon-grain polymer.
        float tex = fract(sin(dot(floor(p.xy * 190.), vec2(12.989, 78.233))) * 43758.5453) - .5;
        base = vec3(.145, .152, .168) * (.46 + .80 * light + .05 * grain + .035 * tex);
        shine = .36 * gloss + .44 * rim;
    } else if (id == BACKPLATE) {
        float brush = fract(sin(p.x * 230.) * 43758.5453) - .5;
        float logo = p.z < -.135 ? msiBackLogo(p.xy) : 0.;
        vec3 metal = vec3(.28, .29, .32) * (.48 + .78 * light + .05 * brush);
        base = mix(metal, vec3(.86, .88, .92), logo * .85);
        shine = .58 * gloss + .52 * rim;
    } else if (id == FAN) {
        base = vec3(.10, .106, .118) * (.44 + .82 * light);
        // Radial tooling lines on the blade faces, concentric polished hub lip.
        float radius = length(vec2(abs(p.x - .03) - .42, p.y - .02));
        base *= .9 + .12 * cos(310. * radius);
        shine = .44 * gloss + .42 * rim + .22 * (1. - smoothstep(.002, .005, abs(radius - .089)));
    } else if (id == HUB) {
        // Brushed concentric metallic cap with subtle MSI shield emblem silhouette.
        vec2 local = vec2(p.x > 0. ? p.x - .45 : p.x + .39, p.y - .02);
        float rad = length(local);
        float spinRing = .5 + .5 * sin(rad * 260.);
        float shield = 1. - smoothstep(.031, .036, abs(local.x) + max(0., -local.y * .7) + max(0., local.y * .4));
        vec3 cap = mix(vec3(.24, .25, .28), vec3(.66, .68, .72), spinRing * .55);
        base = mix(cap, mix(vec3(.88, .90, .94), accent, .32), shield * .65) * (.48 + .80 * light);
        shine = .82 * gloss + .56 * rim;
    } else if (id == FINS) {
        base = vec3(.62, .64, .68) * (.36 + .76 * light + .05 * grain);
        shine = .68 * gloss + .42 * rim;
    } else if (id == PIPE) {
        float brush = fract(sin(p.x * 180.) * 43758.5453) - .5;
        // Polished nickel-copper metallic sheen.
        base = vec3(.82, .56, .36) * (.44 + .86 * light + .04 * brush);
        shine = .86 * gloss + .58 * rim;
    } else if (id == GOLD) {
        float pads = 1. - smoothstep(.29, .45, abs(fract(p.x * 98.) - .5));
        base = mix(vec3(.10, .14, .10), vec3(.96, .77, .30), pads) * (.50 + .74 * light);
        shine = .76 * gloss + .48 * rim;
    } else if (id == PCB) {
        float trace = smoothstep(.42, .5, abs(fract(p.x * 28. + p.y * 28.) - .5));
        base = mix(vec3(.055, .085, .072), vec3(.08, .12, .10), trace * .38) * (.48 + .74 * light);
        shine = .20 * gloss + .24 * rim;
    } else if (id == IO || id == SCREW) {
        base = vec3(.70, .72, .76) * (.46 + .80 * light + .04 * grain);
        shine = .82 * gloss + .54 * rim;
        // Recessed cross drives, on both the fascia and spring bracket.
        vec2 screw = abs(p.xy - vec2(.03, .02)) - vec2(.795, .278);
        if (p.z > 0. && abs(p.x - .03) < .04)
            screw = vec2(p.x - .03, abs(p.y - .02) - .292);
        if (p.z < 0.) screw = abs(p.xy + vec2(.22, .02)) - .118;
        if (id == SCREW && length(screw) < .013) {
            float cut = smoothstep(.002, .005, min(abs(screw.x), abs(screw.y)));
            base *= .12 + .88 * cut;
            shine *= cut;
        }
    } else if (id == CAP) {
        base = vec3(.58, .42, .24) * (.50 + .72 * light);
        shine = .48 * gloss + .28 * rim;
    } else if (id == POWER || id == DARK) {
        base = vec3(.055, .058, .066) * (.46 + .70 * light);
        shine = .16 * gloss + .18 * rim;
    }
}
