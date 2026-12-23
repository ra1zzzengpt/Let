// Intel Core i5-12400F LGA1700 rectangular processor package.
// X = width, Y = thickness (+Y IHS top, -Y LGA pads), Z = length.
const float crop = .5, offsetY = 0.;
const float PCB = 1., IHS = 2., CAP = 3., PADS = 4., ETCH = 5., MARK = 6., SOLDER = 7., CORE = 8.;

float box3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.) + length(max(d, 0.)) - r;
}

// Crisp 5-row bitmap laser etching on the IHS: "i5" and subtle die barcode.
float ihsText(vec2 xz) {
    // "i5" centered near the front of the heat spreader.
    vec2 c = (xz - vec2(-.10, -.12)) / .028;
    float mark = 0.;
    if (c.x >= 0. && c.x < 7. && c.y >= 0. && c.y < 5.) {
        int col = int(c.x);
        int row = int(c.y);
        if (col == 0) {
            const int gi[5] = int[5](1, 0, 1, 1, 1);
            mark = float(gi[row]);
        } else if (col >= 2 && col < 5) {
            const int g5[5] = int[5](7, 1, 7, 4, 7);
            mark = float((g5[row] >> (col - 2)) & 1);
        }
    }
    // 2D data-matrix micro-code square in lower-left corner of IHS.
    vec2 q = (xz - vec2(-.25, .21)) / .020;
    if (q.x >= 0. && q.x < 6. && q.y >= 0. && q.y < 6.) {
        vec2 f = floor(q);
        float border = (f.x == 0. || f.y == 0. || (f.x == 5. && mod(f.y, 2.) == 0.) || (f.y == 5. && mod(f.x, 2.) == 0.)) ? 1. : 0.;
        float dots = step(.45, fract(sin(dot(f, vec2(12.989, 78.233))) * 43758.5453));
        mark = max(mark, max(border, dots));
    }
    return mark;
}

vec2 model(vec3 p) {
    // LGA1700 aspect (~37.5 x 45 mm).
    float pcb = box3(p + vec3(0., .046, 0.), vec3(.59, .036, .71), .018);
    // Authentic dual semicircular side alignment notches along long edges.
    float keyNotch = length(vec2(abs(p.x) - .59, abs(p.z) - .23)) - .038;
    pcb = max(pcb, -keyNotch);
    vec2 hit = vec2(pcb, PCB);

    // Thin copper/gold laminate edge reveal inside PCB bevel.
    add(hit, max(abs(pcb + .003) - .002, abs(p.y + .046) - .006), SOLDER);

    // Gold orientation triangle mark on top face of PCB corner.
    vec2 tri = p.xz - vec2(-.485, .595);
    float arrow = max(-tri.x - tri.y, max(tri.x - .072, tri.y - .072));
    add(hit, max(arrow, abs(p.y + .008) - .004), MARK);

    // Underside LGA1700 gold pad array with authentic recessed center capacitor cavity.
    float padArea = rounded(p.xz, vec2(.535, .655), .024);
    float padCut = rounded(p.xz, vec2(.155, .215), .022);
    add(hit, max(max(padArea, -padCut), abs(p.y + .082) - .005), PADS);

    // Micro MLCC capacitors inside the underside recessed island.
    if (p.y < -.06 && abs(p.x) < .16 && abs(p.z) < .22) {
        vec2 g = vec2(mod(p.x + .035, .07) - .035, mod(p.z + .028, .056) - .028);
        add(hit, box3(vec3(g.x, p.y + .092, g.y), vec3(.018, .010, .011), .003), CAP);
    }

    // Two large underside fiducial alignment triangles / pads.
    float fid = length(vec2(abs(p.x) - .45, p.z + .54)) - .026;
    add(hit, max(fid, abs(p.y + .084) - .004), MARK);

    // Stepped nickel-plated Integrated Heat Spreader (IHS) with ILM ears.
    float baseFlange = box3(p - vec3(0., .008, 0.), vec3(.488, .026, .608), .048);
    float mainCap = box3(p - vec3(0., .074, 0.), vec3(.418, .056, .558), .058);
    // Side mounting wings pressed down by the motherboard ILM bracket.
    float ears = box3(vec3(abs(p.x) - .468, p.y - .016, p.z), vec3(.064, .024, .168), .020);
    // Thin dark silicone adhesive bead where IHS meets PCB substrate.
    float bead = box3(p + vec3(0., .009, 0.), vec3(.495, .006, .614), .046);
    add(hit, bead, CORE);
    add(hit, min(baseFlange, min(mainCap, ears)), IHS);

    // Crisp etched geometric die frame & corner brackets on top of IHS.
    float topPlane = abs(p.y - .130) - .003;
    float frame = abs(rounded(p.xz, vec2(.30, .41), .032)) - .007;
    float bar1 = rounded(p.xz - vec2(0., -.24), vec2(.20, .013), .005);
    float bar2 = rounded(p.xz - vec2(.0, .07), vec2(.18, .010), .004);
    float bar3 = rounded(p.xz - vec2(.06, .24), vec2(.13, .009), .004);
    add(hit, max(min(frame, min(min(bar1, bar2), bar3)), topPlane), ETCH);

    // Rich perimeter SMD capacitors (ceramic body + silver end-caps) on both sides & corners.
    for (int i = -4; i <= 4; i++) {
        if (abs(i) == 1) continue; // Leave space near ILM clamping ears.
        float cz = float(i) * .115;
        vec3 capP = vec3(abs(p.x) - .536, p.y + .001, p.z - cz);
        add(hit, box3(capP, vec3(.018, .014, .027), .004), CAP);
        add(hit, box3(vec3(capP.x, capP.y, abs(capP.z) - .022), vec3(.019, .015, .007), .002), SOLDER);
    }
    // Additional miniature caps along top and bottom ledges.
    for (int i = -2; i <= 2; i++) {
        vec3 topCap = vec3(p.x - float(i) * .11, p.y + .001, abs(p.z) - .658);
        add(hit, box3(topCap, vec3(.024, .012, .016), .004), CAP);
    }

    hit.x *= .86;
    return hit;
}

