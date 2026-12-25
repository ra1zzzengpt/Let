"""Illustrative FLMH / Meteor Lake cutaways. One instanced mesh shader for all tabs."""
import ctypes as c
from math import pi

from headset_view import DeviceView, program

# Home pose, then inspection labels and poses in feature number order (1-based).
VIEWS = {
    'gpu': ((-.42, .48, 1.06), (
        ('Xe cores', (0., .08, 1.20)), ('Cache', (.26, -.38, 1.17)),
        ('Tile interface', (pi, -.24, 1.08)))),
    'cpu': ((.38, .56, 1.06), (
        ('Compute tile', (.15, .12, 1.06)), ('Graphics tile', (-.28, .23, 1.06)),
        ('SoC & I/O', (.24, -.35, 1.06)), ('BGA', (pi, .12, 1.06)))),
    'mobo': ((-.31, .54, 1.02), (
        ('Processor', (0., .12, 1.00)), ('Memory', (.30, .30, 1.01)),
        ('M.2', (.18, -.35, 1.01)), ('Ports', (-1.12, .14, 1.22)))),
    'ram': ((.42, .51, 1.05), (
        ('LPDDR', (0., .16, 1.11)), ('Substrate', (.44, -.87, 1.14)),
        ('Solder balls', (-.23, .27, 1.14)))),
    'storage': ((-.44, .54, 1.05), (
        ('Controller', (-.32, .14, 1.04)), ('NAND', (.18, .24, 1.04)),
        ('M-key', (-.78, .35, 1.13)), ('PCB', (pi, .18, 1.03)))),
}

# Three vec4s per box. 64 instances fit even the GL 3.3 minimum vertex uniform
# budget. Generate six faces from vertex IDs, no vertex/index buffers to upload.
VERTEX = b'''#version 330 core
uniform vec4 view;
uniform float zoom;
uniform vec4 boxes[192];
flat out vec4 paint;
flat out float finish;
flat out vec3 normal;
out vec2 uv;
const vec2 corners[6] = vec2[6](vec2(-1,-1), vec2(1,-1), vec2(1,1),
                                vec2(1,1), vec2(-1,1), vec2(-1,-1));
vec3 rotate(vec3 p) {
    float a = view.z, b = view.w;
    p.xz = mat2(cos(a), sin(a), -sin(a), cos(a)) * p.xz;
    p.yz = mat2(cos(b), sin(b), -sin(b), cos(b)) * p.yz;
    return p;
}
void main() {
    int i = 3 * gl_InstanceID;
    vec3 size = boxes[i+1].xyz;
    paint = boxes[i+2];
    int axis = gl_VertexID / 12;
    vec3 n = vec3(0.);
    n[axis] = (gl_VertexID / 6) % 2 == 0 ? 1. : -1.;
    normal = rotate(n);
    vec3 v = n;
    uv = corners[gl_VertexID % 6];
    v[(axis+1)%3] = uv.x;
    v[(axis+2)%3] = uv.y;
    finish = axis == 2 ? boxes[i+1].w : 0.; // side faces have no printed pattern
    vec3 p = rotate(boxes[i].xyz + v * size * .5);
    gl_Position = vec4(p.xy * zoom * min(view.x, view.y) / view.xy, -p.z * .5, 1. - p.z * .12);
}'''

FRAGMENT = b'''#version 330 core
uniform float feature;
uniform vec3 accent;
flat in vec4 paint;
flat in float finish;
flat in vec3 normal;
in vec2 uv;
out vec4 color;
void main() {
    vec2 px = max(fwidth(uv), vec2(.0001));
    vec2 d = (1. - abs(uv)) / px;
    float bevel = 1. - smoothstep(0., 1.25, min(d.x, d.y));
    float light = .69 + .44 * dot(normal, normalize(vec3(-.3,.45,1.)));
    float glint = pow(max(dot(normal, normalize(vec3(-.3,.44,1.))),0.), 14.);
    vec3 base = paint.rgb * (.99 + .055 * (uv.y - uv.x));
    if (finish > 0.) {
        if (finish == 1.) { // etched blocks in the silicon
            vec2 grid = abs(fract(uv * vec2(4.,6.)) - .5);
            base *= .82 + .28 * smoothstep(.34,.49,max(grid.x,grid.y)) + .15 * uv.x;
        } else if (finish == 2.) { // BGA, shaded hemispheres without extra geometry
            vec2 q = 2. * fract(uv * vec2(10.,8.)) - 1.;
            float ball = 1. - smoothstep(.50,.83,length(q));
            base = mix(base, vec3(.73,.78,.85) * (.9 + .55 * (q.y-q.x)), ball);
        } else if (finish == 3.) { // plated mounting ring
            float r = length(uv);
            if (r > 1.) discard;
            if (r < .60) base = vec3(.05);
        } else { // etched copper buses in the solder mask
            vec2 line = abs(fract(uv * vec2(26.,18.)) - .5);
            base *= 1. + .24 * smoothstep(.40,.49,max(line.x,line.y));
        }
    }
    // Keep etching, pads and dark/light contrast visible while inspecting.
    if (feature > 0.) {
        if (paint.w == feature) base = base * .66 + mix(accent, vec3(1.), .32) * .46;
        else base *= .64;
    }
    color = vec4(base * light + (.13 * bevel + .16 * glint) * mix(accent, vec3(1.), .7), 1.);
}'''

