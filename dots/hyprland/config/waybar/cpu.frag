// Intel Core i5-12400F LGA1700 slim rectangular processor package (37.5 x 45.0 mm).
// X = width, Y = thickness (+Y nickel IHS top, -Y LGA1700 gold pad array), Z = length.
const float crop = .5, offsetY = 0.;
const float PCB = 1., IHS = 2., CAP = 3., PADS = 4., MARK = 5., SOLDER = 6., CORE = 7., PADGOLD = 8.;

float box3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.) + length(max(d, 0.)) - r;
}

// Crisp multi-line laser etching on Intel 12th Gen IHS: "intel / i5-12400F" + DataMatrix + corner pin triangle.
float ihsLaserEtch(vec2 xz) {
    float mark = 0.;

    // Line 1: "intel" (subtle top header, centered)
    vec2 c1 = (xz - vec2(-.165, -.255)) / .0155;
    if (c1.x >= 0. && c1.x < 21. && c1.y >= 0. && c1.y < 5.) {
        int col = int(c1.x), row = int(c1.y);
        int g = col / 4, cx = col - g * 4;
        if (cx < 3) {
            int bits = 0;
            if (g == 0) { const int a[5]=int[5](2,0,2,2,2); bits=a[row]; }      // i
            else if (g == 1) { const int a[5]=int[5](0,7,5,5,5); bits=a[row]; } // n
            else if (g == 2) { const int a[5]=int[5](2,7,2,2,6); bits=a[row]; } // t
            else if (g == 3) { const int a[5]=int[5](0,7,7,1,7); bits=a[row]; } // e
            else if (g == 4) { const int a[5]=int[5](2,2,2,2,6); bits=a[row]; } // l
            mark = max(mark, float((bits >> cx) & 1));
        }
    }

    // Line 2: "i5-12400F" (bold model line)
    vec2 c2 = (xz - vec2(-.295, -.105)) / .0165;
    if (c2.x >= 0. && c2.x < 36. && c2.y >= 0. && c2.y < 5.) {
        int col = int(c2.x), row = int(c2.y);
        int g = col / 4, cx = col - g * 4;
        if (cx < 3) {
            int bits = 0;
            if (g == 0) { const int a[5]=int[5](2,0,2,2,2); bits=a[row]; }      // i
            else if (g == 1) { const int a[5]=int[5](7,1,7,4,7); bits=a[row]; } // 5
            else if (g == 2) { const int a[5]=int[5](0,0,7,0,0); bits=a[row]; } // -
            else if (g == 3) { const int a[5]=int[5](2,3,2,2,7); bits=a[row]; } // 1
            else if (g == 4) { const int a[5]=int[5](7,4,7,1,7); bits=a[row]; } // 2
            else if (g == 5) { const int a[5]=int[5](5,5,7,4,4); bits=a[row]; } // 4
            else if (g == 6 || g == 7) { const int a[5]=int[5](7,5,5,5,7); bits=a[row]; } // 0
            else if (g == 8) { const int a[5]=int[5](7,1,3,1,1); bits=a[row]; } // F
            mark = max(mark, float((bits >> cx) & 1));
        }
    }

    // Line 3: subtle batch / s-spec hairline ("SRL4V  2.50GHZ")
    vec2 c3 = (xz - vec2(-.22, .055)) / .0095;
    if (c3.x >= 0. && c3.x < 46. && c3.y >= 0. && c3.y < 3.) {
        vec2 f = floor(c3);
        float dash = step(.28, fract(sin(dot(f, vec2(19.1, 73.7))) * 43758.5453)) * step(.5, mod(f.x, 4.));
        mark = max(mark, dash * .65);
    }

    // 2D DataMatrix micro-code square in lower-left IHS corner.
    vec2 q = (xz - vec2(-.29, .24)) / .0155;
    if (q.x >= 0. && q.x < 8. && q.y >= 0. && q.y < 8.) {
        vec2 f = floor(q);
        float border = (f.x == 0. || f.y == 7. || (f.x == 7. && mod(f.y, 2.) == 0.) || (f.y == 0. && mod(f.x, 2.) == 0.)) ? 1. : 0.;
        float dots = step(.45, fract(sin(dot(f, vec2(12.989, 78.233))) * 43758.5453));
        mark = max(mark, max(border, dots));
    }

    // Subtle etched alignment triangle in lower-left IHS corner.
    vec2 t = xz - vec2(-.34, .44);
    float tri = max(-t.x - t.y, max(t.x - .042, t.y - .042));
    mark = max(mark, smoothstep(.003, -.002, tri));

    return mark;
}

