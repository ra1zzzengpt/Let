// Micro-ATX Motherboard (Gigabyte H610M K DDR4 — Ultra Durable detailed layout).
// X = width (rear I/O at -X), Y = height, Z = component elevation (+Z front).
const float crop = .5, offsetY = 0.;
const float PCB = 1., METAL = 2., SLOT = 3., DIMM = 4., SOCKET = 5.,
            DARK = 6., HEATSINK = 7., GOLD = 8., CAP = 9., AUDIO = 10.,
            TRACE = 11., USBBLUE = 12., CHOKE = 13., AUDIO_PINK = 14., AUDIO_BLUE = 15., CONTACTS = 16.;

float box3(vec3 p, vec3 b, float r) {
    vec3 d = abs(p) - b + r;
    return min(max(d.x, max(d.y, d.z)), 0.) + length(max(d, 0.)) - r;
}

float cylZ(vec3 p, float r, float h, float bev) {
    return rounded(vec2(length(p.xy), p.z), vec2(r, h), bev);
}

vec2 model(vec3 p) {
    // 1. Compact micro-ATX board footprint (~22.6 x 19.5 cm).
    float board = box3(p + vec3(0., 0., .040), vec3(.745, .790, .022), .014);
    // Drill through the laminate, leaving the annular copper pads intact.
    vec2 cm = vec2(abs(p.x + .13) - .248, abs(p.y - .29) - .278);
    vec2 mCorner = vec2(abs(p.x) - .67, abs(p.y) - .705);
    vec2 mMid = vec2(abs(p.x) - .67, p.y - .04);
    float bore = min(length(cm) - .013, min(length(mCorner) - .021, length(mMid) - .019));
    vec2 hit = vec2(max(board, -bore), PCB);

    // 2. LGA1700 CPU socket + sculpted stamped-steel ILM load plate + Torx screw + wire lever.
    float sockFrame = box3(p - vec3(-.13, .29, .004), vec3(.222, .252, .026), .012);
    float sockWindow = box3(p - vec3(-.13, .29, .024), vec3(.140, .172, .024), .009);
    add(hit, max(sockFrame, -sockWindow), SOCKET);
    // Raised steel ILM spring shoulders framing the CPU opening.
    float shoulderL = box3(p - vec3(-.288, .29, .022), vec3(.026, .185, .016), .006);
    float shoulderR = box3(p - vec3(.028, .29, .022), vec3(.026, .185, .016), .006);
    add(hit, min(shoulderL, shoulderR), METAL);
    // Top latch tab + bottom hinge + Torx T20 load screw.
    add(hit, box3(p - vec3(-.13, .534, .022), vec3(.048, .028, .020), .006), METAL);
    add(hit, cylZ(p - vec3(-.13, .534, .037), .018, .008, .004), GOLD);
    add(hit, box3(p - vec3(-.13, .046, .018), vec3(.062, .024, .016), .005), METAL);
    // Recessed LGA1700 contact pin bed inside the socket opening.
    add(hit, box3(p - vec3(-.13, .29, -.004), vec3(.132, .162, .010), .004), CONTACTS);
    // Bent stainless tension lever arm + hooked finger handle along +X edge.
    float arm = box3(p - vec3(.096, .29, .018), vec3(.010, .238, .010), .006);
    float armHook = box3(p - vec3(.122, .056, .020), vec3(.034, .012, .010), .005);
    add(hit, min(arm, armHook), METAL);
    // 4x LGA1700 cooler mounting holes with silver tin rings.
    add(hit, max(abs(length(cm) - .022) - .009, abs(p.z + .018) - .007), METAL);

    // 3. Two DDR4 DIMM slots with key divider, internal gold contacts & dual latches.
    for (int i = 0; i < 2; i++) {
        float dx = .282 + float(i) * .118;
        float slotOuter = box3(p - vec3(dx, .29, .024), vec3(.032, .426, .054), .007);
        float slotWell = box3(p - vec3(dx, .29, .068), vec3(.013, .390, .038), .004);
        float keyBridge = box3(p - vec3(dx, .248, .042), vec3(.015, .014, .024), .003);
        add(hit, min(max(slotOuter, -slotWell), keyBridge), DIMM);
        add(hit, box3(p - vec3(dx, .29, .034), vec3(.004, .375, .014), .001), GOLD);
        // Sculpted ejector latches at both ends of each DIMM slot.
        add(hit, box3(vec3(p.x - dx, abs(p.y - .29) - .438, p.z - .038), vec3(.028, .024, .046), .007), DARK);
    }

    // 4. Authentic Gigabyte H610M K Rear I/O Cluster (PS/2, HDMI, USB 3.2 blue, USB 2.0, RJ45, 3x Audio).
    float io1 = box3(p - vec3(-.615, .52, .118), vec3(.122, .135, .142), .012);
    float io2 = box3(p - vec3(-.615, .26, .110), vec3(.122, .112, .134), .012);
    float io3 = box3(p - vec3(-.615, .02, .098), vec3(.122, .098, .122), .012);
    float ioStack = min(io1, min(io2, io3));
    // Carve real dark port openings on the -X face of the stainless rear I/O cages.
    if (p.x < -.69 && p.y > -.06 && p.y < .64 && p.z > .02 && p.z < .22) {
        float cut = box3(vec3(p.x + .735, mod(p.y + .04, .08) - .04, p.z - .11), vec3(.022, .025, .050), .004);
        ioStack = max(ioStack, -cut);
    }
    add(hit, ioStack, METAL);
    // Blue USB 3.2 tongue peeking inside middle rear I/O cage.
    add(hit, box3(p - vec3(-.722, .26, .112), vec3(.012, .016, .042), .002), USBBLUE);
    // 3x color-coded 3.5 mm audio jacks (blue line-in, green line-out, pink mic-in).
    for (int i = 0; i < 3; i++) {
        float ay = -.145 - float(i) * .068;
        float mat = i == 0 ? AUDIO_BLUE : (i == 1 ? AUDIO : AUDIO_PINK);
        add(hit, rounded(vec2(length(p.yz - vec2(ay, .038)), p.x + .665), vec2(.025, .064), .006), mat);
    }

    // 5. Authentic 6+1+1 Naked Hybrid Digital VRM (no VRM heatsink, just like real H610M K DDR4!).
    // Left column (5 stages): ferrite R47 cube chokes + black DrMOS MOSFETs + solid polymer caps.
    for (int i = 0; i < 5; i++) {
        float cy = .11 + float(i) * .096;
        add(hit, box3(p - vec3(-.425, cy, .018), vec3(.042, .038, .038), .007), CHOKE);
        add(hit, box3(p - vec3(-.492, cy, -.006), vec3(.020, .026, .011), .003), DARK);
        add(hit, cylZ(p - vec3(-.352, cy, .017), .023, .036, .006), CAP);
    }
    // Top row (4 stages): chokes + MOSFETs + solid polymer caps.
    for (int i = 0; i < 4; i++) {
        float cx = -.31 + float(i) * .108;
        add(hit, box3(p - vec3(cx, .628, .018), vec3(.038, .042, .038), .007), CHOKE);
        add(hit, box3(p - vec3(cx, .692, -.006), vec3(.026, .018, .011), .003), DARK);
        add(hit, cylZ(p - vec3(cx, .556, .015), .021, .032, .006), CAP);
    }
    // 8-pin ATX 12V EPS CPU power header (top-left).
    float eps = box3(p - vec3(-.585, .705, .028), vec3(.098, .048, .052), .007);
    float epsWell = box3(p - vec3(-.585, .705, .068), vec3(.082, .034, .028), .004);
    add(hit, max(eps, -epsWell), DARK);

    // 6. Ultra Durable Steel-Reinforced PCIe 4.0 x16 + quick-release latch + PCIe x1 + M.2 NVMe.
    float pcie16Outer = box3(p - vec3(-.12, -.245, .022), vec3(.410, .038, .048), .007);
    float pcie16Well = box3(p - vec3(-.12, -.245, .058), vec3(.375, .013, .032), .004);
    add(hit, max(pcie16Outer, -pcie16Well), METAL);
    add(hit, box3(p - vec3(-.12, -.245, .033), vec3(.365, .005, .016), .001), GOLD);
    // Quick-release wing latch at right end of PCIe x16.
    add(hit, box3(p - vec3(.318, -.245, .026), vec3(.030, .050, .036), .008), DARK);
    // PCIe 3.0 x1 slot below.
    float pcie1Outer = box3(p - vec3(-.34, -.465, .017), vec3(.148, .028, .040), .006);
    float pcie1Well = box3(p - vec3(-.34, -.465, .048), vec3(.126, .010, .024), .003);
    add(hit, max(pcie1Outer, -pcie1Well), SLOT);
    // M.2 PCIe 3.0 x4 slot between CPU and PCIe x16 + 3 brass standoffs (2242/2260/2280).
    add(hit, box3(p - vec3(.195, -.072, .013), vec3(.032, .094, .028), .006), SLOT);
    for (int i = 0; i < 3; i++) {
        float sx = -.01 - float(i) * .125;
        add(hit, cylZ(p - vec3(sx, -.072, .002), .017, .017, .004), GOLD);
    }

    // 7. Sculpted brushed-aluminum Gigabyte H610 passive chipset heatsink with milled cooling channels & push-pins.
    float hs = box3(p - vec3(.445, -.445, .030), vec3(.188, .202, .046), .014);
    // Stepped diagonal top chamfer & parallel milled aluminum cooling fins.
    float finCut = abs(mod(p.y + .026, .048) - .024) - .010;
    hs = max(hs, min(-finCut, p.z - .052));
    add(hit, hs, HEATSINK);
    // Brushed metallic brand strip across the center of the chipset block + 2 diagonal push-pins.
    add(hit, box3(p - vec3(.445, -.445, .076), vec3(.135, .034, .005), .003), METAL);
    add(hit, box3(p - vec3(.445, -.445, .080), vec3(.095, .009, .003), .002), TRACE);
    add(hit, cylZ(p - vec3(.31, -.31, .048), .018, .030, .005), METAL);
    add(hit, cylZ(p - vec3(.58, -.58, .048), .018, .030, .005), METAL);

    // 8. CR2032 silver CMOS coin battery + spring clip, Realtek audio chip & Nichicon gold caps.
    add(hit, cylZ(p - vec3(.085, -.545, .006), .098, .024, .006), DARK);
    add(hit, cylZ(p - vec3(.085, -.545, .022), .078, .012, .005), METAL);
    add(hit, box3(p - vec3(.165, -.545, .028), vec3(.022, .020, .007), .003), METAL);
    // 4x Nichicon gold audio electrolytic capacitors + Realtek ALC897 codec chip.
    for (int i = 0; i < 4; i++) {
        add(hit, cylZ(p - vec3(-.62, -.34 - float(i) * .082, .013), .024, .030, .006), GOLD);
    }
    add(hit, box3(p - vec3(-.59, -.685, -.005), vec3(.042, .042, .010), .003), DARK);
    // Glowing subtle audio noise-guard isolation trace.
    add(hit, box3(p - vec3(-.545, -.48, -.016), vec3(.007, .29, .003), .002), TRACE);

    // 9. 24-pin ATX header + 2x SATA 6Gb/s ports + USB 3.2 header + Super I/O + bottom pin headers.
    float atx24 = box3(p - vec3(.63, .22, .024), vec3(.052, .258, .048), .007);
    float atxWell = box3(p - vec3(.63, .22, .062), vec3(.036, .238, .024), .004);
    add(hit, max(atx24, -atxWell), DARK);
    // Blue USB 3.2 Gen 1 internal header right below 24-pin ATX.
    add(hit, box3(p - vec3(.63, -.095, .020), vec3(.044, .078, .040), .006), USBBLUE);
    // 2x SATA III 6Gb/s ports along lower-right edge.
    for (int i = 0; i < 2; i++) {
        add(hit, box3(p - vec3(.645, -.245 - float(i) * .115, .016), vec3(.058, .048, .038), .006), SLOT);
    }
    // Super I/O QFP controller chip + 4-pin Smart Fan headers + front-panel headers.
    add(hit, box3(p - vec3(-.22, -.625, -.005), vec3(.070, .070, .012), .004), DARK);
    add(hit, box3(p - vec3(.22, -.715, .004), vec3(.14, .026, .024), .004), DARK);
    add(hit, box3(p - vec3(-.42, -.715, .004), vec3(.085, .026, .024), .004), DARK);
    // Tiny brass pins peeking out of front-panel & fan headers.
    if (p.y < -.68 && p.z > .005 && p.x > -.50 && p.x < .36) {
        add(hit, box3(vec3(mod(p.x + .016, .032) - .016, p.y + .715, p.z - .018), vec3(.004, .004, .014), .001), GOLD);
    }

    // Brass rings around the six chassis standoffs.
    add(hit, max(abs(length(mCorner) - .034) - .013, abs(p.z + .018) - .007), GOLD);
    add(hit, max(abs(length(mMid) - .031) - .012, abs(p.z + .018) - .007), GOLD);

    hit.x *= .82;
    return hit;
}