PCB = (.045, .28, .27)
DARK = (.085, .11, .16)
CHIP = (.19, .23, .30)
TIN = (.72, .78, .84)
GOLD = (.96, .69, .26)
BLUE = (.19, .42, .92)
CYAN = (.24, .81, .87)
VIOLET = (.48, .39, .87)


def geometry(key):
    """Box centres on the XY board, Z measured from the front copper layer."""
    boxes = []

    def box(x, y, z, width, height, depth, color, part=0, finish=0):
        boxes.append((x, y, z + depth / 2, 0, width, height, depth, finish, *color, part))

    def chip(x, y, z, w, h, part):
        box(x, y, z, w, h, .065, DARK, part)
        box(x, y, z+.065, w-.014, h-.014, .012, CHIP, part)
        for i, length in enumerate((.59, .42, .50)):
            box(x-w*.32+length*w/2, y-h*(.07+i*.105), z+.077, length*w, .009, .002, TIN, part)
        # Laser-etched index bars.
        for i in range(9):
            box(x+w*(.035*i-.32), y+h*.28, z+.077, .006*(1+i%2), h*.12, .002, TIN, part)
        box(x-w*.39, y-h*.36, z+.077, .021, .021, .003, GOLD, part)

    def capacitor(x, y):
        box(x, y, 0, .068, .038, .034, TIN)
        box(x, y, .001, .042, .040, .036, (.54, .36, .20))

    if key == 'gpu':
        # Enlarged, de-layered Arc tile, not a second card alongside the CPU.
        box(0, 0, -.09, 1.51, 1.15, .09, DARK)
        box(0, 0, -.10, 1.44, 1.08, .01, PCB, 3, 2)
        box(0, 0, 0, 1.45, 1.09, .028, TIN)
        box(0, 0, .028, 1.42, 1.06, .012, DARK)
        for x in (-.51, -.17, .17, .51):
            for side in (-1, 1):
                box(x, side*.304, .04, .318, .378, .047, BLUE if x*side > 0 else VIOLET, 1, 1)
                box(x, side*.304, .087, .035, .37, .007, CYAN, 1)
                box(x, side*.081, .04, .314, .038, .024, GOLD, 2)
            box(x, 0, .04, .324, .092, .041, CYAN, 2, 1)
    elif key == 'cpu':
        box(0, 0, -.054, 1.76, .88, .054, PCB, 0, 4)
        for x in (-.43, .43):
            box(x, 0, -.07, .82, .80, .016, DARK, 4, 2)
        box(0, 0, 0, 1.12, .68, .047, DARK)
        box(0, 0, .047, 1.08, .64, .014, TIN)
        box(-.30, .124, .061, .45, .36, .032, BLUE, 1, 1)
        box(-.30, -.184, .061, .45, .236, .032, VIOLET, 2, 1)
        box(.165, 0, .061, .46, .604, .032, CYAN, 3, 1)
        box(.466, 0, .061, .118, .604, .032, CHIP, 3, 1)
        for side in (-1, 1):
            for i in range(-3, 4):
                capacitor(.69*side, i*.097)
                capacitor(i*.154, side*.386)
        box(-.815, .375, 0, .06, .06, .005, GOLD)
    elif key == 'mobo':
        # Stepped logic board with edge sockets, ribbon headers and mounting eyes.
        box(0, .105, -.045, 1.80, .83, .045, PCB, 0, 4)
        for s in (-1, 1):
            box(s*.65, -.41, -.045, .50, .20, .045, PCB)
            for y in (-.435, .445):
                box(s*.82, y, 0, .095, .095, .009, GOLD, 0, 3)
            for i in range(5):
                box(s*.42, i*.028, 0, .42, .009, .004, (.17, .48, .45))
                box(s*(.29+i*.09), .415, 0, .072, .077, .06, CHIP)
            box(s*.19, -.256, 0, .26, .07, .044, TIN)
            box(s*.19, -.274, .044, .24, .02, .014, DARK)
            for i in range(8):
                box(s*(.087+i*.029), -.24, .044, .014, .027, .005, GOLD)
            for i in range(5):
                box(s*(.08+i*.131), -.136, 0, .094, .061, .041, CHIP)
        for i in range(5):
            capacitor(-.18+i*.09, .388)
        box(0, .105, 0, .48, .26, .032, DARK, 1)
        box(0, .105, .032, .32, .19, .025, TIN, 1)
        box(-.06, .105, .057, .17, .16, .008, BLUE, 1, 1)
        box(.09, .105, .057, .11, .16, .008, CYAN, 1, 1)
        for x in (-.32, .32):
            for y in (.026, .18):
                box(x, y, .004, .115, .127, .05, DARK, 2)
        for y in (-.20, .05, .3):
            box(-.836, y, 0, .178, .168, .095, TIN, 4)
            box(-.928, y, .016, .009, .136, .063, DARK, 4)
            box(-.934, y, .041, .006, .112, .013, TIN, 4)
        for y in (-.17, .14):
            box(.813, y, 0, .19, .24, .13, TIN, 4)
            box(.91, y, .02, .012, .21, .09, DARK, 4)
        for i in range(7):
            capacitor(-.61, -.25+i*.097)
        box(.54, -.065, .005, .205, .66, .036, DARK, 3)
        for y in (-.265, -.06, .135):
            box(.54, y, .041, .16, .166, .036, CHIP, 3)
        box(.54, .267, .041, .23, .052, .038, TIN, 3)
    elif key == 'ram':
        # Two sides of an individual soldered LPDDR package.
        for x, y in ((-.413, .155), (.413, -.155)):
            box(x, y, -.047, .78, .87, .047, PCB, 2)
            if x < 0:
                chip(x, y, 0, .748, .838, 1)
                box(x, y, -.055, .71, .8, .008, DARK, 3, 2)
            else:
                box(x, y, 0, .71, .8, .008, DARK, 3, 2)
                box(x, y, -.122, .748, .838, .075, CHIP, 1)
    elif key == 'storage':
        box(.025, 0, -.033, 1.69, .51, .033, PCB, 4, 4)
        box(.82, 0, 0, .096, .096, .006, GOLD, 4, 3)
        # Extend the substrate under the two groups of edge contacts.
        box(-.856, -.20, -.033, .075, .085, .033, PCB, 4)
        box(-.856, .06, -.033, .075, .36, .033, PCB, 4)
        for i in range(24):
            if i not in (4, 5):
                box(-.862, -.23+i*.02, -.034, .09, .014, .036, GOLD, 3)
        chip(-.55, .02, 0, .31, .31, 1)
        for x in (-.055, .478):
            chip(x, .008, 0, .47, .41, 2)
        for i in range(5):
            capacitor(-.34, -.167+i*.083)
        for i in range(4):
            capacitor(-.69+i*.09, -.204)
        for i in range(6):
            box(-.11, -.1+i*.043, -.036, 1.24, .012, .003, (.14, .43, .41), 4)
    else:
        raise KeyError(key)
    return boxes


class LaptopView(DeviceView):
    def __init__(self, fallback, model, name, pose):
        super().__init__(fallback, model, name, pose)
        self.set_has_depth_buffer(True)
        self.select(model, pose)

    def select(self, model, pose):
        self.model, self.pose = model, pose
        self.feature = 0
        self.batches = []
        boxes = geometry(model)
        for start in range(0, len(boxes), 64):
            batch = boxes[start:start+64]
            self.batches.append((c.c_float * (12 * len(batch)))(*(v for box in batch for v in box)))
        self.reset()

    def create_program(self, gl):
        handle = program(gl, VERTEX, FRAGMENT)
        self.boxes_location = gl.glGetUniformLocation(handle, b'boxes[0]')
        return handle

    def draw_geometry(self, gl):
        gl.glEnable(0x0B71)  # GL_DEPTH_TEST
        gl.glClearColor(*map(c.c_float, (0, 0, 0, 0)))
        gl.glClear(0x4100)  # color + depth
        for batch in self.batches:
            gl.glUniform4fv(self.boxes_location, len(batch) // 4, batch)
            gl.glDrawArraysInstanced(4, 0, 36, len(batch) // 12)
        gl.glDisable(0x0B71)