vec2 model(vec3 p) {
    // 1. Sleek authentic LGA1700 rectangular organic substrate (~37.5 x 45.0 mm, thin profile).
    float pcb = box3(p + vec3(0., .030, 0.), vec3(.595, .022, .715), .012);
    // Asymmetric semicircular LGA1700 mechanical keying notches along both long edges.
    float notchTop = length(vec2(abs(p.x) - .595, p.z + .245)) - .036;
    float notchBot = length(vec2(abs(p.x) - .595, p.z - .285)) - .036;
    pcb = max(pcb, -min(notchTop, notchBot));
    vec2 hit = vec2(pcb, PCB);

    // Exposed copper trace layer reveal inside the thin beveled substrate perimeter.
    add(hit, max(abs(pcb + .002) - .0015, abs(p.y + .030) - .004), SOLDER);

    // Gold pin-1 orientation arrow on top-left corner of substrate.
    vec2 tri = p.xz - vec2(-.495, .605);
    float arrow = max(-tri.x - tri.y, max(tri.x - .066, tri.y - .066));
    add(hit, max(arrow, abs(p.y + .007) - .003), MARK);

    // Two rows of plated test vias between the lid and the alignment notches.
    vec2 via = vec2(abs(p.x) - .569, abs(p.z) - .47);
    via.y -= .042 * clamp(round(via.y / .042), -3., 3.);
    add(hit, max(abs(length(via) - .008) - .003, abs(p.y + .008) - .002), PADGOLD);

    // Subtle perimeter gold test pads along top substrate margin (authentic Alder Lake layout).
    for (int i = -3; i <= 3; i++) {
        float px = float(i) * .115;
        add(hit, max(length(p.xz - vec2(px, -.655)) - .015, abs(p.y + .007) - .0025), PADGOLD);
    }

    // 2. Underside LGA1700 gold land-grid array with authentic recessed center capacitor island.
    float padArea = rounded(p.xz, vec2(.545, .665), .020);
    float padCut = rounded(p.xz, vec2(.168, .235), .018);
    add(hit, max(max(padArea, -padCut), abs(p.y + .053) - .004), PADS);

    // Authentic multi-row MLCC decoupling capacitors inside underside center hollow.
    if (p.y < -.038 && abs(p.x) < .162 && abs(p.z) < .228) {
        vec2 g = vec2(mod(p.x + .026, .052) - .026, mod(p.z + .022, .044) - .022);
        add(hit, box3(vec3(g.x, p.y + .060, g.y), vec3(.014, .009, .009), .0025), CAP);
        add(hit, box3(vec3(abs(g.x) - .011, p.y + .060, g.y), vec3(.004, .0095, .0095), .001), SOLDER);
    }
    // Underside gold fiducial dots.
    float fid = length(vec2(abs(p.x) - .46, p.z + .56)) - .022;
    add(hit, max(fid, abs(p.y + .054) - .003), MARK);

    // 3. Slim, precision-stepped nickel-plated copper IHS with authentic LGA1700 ILM shoulder wings.
    float bead = box3(p + vec3(0., .006, 0.), vec3(.498, .005, .616), .036);
    add(hit, bead, CORE);

    float baseFlange = box3(p - vec3(0., .007, 0.), vec3(.490, .016, .608), .038);
    // Authentic gently chamfered rectangular top cap (slim realistic height!).
    float mainCap = box3(p - vec3(0., .044, 0.), vec3(.428, .034, .556), .040);
    // Tapered bevel transition between flange and main IHS cap.
    float bevelWall = max(abs(p.x) - .472 + max(0., p.y - .014) * .72,
                          abs(p.z) - .592 + max(0., p.y - .014) * .58);
    mainCap = max(mainCap, bevelWall);
    // Center ILM clamping ears on left and right edges of IHS.
    float ears = box3(vec3(abs(p.x) - .478, p.y - .011, p.z), vec3(.062, .016, .155), .014);
    add(hit, min(baseFlange, min(mainCap, ears)), IHS);

    // 4. Precision SMD ceramic capacitor banks with tin-silver solder end-caps along substrate flanks.
    for (int i = -4; i <= 4; i++) {
        if (abs(i) <= 1) continue; // Clear space beside ILM clamping wings.
        float cz = float(i) * .118;
        vec3 capP = vec3(abs(p.x) - .542, p.y + .001, p.z - cz);
        add(hit, box3(capP, vec3(.014, .010, .024), .003), CAP);
        add(hit, box3(vec3(capP.x, capP.y, abs(capP.z) - .020), vec3(.015, .011, .006), .0015), SOLDER);
    }
    for (int i = -2; i <= 2; i++) {
        vec3 botCap = vec3(p.x - float(i) * .105, p.y + .001, p.z - .656);
        add(hit, box3(botCap, vec3(.021, .010, .013), .003), CAP);
        add(hit, box3(vec3(abs(botCap.x) - .017, botCap.y, botCap.z), vec3(.005, .011, .014), .0015), SOLDER);
    }

    hit.x *= .86;
    return hit;
}

