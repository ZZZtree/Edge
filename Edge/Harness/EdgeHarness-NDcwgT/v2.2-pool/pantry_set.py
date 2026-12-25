"""Kitchen props, packaging and counter. Dimensions in metres."""

import xml.etree.ElementTree as ET
import math


def decorate(xml, w, table, rail, colors, shape):
    xml.find("visual/headlight").attrib.update(
        diffuse=".46 .46 .46", ambient=".35 .35 .35"
    )
    ET.SubElement(
        w,
        "light",
        pos="1 -1 2",
        dir="-.33 .48 -1",
        directional="true",
        diffuse=".48 .47 .44",
        specular=".08 .08 .08",
        castshadow="true",
    )
    cream = ".99 .93 .76"
    pale = ".88 .9 .86"
    dark = ".13 .21 .24"
    wood = ".62 .39 .21"
    brass = ".93 .66 .26"
    green = ".13 .44 .25"

    def box(p, s, c, parent=w, **kw):
        return shape(parent, "box", p, s, c, **kw)

    def cyl(p, s, c, parent=w, **kw):
        return shape(parent, "cylinder", p, s, c, **kw)

    def oval(p, s, c, parent=w, **kw):
        return shape(parent, "ellipsoid", p, s, c, **kw)

    for i in range(3):
        b = w.find("body[@name='box%d']" % i)
        box((0, 0, 0.08), (0.096, 0.081, 0.006), colors[i], b)
        box((0, 0, 0.073), (0.0956, 0.0804, 0.002), cream, b)
        box((0.0954, 0, 0), (0.0005, 0.053, 0.049), cream, b)
        box((0.096, 0, -0.034), (0.0003, 0.032, 0.002), colors[i], b)
        box((0, 0, 0.087), (0.047, 0.04, 0.001), cream, b)
        # Top marks and front illustrations of coffee beans, cereal and leaves.
        if i == 0:
            for y in [-0.016, 0.016]:
                oval(
                    (0.097, y, 0.009),
                    (0.001, 0.012, 0.019),
                    ".37 .17 .08",
                    b,
                    euler=".46 0 0",
                )
                oval(
                    (0.098, y, 0.009), (0.0005, 0.001, 0.015), cream, b, euler=".46 0 0"
                )
        if i == 1:
            for p in range(3):
                for side in (-1, 1):
                    oval(
                        (0.097, 0.01 * side, -0.014 + 0.018 * p),
                        (0.001, 0.006, 0.013),
                        ".82 .41 .045",
                        b,
                        euler=f"{-.8*side} 0 0",
                    )
        if i == 2:
            for side in (-1, 1):
                oval(
                    (0.097, 0.014 * side, 0.008),
                    (0.001, 0.011, 0.026),
                    green,
                    b,
                    euler=f"{-.72*side} 0 0",
                )
        for j in range(i + 1):
            box((0, 0.016 * (j - i / 2), 0.089), (0.024, 0.004, 0.001), colors[i], b)
    # Painted cabinetry, rail and kitchen walls.
    w.find("geom[@name='floor']").set("rgba", ".45 .48 .46 1")
    box((-0.7, 0, 0.1), (0.03, 3, 1.3), ".74 .8 .77")
    box((-0.55, 0, -0.56), (0.13, 2, 0.56), ".18 .34 .35")
    box((-0.54, 0, 0.02), (0.16, 2, 0.024), cream)
    for y in (-1.65, -1.1, -0.55, 0, 0.55, 1.1, 1.65):
        box((-0.51, y, 0.82), (0.16, 0.27, 0.31), ".38 .54 .53")
        box((-0.345, y, 0.57), (0.007, 0.07, 0.009), brass)
        box((-0.668, y, 0.27), (0.004, 0.002, 0.225), pale)
        box((-0.413, y, -0.19), (0.008, 0.12, 0.008), brass)
    for k in range(4):
        box((-0.668, 0, 0.05 + 0.132 * k), (0.003, 2, 0.002), pale)
    for j in [-1, 1]:
        box((0.12 * j, 0, -1.115), (0.025, 1.08, 0.04), dark)
    box((0, 0, -1.041), (0.22, 0.242, 0.034), dark, rail)
    box((0, 0, -1.09), (0.172, 0.195, 0.021), ".52 .6 .64", rail)
    box((0.69, 0, -0.735), (0.288, 0.839, 0.455), ".21 .35 .36")
    for j in range(4):
        y = -0.627 + j * 0.418
        box((0.982, y, -0.627), (0.01, 0.203, 0.327), ".31 .49 .47")
        box((0.999, y, -0.35), (0.008, 0.061, 0.007), brass)
    box((0.999, 0, -0.257), (0.004, 0.859, 0.008), wood)
    for j in range(4):
        y = -0.57 + j * 0.38
        col = colors[j] if j < 3 else dark
        box((0.753, y, -0.234), (0.016, 0.064, 0.001), col)
        for k in range(j + 1):
            box((0.753, y + 0.018 * (k - j / 2), -0.232), (0.009, 0.004, 0.0005), cream)

    # Free clutter has its own inertia and collisions. The cosmetic pieces
    # share the rigid body's pose, only its simple hull resolves contacts.
    def prop(name, x, y, h):
        b = ET.SubElement(w, "body", name=name, pos=f"{x} {y} {-.235+h}")
        ET.SubElement(b, "freejoint")
        return b

    for j, (y, col) in enumerate([(-0.71, ".23 .46 .72"), (-0.545, cream)]):
        b = prop("mug%d" % j, 0.91, y, 0.046)
        cyl((0, 0, 0), (0.043, 0.046), col, b, physical=True, mass=".17")
        cyl((0, 0, 0.046), (0.037, 0.001), ".24 .11 .05", b)
        for z in [-0.025, 0.025]:
            box((0, 0.056, z), (0.008, 0.016, 0.005), col, b)
        box((0, 0.07, 0), (0.008, 0.005, 0.027), col, b)
    for i, y in enumerate([0.62, 0.76]):
        b = prop("bottle%d" % i, 0.915, y, 0.071)
        cyl(
            (0, 0, 0),
            (0.039, 0.071),
            [".16 .36 .26", ".66 .33 .12"][i],
            b,
            physical=True,
            mass=".26",
        )
        cyl((0, 0, 0), (0.0395, 0.029), cream, b)
        cyl((0, 0, 0.091), (0.02, 0.022), dark, b)
        cyl((0, 0, 0.119), (0.021, 0.01), brass, b)
    b = prop("fruit_dish", 0.895, 0.275, 0.016)
    cyl((0, 0, 0), (0.093, 0.016), pale, b, physical=True, mass=".32")
    for dx, dy, c in [
        (-0.034, -0.028, ".87 .19 .09"),
        (-0.014, 0.041, ".54 .7 .08"),
        (0.041, -0.014, ".98 .49 .033"),
    ]:
        oval((dx, dy, 0.049), (0.036, 0.036, 0.033), c, b)
        oval((dx + 0.008, dy, 0.082), (0.016, 0.008, 0.003), green, b)
    b = prop("cutting_board", 0.901, -0.19, 0.009)
    box((0, 0, 0), (0.077, 0.133, 0.009), wood, b, physical=True, mass=".22")
    for k in [-1, 0, 1]:
        box((k * 0.043, 0, 0.009), (0.001, 0.13, 0.0004), ".77 .53 .31", b)
    box((0, 0.025, 0.019), (0.052, 0.067, 0.01), ".48 .61 .72", b, euler="0 0 .16")
    for side in (-1, 1):
        for k in range(4):
            cyl(
                (-0.526, side * (0.93 + 0.142 * k), 0.13),
                (0.049, 0.08),
                [cream, wood, pale, dark][k],
            )
            cyl((-0.526, side * (0.93 + 0.142 * k), 0.215), (0.052, 0.009), brass)
