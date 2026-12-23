// Micro-ATX Motherboard (Gigabyte H610M K DDR4 inspired detailed layout).
// X = width (rear I/O at -X), Y = vertical depth, Z = height (+Z component side).
const float crop = .5, offsetY = 0.;
const float PCB = 1., METAL = 2., SLOT = 3., DIMM = 4., SOCKET = 5.,
            DARK = 6., HEATSINK = 7., GOLD = 8., CAP = 9., AUDIO = 10., TRACE = 11.;

float box3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.) + length(max(d, 0.)) - r;
}

float cylZ(vec3 p, float r, float h, float bev) {
    return rounded(vec2(length(p.xy), p.z), vec2(r, h), bev);
}

vec2 model(vec3 p) {
    // micro-ATX board footprint.
    float board = box3(p + vec3(0., 0., .04), vec3(.75, .79, .024), .016);
    vec2 hit = vec2(board, PCB);

    // 1. LGA1700 CPU socket + sculpted ILM load plate + retention lever arm + Torx screw.
    float sockBase = box3(p - vec3(-.14, .29, .006), vec3(.218, .248, .028), .014);
    float sockInner = box3(p - vec3(-.14, .29, .024), vec3(.142, .172, .022), .010);
    add(hit, max(sockBase, -sockInner), SOCKET);
    // Corner retention tabs + top Torx load screw.
    add(hit, box3(p - vec3(-.14, .528, .022), vec3(.045, .028, .020), .006), METAL);
    add(hit, cylZ(p - vec3(-.14, .528, .036), .019, .008, .004), GOLD);
    // Fine dark LGA pin bed inside opening.
    add(hit, box3(p - vec3(-.14, .29, -.002), vec3(.132, .162, .012), .005), DARK);
    // Bent tension lever arm + looped latch handle along +X edge of socket.
    float arm = box3(p - vec3(.088, .29, .016), vec3(.011, .232, .011), .007);
    float armTip = box3(p - vec3(.112, .062, .018), vec3(.032, .012, .011), .006);
    add(hit, min(arm, armTip), METAL);
    // 4x CPU cooler mounting holes around the socket.
    vec2 cm = vec2(abs(p.x + .14) - .248, abs(p.y - .29) - .278);
    add(hit, max(abs(length(cm) - .022) - .009, abs(p.z + .016) - .008), METAL);

    // 2. Two detailed DDR4 DIMM slots with key divider & angled ejector latches.
    for (int i = 0; i < 2; i++) {
        float dx = .275 + float(i) * .115;
        float slotOuter = box3(p - vec3(dx, .29, .022), vec3(.032, .422, .054), .008);
        float slotWell = box3(p - vec3(dx, .29, .066), vec3(.013, .385, .038), .004);
        // Key divider bridge inside the slot well.
        float keyBridge = box3(p - vec3(dx, .25, .042), vec3(.015, .014, .022), .003);
        add(hit, min(max(slotOuter, -slotWell), keyBridge), DIMM);
        // Hinged locking latches on both ends.
        add(hit, box3(vec3(p.x - dx, abs(p.y - .29) - .434, p.z - .036), vec3(.027, .024, .046), .008), DARK);
    }

    // 3. Detailed Rear I/O tower stack along -X edge (PS/2, VGA/HDMI, USB3, RJ45, Audio).
    float io1 = box3(p - vec3(-.62, .50, .122), vec3(.118, .155, .148), .014);
    float io2 = box3(p - vec3(-.62, .22, .110), vec3(.118, .105, .134), .014);
    float io3 = box3(p - vec3(-.62, -.01, .092), vec3(.118, .092, .114), .012);
    // Subtle dark front port openings carved into the -X face of the I/O towers.
    float usbCut = box3(vec3(p.x + .735, mod(p.y + .035, .07) - .035, p.z - .11), vec3(.018, .022, .046), .004);
    float ioStack = min(io1, min(io2, io3));
    if (p.y > .08 && p.y < .62 && p.z > .02 && p.z < .22) {
        ioStack = max(ioStack, -usbCut);
    }
    add(hit, ioStack, METAL);
    // 3x vertical 3.5 mm audio jacks at the bottom of the rear I/O cluster.
    for (int i = 0; i < 3; i++) {
        float ay = -.16 - float(i) * .068;
        add(hit, rounded(vec2(length(p.yz - vec2(ay, .035)), p.x + .67), vec2(.024, .062), .006), i == 1 ? AUDIO : DARK);
    }

    // 4. 6+1+1 VRM power stages (chokes + polymer caps + DrMOS packages).
    for (int i = 0; i < 5; i++) {
        float cy = .12 + float(i) * .096;
        add(hit, box3(p - vec3(-.425, cy, .018), vec3(.042, .038, .038), .008), DARK);
        add(hit, box3(p - vec3(-.488, cy, -.005), vec3(.018, .026, .012), .003), SLOT);
        add(hit, cylZ(p - vec3(-.355, cy, .016), .023, .034, .006), CAP);
    }
    for (int i = 0; i < 4; i++) {
        float cx = -.32 + float(i) * .108;
        add(hit, box3(p - vec3(cx, .625, .018), vec3(.038, .042, .038), .008), DARK);
        add(hit, cylZ(p - vec3(cx, .555, .014), .021, .030, .006), CAP);
    }
    // 8-pin EPS CPU power header (top-left).
    float eps = box3(p - vec3(-.58, .70, .028), vec3(.098, .048, .052), .008);
    float epsWell = box3(p - vec3(-.58, .70, .068), vec3(.082, .034, .028), .004);
    add(hit, max(eps, -epsWell), DARK);

    // 5. Steel-reinforced PCIe x16 slot + quick-release latch + PCIe x1 + M.2 NVMe slot.
    float pcie16Outer = box3(p - vec3(-.12, -.24, .020), vec3(.405, .036, .046), .008);
    float pcie16Well = box3(p - vec3(-.12, -.24, .056), vec3(.370, .012, .032), .004);
    add(hit, max(pcie16Outer, -pcie16Well), METAL);
    // Gold contact pins peeking inside PCIe x16 slot.
    add(hit, box3(p - vec3(-.12, -.24, .032), vec3(.360, .005, .016), .001), GOLD);
    // Quick-release latch tab at right end of PCIe x16 slot.
    add(hit, box3(p - vec3(.312, -.24, .024), vec3(.028, .048, .034), .008), DARK);
    // PCIe x1 slot below.
    float pcie1 = box3(p - vec3(-.34, -.46, .016), vec3(.145, .028, .040), .006);
    add(hit, pcie1, SLOT);
    // M.2 NVMe connector & 3 brass standoff mounting points (2242/2260/2280).
    add(hit, box3(p - vec3(.19, -.072, .012), vec3(.032, .092, .026), .006), SLOT);
    for (int i = 0; i < 3; i++) {
        float sx = -.01 - float(i) * .125;
        add(hit, cylZ(p - vec3(sx, -.072, .002), .017, .016, .004), GOLD);
    }

    // 6. Sculpted H610 chipset brushed aluminum heatsink with stepped channels.
    float hs = box3(p - vec3(.44, -.44, .030), vec3(.185, .205, .048), .016);
    float groove = abs(mod(p.y + .03, .052) - .026) - .011;
    hs = max(hs, min(-groove, p.z - .054));
    add(hit, hs, HEATSINK);
    // Decorative diagonal accent badge on the chipset heatsink top.
    add(hit, box3(p - vec3(.44, -.44, .078), vec3(.11, .022, .005), .003), TRACE);

    // 7. Silver CR2032 CMOS coin battery & plastic holder + audio capacitors.
    add(hit, cylZ(p - vec3(.08, -.54, .006), .098, .024, .006), DARK);
    add(hit, cylZ(p - vec3(.08, -.54, .022), .078, .012, .005), METAL);
    // 4x gold audio electrolytic capacitors along bottom-left audio isolation path.
    for (int i = 0; i < 4; i++) {
        add(hit, cylZ(p - vec3(-.62, -.34 - float(i) * .082, .012), .024, .028, .006), GOLD);
    }
    // Glowing subtle audio isolation groove trace.
    float audioLine = box3(p - vec3(-.545, -.48, -.016), vec3(.008, .28, .003), .002);
    add(hit, audioLine, TRACE);

    // 8. 24-pin ATX header + 4x SATA III ports + Super I/O chip + 4-pin fan header.
    float atx24 = box3(p - vec3(.63, .22, .024), vec3(.052, .258, .048), .008);
    float atxWell = box3(p - vec3(.63, .22, .062), vec3(.036, .238, .024), .004);
    add(hit, max(atx24, -atxWell), DARK);
    for (int i = 0; i < 2; i++) {
        add(hit, box3(p - vec3(.64, -.12 - float(i) * .12, .016), vec3(.062, .052, .040), .006), SLOT);
    }
    // Flat Super I/O controller chip (bottom-left center).
    add(hit, box3(p - vec3(-.22, -.62, -.005), vec3(.068, .068, .012), .004), DARK);
    // Bottom front-panel / USB pin headers.
    add(hit, box3(p - vec3(.22, -.715, .002), vec3(.14, .028, .022), .004), DARK);
    add(hit, box3(p - vec3(-.42, -.715, .002), vec3(.08, .028, .022), .004), DARK);

    // 9. 8x brass-ringed standoff mounting holes (corners + mid-edges).
    vec2 mCorner = vec2(abs(p.x) - .67, abs(p.y) - .705);
    add(hit, max(abs(length(mCorner) - .035) - .014, abs(p.z + .016) - .008), GOLD);
    vec2 mMid = vec2(abs(p.x) - .67, p.y - .04);
    add(hit, max(abs(length(mMid) - .032) - .013, abs(p.z + .016) - .008), GOLD);

    hit.x *= .84;
    return hit;
}