void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    // 1 = IHS, 2 = PCB & SMD, 3 = LGA gold pads.
    bool highlighted = (feature == 1. && id == IHS)
                    || (feature == 2. && (id == PCB || id == CAP || id == MARK || id == SOLDER || id == CORE || id == PADGOLD))
                    || (feature == 3. && id == PADS);
    if (highlighted) {
        base = mix(accent, vec3(1.), .32) * (.56 + .56 * light);
        shine = .45 * gloss + .68 * rim;
        return;
    }

    if (id == IHS) {
        // Satin brushed nickel-plated copper with ultra-crisp laser-etched typography.
        float brush = fract(sin(p.z * 310.) * 43758.5453) - .5;
        float etch = p.y > .068 ? ihsLaserEtch(p.xz) : 0.;
        // Subtle socket ILM clamp sheen on side tabs.
        float wear = (1. - smoothstep(0., .022, abs(abs(p.x) - .495))) * (1. - smoothstep(0., .15, abs(p.z)));
        vec3 nickel = vec3(.75, .765, .79) * (1. - .10 * wear) * (.48 + .78 * light + .03 * brush + .02 * grain);
        base = mix(nickel, vec3(.22, .235, .265), etch * .76);
        shine = mix(.82 * gloss + .54 * rim, .22 * gloss, etch);
    } else if (id == PCB) {
        // Authentic Intel 12th Gen dark teal-cyan fiberglass substrate with fine copper routing.
        float busX = smoothstep(.42, .5, abs(fract(p.x * 42.) - .5));
        float busZ = smoothstep(.42, .5, abs(fract(p.z * 42.) - .5));
        float radial = .5 + .5 * sin(length(p.xz) * 78.) * sin(atan(p.z, p.x) * 40.);
        float traces = max(max(busX, busZ) * .22, radial * .20);
        base = mix(vec3(.048, .195, .232), vec3(.085, .30, .35), traces) * (.48 + .78 * light + .05 * grain);
        shine = .32 * gloss + .34 * rim;
    } else if (id == PADS) {
        // High-density 1,700-pad LGA gold contact grid.
        // Separated land banks, with rounded nickel rims and a warmer contact face.
        vec2 cell = fract(abs(p.xz) * vec2(36., 37.)) - .5;
        float d = rounded(cell, vec2(.34, .38), .14);
        float bank = smoothstep(.003, .008, min(abs(p.x), abs(p.z)));
        float pad = bank * (1. - smoothstep(-.06, .04, d));
        base = mix(vec3(.05, .17, .20), vec3(.97, .78, .30), pad) * (.52 + .72 * light);
        shine = (.86 * gloss + .26 * smoothstep(-.15, -.04, d)) * pad + .36 * rim;
    } else if (id == CAP) {
        base = vec3(.56, .40, .22) * (.50 + .72 * light);
        shine = .46 * gloss + .26 * rim;
    } else if (id == SOLDER) {
        base = vec3(.78, .80, .84) * (.50 + .76 * light);
        shine = .84 * gloss + .48 * rim;
    } else if (id == CORE) {
        base = vec3(.045, .048, .054) * (.44 + .62 * light);
        shine = .14 * gloss + .16 * rim;
    } else if (id == MARK || id == PADGOLD) {
        base = vec3(.96, .79, .28) * (.58 + .58 * light);
        shine = .74 * gloss + .42 * rim;
    }
}