void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    // 1 = IHS, 2 = PCB & SMD, 3 = LGA gold pads.
    bool highlighted = (feature == 1. && (id == IHS || id == ETCH))
                    || (feature == 2. && (id == PCB || id == CAP || id == MARK || id == SOLDER || id == CORE))
                    || (feature == 3. && id == PADS);
    if (highlighted) {
        base = mix(accent, vec3(1.), .32) * (.56 + .56 * light);
        shine = .45 * gloss + .68 * rim;
        return;
    }

    if (id == IHS) {
        float brush = fract(sin(p.z * 260.) * 43758.5453) - .5;
        float textMask = p.y > .118 ? ihsText(p.xz) : 0.;
        // Subtle clamping wear marks on the side ILM wings.
        float wear = smoothstep(.02, .0, abs(abs(p.x) - .49)) * smoothstep(.18, .0, abs(p.z)) * smoothstep(.05, .0, abs(p.y - .038));
        vec3 silver = vec3(.70, .72, .75) * (1. - .12 * wear) * (.44 + .78 * light + .035 * brush);
        base = mix(silver, vec3(.18, .20, .23), textMask * .82);
        shine = mix(.78 * gloss + .50 * rim, .20 * gloss, textMask);
    } else if (id == ETCH) {
        base = vec3(.22, .24, .27) * (.46 + .62 * light);
        shine = .25 * gloss + .20 * rim;
    } else if (id == PCB) {
        // Intel slate-teal multilayer PCB with radiating trace shimmer.
        float radial = .5 + .5 * sin(length(p.xz) * 70.) * sin(atan(p.z, p.x) * 36.);
        base = mix(vec3(.055, .185, .218), vec3(.09, .28, .32), radial * .24)
             * (.46 + .76 * light + .06 * grain);
        shine = .28 * gloss + .30 * rim;
    } else if (id == PADS) {
        vec2 g = fract(p.xz * 34.) - .5;
        float dotPad = 1. - smoothstep(.14, .26, length(g));
        base = mix(vec3(.06, .16, .18), vec3(.96, .77, .30), dotPad) * (.50 + .72 * light);
        shine = .82 * gloss * dotPad + .34 * rim;
    } else if (id == CAP) {
        base = vec3(.52, .38, .22) * (.48 + .72 * light);
        shine = .45 * gloss + .25 * rim;
    } else if (id == SOLDER) {
        base = vec3(.76, .78, .82) * (.48 + .76 * light);
        shine = .80 * gloss + .45 * rim;
    } else if (id == CORE) {
        base = vec3(.04, .042, .048) * (.42 + .62 * light);
        shine = .14 * gloss + .16 * rim;
    } else if (id == MARK) {
        base = vec3(.96, .79, .26) * (.58 + .55 * light);
        shine = .42 * gloss + .32 * rim;
    }
}
