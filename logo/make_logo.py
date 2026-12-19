"""Draws the Lego Anything logo: an isometric 2x2 brick with hollow (DUPLO-style) studs.
Writes lego_anything_logo.svg and PNGs from the same shape list, so they match. Needs Pillow for the PNGs."""
import os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
S = 512
BG0, BG1 = (0x1b, 0x3a, 0x36), (0x0b, 0x13, 0x12)           # gradient top-left -> bottom-right
TOP, LEFT, RIGHT = "#5eead4", "#14b8a6", "#0f766e"            # brick faces
STUD_TOP, STUD_SIDE, HOLE = "#a7f3e8", "#2dd4bf", "#0f766e"   # studs

# brick geometry (isometric): L = left corner of the top face, edges to the back (150,-87) and to the front (150,87)
L = (106, 207); EB = (150, -87); EF = (150, 87); H = 112
def pt(a, b): return (L[0] + a * EB[0] + b * EF[0], L[1] + a * EB[1] + b * EF[1])
T, R, B = pt(1, 0), pt(1, 1) if False else (406, 207), pt(0, 1)
top = [L, pt(1, 0), (406, 207), pt(0, 1)]
left = [L, pt(0, 1), (pt(0, 1)[0], pt(0, 1)[1] + H), (L[0], L[1] + H)]
right = [pt(0, 1), (406, 207), (406, 207 + H), (pt(0, 1)[0], pt(0, 1)[1] + H)]
RX, RY, SH = 34, 19.5, 28                                     # stud ellipse radii and height
studs = sorted([pt(.25, .25), pt(.75, .25), pt(.25, .75), pt(.75, .75)], key=lambda p: p[1])
# shift the whole drawing so it sits in the middle of the tile
studs = [(x, y + 6) for x, y in studs]
top = [(x, y + 6) for x, y in top]; left = [(x, y + 6) for x, y in left]; right = [(x, y + 6) for x, y in right]

def pts(p): return " ".join("%.1f,%.1f" % q for q in p)

def svg():
    o = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 %d %d" width="%d" height="%d">' % (S, S, S, S),
         '<title>Lego Anything</title>',
         '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#%02x%02x%02x"/><stop offset="1" stop-color="#%02x%02x%02x"/></linearGradient></defs>' % (BG0 + BG1),
         '<rect width="512" height="512" rx="112" fill="url(#g)"/>',
         '<rect x="3" y="3" width="506" height="506" rx="109" fill="none" stroke="#2dd4bf" stroke-opacity=".35" stroke-width="6"/>',
         '<polygon points="%s" fill="%s"/>' % (pts(left), LEFT),
         '<polygon points="%s" fill="%s"/>' % (pts(right), RIGHT),
         '<polygon points="%s" fill="%s"/>' % (pts(top), TOP)]
    for x, y in studs:
        o.append('<ellipse cx="%.1f" cy="%.1f" rx="%d" ry="%.1f" fill="%s"/>' % (x, y, RX, RY, STUD_SIDE))
        o.append('<rect x="%.1f" y="%.1f" width="%d" height="%d" fill="%s"/>' % (x - RX, y - SH, 2 * RX, SH, STUD_SIDE))
        o.append('<ellipse cx="%.1f" cy="%.1f" rx="%d" ry="%.1f" fill="%s"/>' % (x, y - SH, RX, RY, STUD_TOP))
        o.append('<ellipse cx="%.1f" cy="%.1f" rx="%.1f" ry="%.1f" fill="%s"/>' % (x, y - SH + 1, RX * .5, RY * .5, HOLE))
    o.append("</svg>")
    return "\n".join(o)

def png(size, path):
    from PIL import Image, ImageDraw
    k = 4; W = S * k
    img = Image.new("RGBA", (W, W))
    grad = Image.new("RGB", (256, 256))
    px = grad.load()
    for yy in range(256):
        for xx in range(256):
            t = (xx + yy) / 510.0
            px[xx, yy] = tuple(int(BG0[i] + (BG1[i] - BG0[i]) * t) for i in range(3))
    grad = grad.resize((W, W), Image.BILINEAR)
    mask = Image.new("L", (W, W), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, W - 1, W - 1], radius=112 * k, fill=255)
    img.paste(grad, (0, 0), mask)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([3 * k, 3 * k, W - 3 * k, W - 3 * k], radius=109 * k, outline=(45, 212, 191, 90), width=6 * k)
    sc = lambda p: [(x * k, y * k) for x, y in p]
    d.polygon(sc(left), fill=LEFT); d.polygon(sc(right), fill=RIGHT); d.polygon(sc(top), fill=TOP)
    for x, y in studs:
        e = lambda cx, cy, rx, ry: [(cx - rx) * k, (cy - ry) * k, (cx + rx) * k, (cy + ry) * k]
        d.ellipse(e(x, y, RX, RY), fill=STUD_SIDE)
        d.rectangle([(x - RX) * k, (y - SH) * k, (x + RX) * k, y * k], fill=STUD_SIDE)
        d.ellipse(e(x, y - SH, RX, RY), fill=STUD_TOP)
        d.ellipse(e(x, y - SH + 1, RX * .5, RY * .5), fill=HOLE)
    img.resize((size, size), Image.LANCZOS).save(path)

if __name__ == "__main__":
    open(os.path.join(HERE, "lego_anything_logo.svg"), "w", encoding="utf-8").write(svg())
    for n in (512, 256, 128, 64, 32):
        png(n, os.path.join(HERE, "lego_anything_logo_%d.png" % n))
    print("ok")
