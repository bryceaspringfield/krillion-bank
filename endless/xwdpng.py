# Reads an xwd dump (32-bit ZPixmap, as xwd writes on the Mint) and saves it as a PNG. Usage: xwdpng.py IN OUT [SCALE]
import struct, sys
from PIL import Image
b = open(sys.argv[1], 'rb').read()
h = struct.unpack('>25I', b[:100])
hs, w, ht, bpl, ncol = h[0], h[4], h[5], h[12], h[19]
off = hs + ncol * 12
im = Image.frombuffer('RGBX', (w, ht), b[off:off + bpl * ht], 'raw', 'BGRX', bpl, 1).convert('RGB')
s = float(sys.argv[3]) if len(sys.argv) > 3 else 1
if s != 1: im = im.resize((int(w * s), int(ht * s)))
im.save(sys.argv[2]); print(w, ht, file=sys.stderr)
