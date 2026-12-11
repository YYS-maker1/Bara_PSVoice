# -*- coding: utf-8 -*-
# zoom one rectangle of a screenshot
import sys
from PIL import Image
src = sys.argv[1]; x0,y0,x1,y1 = [int(v) for v in sys.argv[2:6]]
z = int(sys.argv[6]) if len(sys.argv) > 6 else 8
tag = sys.argv[7] if len(sys.argv) > 7 else "zoom"
im = Image.open(src).convert("RGB")
c = im.crop((x0,y0,x1,y1))
c = c.resize((c.width*z, c.height*z), Image.NEAREST)
out = src.replace(".png", "_%s.png" % tag)
c.save(out)
print(out, c.size)
