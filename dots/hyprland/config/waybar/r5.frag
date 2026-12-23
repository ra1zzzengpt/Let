// R5 Ultra: 61 x 119.5 x 36.3 mm. Nose at -Z, left thumb at -X.
const float crop = .5, offsetY = 0.;
const float DARK = 1., FOOT = 2., LENS = 3., SHELL = 4., WHEEL = 5., BACK = 6., FORWARD = 7.;

// Intersect three sets of ribs spaced at sixty degrees. Offset each family
// through the same vertex so six triangular cutouts meet at each junction.
float lattice(vec2 q) {
    vec3 ribs = vec3(q.x, .5*q.x + .866025*q.y, .5*q.x - .866025*q.y);
    ribs = abs(mod(ribs + .071, .142) - .071);
    return min(ribs.x, min(ribs.y, ribs.z)) - .018;
}

// A shallow slope to the click plates and a much steeper palm end.
float crown(float z) {
    float d = z - .165;
    float back = max(d, 0.);
    return .318 - .315*d*d - .89*back*back*back*back;
}

vec2 model(vec3 p) {
    float x = abs(p.x), z = p.z;
    float rear = max(z - .48, 0.);
    float nose = min(z + .68, 0.);
    float waist = .51 - .043 * exp(-10.*(z+.05)*(z+.05));
    float wall = (length(vec3(x, rear, 1.60*nose)) - waist) * (1. - .36*smoothstep(0., .22, -nose));
    float top = crown(z);
    // Normalize the steeper rear slope so rays cannot step through the thin shell.
    float slope = .63*(z-.165) + 3.56*pow(max(z-.165,0.),3.);
    float roof = (p.y - top + .38*x*x) * inversesqrt(1.+slope*slope+.58*x*x);
    // Roll the shoulder deep into the flanks, tapering to a much thinner lip
    // at the front. The bottom edge turns under the shell into the base.
    float radius = mix(.084, .315, smoothstep(-.86, .16, z));
    radius = min(radius, max(.06, .78*(top+.22)));
    float skin = rounded(vec2(wall, roof) + 1., vec2(1.), radius);
    float bottom = -p.y-.282;
    skin = rounded(vec2(skin,bottom)+1.,vec2(1.),.048);
    float upper = max(skin, -skin-.029);

    // Follow the curvature instead of projecting a flat grille onto the back.
    vec2 wrap = vec2(x, z-.04) + vec2(.64*x*x*x, .68*rear*rear);
    float shoulder = -roof;
    float cut = lattice(wrap);
    float side = lattice(vec2(z+.05, p.y));
    float rail = shoulder - .103;
    float holes = max(cut, rail+.016);
    holes = min(holes, max(side, -rail+.016));
    float frontPlate = min(-z-.46-.34*x, .44-x);
    float rim = min(p.y+.224, z+.78);
    float thumb = rounded(vec2(z+.225,p.y-.058-.24*(z+.225)),vec2(.295,.078),.038);
    if (p.x < -.32) rim = min(rim, thumb);
    upper = max(upper, min(holes, min(-frontPlate, rim)));

    // Separate floating switches and a channel open to the front of the wheel.
    float well = rounded(vec2(x,z+.806),vec2(.084,.35),.022);
    float seam = min(abs(z+.135)-.009, max(x-.007,z+.135));
    float border = rounded(vec2(x,z+.67),vec2(.407-.047*z,.535),.036);
    seam = min(seam, abs(border)-.008);
    upper = max(upper, min(.07-shoulder, -min(well,seam)));
    vec2 hit = vec2(upper, SHELL);
    add(hit, max(skin+.061, well < .04 ? p.y+.084 : -1.), DARK);
    add(hit, max(wall+.024,abs(p.y+.275)-.012), DARK);
    // Knurled scroll wheel and the two separate thumb paddles.
    vec2 wheel = p.yz - vec2(.02,-.615);
    float ridges = cos(atan(wheel.x,wheel.y)*43.)*.004;
    add(hit, rounded(vec2(x,length(wheel)),vec2(.061,.191+ridges),.013),WHEEL);
    for (int i=0; i<2; ++i) {
        vec3 q = p - vec3(-.468,.081-.055*float(i),-.102-.244*float(i));
        q.y -= (.15+.16*float(i))*q.z;
        q.x -= .22*q.y;
        add(hit, rounded(vec2(rounded(q.yz,vec2(.042,.112),.019), q.x)+vec2(1.,0.),
                         vec2(1.,.036),.012), BACK+float(i));
    }
    // Feet, optical sensor, underside DPI and connection selectors, USB socket.
    add(hit, max(wall+.056, max(.59-abs(z),abs(p.y+.29)-.009)), FOOT);
    add(hit, max(rounded(p.xz,vec2(.105,.156),.086),abs(p.y+.289)-.008), FOOT);
    add(hit, max(length(p.xz)-.052,abs(p.y+.298)-.004), LENS);
    add(hit, max(length(p.xz-vec2(.226,.0))-.05,abs(p.y+.293)-.014), FOOT);
    add(hit, max(rounded(p.xz+vec2(.226,.02),vec2(.04,.081),.017),abs(p.y+.293)-.014),FOOT);
    add(hit, max(rounded(vec2(x,p.y+.184),vec2(.095,.038),.028),abs(z+.942)-.042),DARK);
    // A conservative step around the scroll port and the curled rear rim.
    hit.x *= .75;
    return hit;
}

// Gold transfer on the black edition. The triangular outlines echo the grille.
float triangle(vec2 p) {
    return max(-p.x, .5*p.x + .866025*abs(p.y));
}
float printMask(vec2 p) {
    float edge = min(abs(p.x-.113)-.004, abs(p.x-.405)-.003);
    float mark = max(edge,abs(p.y+.696)-.143);
    mark = min(mark, abs(triangle(p-vec2(.14,-.887))-.018)-.004);
    mark = min(mark, abs(triangle(vec2(.373,-.607)-p)-.019)-.004);
    mark = min(mark, triangle(p-vec2(.171,-.479))-.024);
    mark = min(mark, abs(triangle(vec2(.266,-.527)-p)-.024)-.005);
    return 1.-smoothstep(-.003,.003,mark);
}

void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    // Neutral carbon black even with a saturated desktop palette.
    if (id == SHELL) {
        float ink = p.y > crown(p.z)-.121 ? printMask(vec2(abs(p.x),p.z)) : 0.;
        base = mix(vec3(.192,.197,.212),vec3(.92,.74,.39),ink)
             * (.37 + .76*light + .10*grain);
        shine = .29*gloss + .39*rim;
    } else if (feature == id && id >= WHEEL) {
        base = mix(accent,vec3(1.),.36);
        shine += .25;
    } else if (id == BACK || id == FORWARD) {
        base = vec3(.145,.147,.16)*(.52+light);
        shine = .28*gloss + .24*rim;
    } else if (id == DARK) {
        base = vec3(.022,.023,.03);
        shine *= .024;
    } else {
        base = vec3(.095,.098,.11)*(.31 + light);
        shine *= id == WHEEL ? .28 : .48;
        if (id == LENS) base = vec3(.23,.18,.12);
    }
}