void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    // 1 = CPU socket, 2 = DIMM slots, 3 = PCIe x16 & M.2, 4 = VRM & chipset, 5 = I/O & SATA.
    bool highlighted = (feature == 1. && (id == SOCKET || id == CONTACTS))
                    || (feature == 2. && id == DIMM)
                    || (feature == 3. && ((id == METAL && p.y < -.15 && p.x > -.55) || (id == SLOT && p.y > -.15 && p.x < .4)))
                    || (feature == 4. && (id == HEATSINK || id == CAP || id == CHOKE))
                    || (feature == 5. && ((id == METAL && p.x < -.48) || (id == SLOT && p.x > .5) || id == AUDIO || id == AUDIO_BLUE || id == AUDIO_PINK || id == USBBLUE));
    if (highlighted) {
        base = mix(accent, vec3(1.), .32) * (.56 + .56 * light);
        shine = .45 * gloss + .68 * rim;
        return;
    }

    if (id == CONTACTS) {
        vec2 q = abs(p.xy - vec2(-.13, .29));
        float land = 1. - smoothstep(.22, .44, length(fract(q * 70.) - .5));
        float bed = smoothstep(.0, .009, max(q.x - .044, q.y - .052));
        base = mix(vec3(.09), vec3(.96, .76, .35), land * bed) * (.5 + .72 * light);
        shine *= land * bed;
    } else if (id == TRACE) {
        base = mix(accent, vec3(1.), .25) * (.86 + .34 * light);
        shine = .58 * gloss + .64 * rim;
    } else if (id == AUDIO) {
        base = vec3(.22, .72, .40) * (.52 + .72 * light);
        shine = .38 * gloss + .32 * rim;
    } else if (id == AUDIO_PINK) {
        base = vec3(.86, .42, .56) * (.52 + .72 * light);
        shine = .38 * gloss + .32 * rim;
    } else if (id == AUDIO_BLUE) {
        base = vec3(.26, .54, .88) * (.52 + .72 * light);
        shine = .38 * gloss + .32 * rim;
    } else if (id == USBBLUE) {
        base = vec3(.14, .44, .82) * (.48 + .74 * light);
        shine = .34 * gloss + .30 * rim;
    } else if (id == PCB) {
        // Matte black-charcoal Gigabyte PCB with crisp copper routing buses & subtle white Ultra Durable geometric lines.
        float busX = smoothstep(.40, .5, abs(fract(p.x * 34.) - .5));
        float busY = smoothstep(.40, .5, abs(fract(p.y * 34.) - .5));
        float diag = smoothstep(.42, .5, abs(fract((p.x + p.y) * 24.) - .5));
        float silkLine1 = (1. - smoothstep(.002, .008, abs((p.x - .15) * .6 + (p.y + .30)))) * step(-.45, p.x) * step(p.x, .35);
        float silkLine2 = (1. - smoothstep(.002, .007, abs((p.x - .18) * .6 + (p.y + .36)))) * step(-.42, p.x) * step(p.x, .32);
        float traceMask = max(max(busX, busY) * .34, diag * .26);
        vec3 mask = mix(vec3(.082, .088, .100), vec3(.175, .185, .205), traceMask);
        base = mix(mask, vec3(.58, .60, .66), max(silkLine1, silkLine2) * .48) * (.50 + .78 * light + .045 * grain);
        shine = .28 * gloss + .34 * rim;
    } else if (id == METAL) {
        float brush = fract(sin(p.y * 210.) * 43758.5453) - .5;
        base = vec3(.68, .70, .74) * (.46 + .80 * light + .04 * brush);
        shine = .80 * gloss + .54 * rim;
        vec2 coin = abs(p.xy - vec2(.085, -.545));
        if (length(coin) < .078 && p.z > .031) {
            float mark = min(abs(length(coin) - .066) - .002,
                             max(min(coin.x, coin.y) - .004, max(coin.x, coin.y) - .023));
            base *= .35 + .65 * smoothstep(-.001, .002, mark);
        }
    } else if (id == HEATSINK) {
        float brush = fract(sin(p.x * 200.) * 43758.5453) - .5;
        base = vec3(.42, .44, .48) * (.48 + .80 * light + .05 * brush);
        shine = .72 * gloss + .52 * rim;
    } else if (id == SOCKET) {
        base = vec3(.52, .54, .58) * (.44 + .78 * light);
        shine = .64 * gloss + .46 * rim;
    } else if (id == CHOKE) {
        // Matte ferrite alloy inductor cube with slightly lighter chamfered top mark.
        float topEdge = smoothstep(.048, .056, p.z);
        base = mix(vec3(.18, .19, .21), vec3(.34, .36, .39), topEdge * .45) * (.48 + .76 * light + .04 * grain);
        shine = .32 * gloss + .30 * rim;
    } else if (id == DIMM || id == SLOT) {
        base = vec3(.12, .126, .140) * (.48 + .76 * light);
        shine = .30 * gloss + .32 * rim;
    } else if (id == DARK) {
        base = vec3(.072, .076, .086) * (.46 + .72 * light);
        shine = .22 * gloss + .24 * rim;
    } else if (id == CAP) {
        // Japanese solid polymer aluminum capacitor with crisp blue polarity crescent.
        float band = step(.36, fract(p.y * 10.));
        base = mix(vec3(.18, .38, .68), vec3(.78, .80, .84), band) * (.48 + .78 * light);
        shine = .82 * gloss + .50 * rim;
    } else if (id == GOLD) {
        base = vec3(.96, .76, .28) * (.50 + .74 * light);
        shine = .82 * gloss + .52 * rim;
    }
}
