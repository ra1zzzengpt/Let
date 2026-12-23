// FIFINE AmpliGame AM8 reference, on the low desktop yoke.
const float crop = .5, offsetY = 0.;
const float METAL=1., FOAM=2., RING=3., BODY=4., CONTROL=5., BLACK=6., ETCH=7.;
float cylinder(vec3 p, float r, float h, float bevel) {
    return rounded(vec2(length(p.xz),p.y), vec2(r,h), bevel);
}
float barrel(vec3 p, float w, float h, float bevel) {
    float d = rounded(p.xz, vec2(w), w*.61);
    return rounded(vec2(d+1.,p.y),vec2(1.,h),bevel);
}
vec2 model(vec3 p) {
    vec2 hit = vec2(cylinder(p+vec3(0.,.887,0.),.526,.061,.018), METAL);
    add(hit,cylinder(p+vec3(0.,.946,0.),.485,.014,.006), BLACK);
    add(hit,cylinder(p+vec3(0.,.69,0.),.07,.15,.008),METAL);
    add(hit,cylinder(p+vec3(0.,.766,0.),.101,.065,.009),CONTROL);
    vec3 q = vec3(abs(p.x), p.y-.239, p.z);
    // Bent steel U bracket and pivot screws.
    float yoke = abs(rounded(q.xy, vec2(.331,.81),.121))-.014;
    add(hit, max(yoke, length(vec2(max(0.,q.y),q.z))-.091), METAL);
    add(hit, cylinder(vec3(q.y,q.x-.331,q.z),.094,.055,.009), CONTROL);
    add(hit, cylinder(vec3(q.y,q.x-.385,q.z),.081,.006,.003), METAL);
    q.yz = turn(.39)*q.yz;
    add(hit, barrel(q+vec3(0.,.207,0.),.272,.521,.02),BODY);
    add(hit, barrel(q-vec3(0.,.503,0.),.303,.275,.058),FOAM);
    add(hit, barrel(q+vec3(0.,.715,0.),.274,.036,.014),RING);
    add(hit, barrel(q+vec3(0.,.749,0.),.236,.008,.006),BLACK);
    add(hit, cylinder(q+vec3(0.,.756,0.),.121,.009,.006),METAL);
    add(hit, cylinder(q+vec3(0.,.765,0.),.096,.005,.003),BLACK);
    // Rear gain and monitoring dials, face-mounted touch mute and status LED.
    for (int i=0;i<2;++i) {
        vec3 k = q-vec3(0.,-.19-.285*float(i),-.305);
        float knurl = .002*cos(atan(k.y,k.x)*48.);
        add(hit,cylinder(k.xzy,.09+knurl,.055,.008),CONTROL);
        add(hit,max(length(k.xy)-.072,abs(k.z+.055)-.003),METAL);
        add(hit,max(length(k.xy-vec2(0.,.054))-.012,abs(k.z+.058)-.004),ETCH);
    }
    vec2 mark = q.xy-vec2(0.,.015);
    float glyph = rounded(mark,vec2(.021,.043),.02);
    glyph = min(glyph,max(abs(length(mark)-.052)-.005,mark.y));
    glyph = min(glyph,rounded(mark+vec2(0.,.061),vec2(.006,.016),.002));
    add(hit,max(glyph,abs(q.z-.272)-.003),ETCH);
    add(hit,max(length(q.xy+vec2(0.,.196))-.015,abs(q.z-.272)-.004),RING);
    return hit;
}
void finishMaterial(float id, vec3 p, float grain, float gloss, float rim, float light,
                    inout vec3 base, inout float shine) {
    if (id == RING) {
        base = feature > 0. ? vec3(.99,.31,.26) : mix(accent,vec3(1.),.35);
    } else if (id == FOAM) {
        base *= .21 + .12*grain;
        shine = .064*gloss+.12*rim+.095*grain;
    } else if (id != ETCH) {
        base *= id==BODY ? .57 : id==CONTROL ? .41 : id==METAL ? .28 : .06;
        shine *= id==BLACK ? .11 : .73;
    }
}