void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    // 1 = CPU socket, 2 = DIMM slots, 3 = PCIe x16 & M.2, 4 = VRM & chipset, 5 = I/O & SATA.
    bool highlighted = (feature == 1. && id == SOCKET)
                    || (feature == 2. && id == DIMM)
                    || (feature == 3. && ((id == METAL && p.y < -.15 && p.x > -.55) || (id == SLOT && p.y > -.15 && p.x < .4)))
                    || (feature == 4. && (id == HEATSINK || id == CAP || (id == DARK && p.x < -.1 && p.y > .0)))
                    || (feature == 5. && ((id == METAL && p.x < -.48) || (id == SLOT && p.x > .5) || id == AUDIO));
    if (highlighted) {
        base = mix(accent, vec3(1.), .32) * (.56 + .56 * light);
        shine = .45 * gloss + .68 * rim;
        return;
    }

    if (id == TRACE) {
        base = mix(accent, vec3(1.), .25) * (.82 + .35 * light);
        shine = .55 * gloss + .62 * rim;
    } else if (id == AUDIO) {
        base = vec3(.22, .68, .38) * (.50 + .72 * light);
        shine = .35 * gloss + .30 * rim;
    } else if (id == PCB) {
        // Dense copper routing shimmer under dark matte charcoal solder mask.
        float busX = smoothstep(.40, .5, abs(fract(p.x * 26.) - .5));
        float busY = smoothstep(.40, .5, abs(fract(p.y * 26.) - .5));
        float diag = smoothstep(.42, .5, abs(fract((p.x + p.y) * 18.) - .5));
        float silk = (p.x < -.48 && p.y < -.28) ? diag * .45 : max(busX, busY) * .28;
        base = mix(vec3(.065, .070, .078), vec3(.12, .135, .15), silk)
             * (.45 + .78 * light + .05 * grain);
        shine = .22 * gloss + .28 * rim;
    } else if (id == METAL) {
        float brush = fract(sin(p.y * 190.) * 43758.5453) - .5;
        base = vec3(.62, .64, .68) * (.44 + .78 * light + .045 * brush);
        shine = .76 * gloss + .50 * rim;
    } else if (id == HEATSINK) {
        float brush = fract(sin(p.x * 180.) * 43758.5453) - .5;
        base = vec3(.34, .36, .40) * (.44 + .80 * light + .05 * brush);
        shine = .66 * gloss + .48 * rim;
    } else if (id == SOCKET) {
        base = vec3(.46, .48, .52) * (.42 + .78 * light);
        shine = .60 * gloss + .44 * rim;
    } else if (id == DIMM || id == SLOT) {
        base = vec3(.105, .11, .122) * (.46 + .76 * light);
        shine = .26 * gloss + .28 * rim;
    } else if (id == DARK) {
        base = vec3(.062, .066, .074) * (.44 + .72 * light);
        shine = .20 * gloss + .22 * rim;
    } else if (id == CAP) {
        // Brushed aluminum solid polymer cap with dark polarity band.
        float band = step(.35, fract(p.y * 8.));
        base = mix(vec3(.20, .34, .58), vec3(.74, .76, .80), band) * (.44 + .76 * light);
        shine = .78 * gloss + .46 * rim;
    } else if (id == GOLD) {
        base = vec3(.94, .74, .28) * (.48 + .74 * light);
        shine = .78 * gloss + .50 * rim;
    }
}
