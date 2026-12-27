"""Reads the user's own copy of MotorStorm: Apocalypse (BCES00484, Europe): a decrypted disc image, or a folder with the disc's files. Nothing is written to it."""
import hashlib, os, struct, sys

EBOOT_SHA256 = 'd4903b2e435b8bb615fab5b508180a54a3484e7f039aae4a055e36a18dfc034f'   # EBOOT.BIN of the disc, version 01.00

class Image:
    """the files of a disc image: files[name] = [(first sector, bytes), ...]; big files come in several pieces"""
    def __init__(self, iso):
        self.f = open(iso, 'rb'); vd = self.sectors(16, 2048); self.files = {}
        if vd[1:6] != b'CD001': sys.exit('not a disc image: ' + iso)
        self._walk(struct.unpack('<I', vd[158:162])[0], struct.unpack('<I', vd[166:170])[0], '')

    def sectors(self, s, n): self.f.seek(s * 2048); return self.f.read(n)

    def _walk(self, lba, size, p):
        d = self.sectors(lba, size); o = 0
        while o < size:
            n = d[o]
            if n == 0: o = (o // 2048 + 1) * 2048; continue
            r = d[o:o + n]; o += n; at = struct.unpack('<I', r[2:6])[0]; z = struct.unpack('<I', r[10:14])[0]; nm = r[33:33 + r[32]]
            if nm in (b'\0', b'\1'): continue
            nm = p + '/' + nm.decode('latin1').split(';')[0]
            if '..' in nm or '\\' in nm or ':' in nm: sys.exit('odd name on the disc: ' + nm)
            if r[25] & 2: self._walk(at, z, nm)
            else: self.files.setdefault(nm, []).append((at, z))

    def size(self, name): return sum(z for _, z in self.files[name])
    def read(self, name): return b''.join(self.sectors(at, z) for at, z in self.files[name])

    def pieces(self, name):
        for at, z in self.files[name]:
            self.f.seek(at * 2048)
            while z:
                b = self.f.read(min(z, 1 << 24))
                if not b: sys.exit('the disc image ends in the middle of ' + name)
                yield b; z -= len(b)

class Folder:
    """the same for a folder: the one with PS3_GAME in it, or PS3_GAME itself"""
    def __init__(self, d):
        d = os.path.abspath(d); sub = next((x for x in os.listdir(d) if x.upper() == 'PS3_GAME'), None); top = os.path.join(d, sub) if sub else d
        if not sub and os.path.basename(d).upper() != 'PS3_GAME': sys.exit('no PS3_GAME folder in ' + d)
        self.files = {}
        for r, _, fs in os.walk(top):
            for f in fs: q = os.path.join(r, f); self.files['/PS3_GAME/' + os.path.relpath(q, top).replace(os.sep, '/')] = q

    def size(self, name): return os.path.getsize(self.files[name])
    def read(self, name): return open(self.files[name], 'rb').read()

    def pieces(self, name):
        with open(self.files[name], 'rb') as f:
            while True:
                b = f.read(1 << 24)
                if not b: return
                yield b

def open_game(path):
    if not os.path.exists(path): sys.exit('not found: ' + path)
    g = Folder(path) if os.path.isdir(path) else Image(path); g.names = {n.lower(): n for n in g.files}
    boot = g.names.get('/ps3_game/usrdir/eboot.bin')
    if not boot: sys.exit('no PS3 game in ' + path)
    h = hashlib.sha256(g.read(boot)).hexdigest()
    if h != EBOOT_SHA256: sys.exit('This is not the European disc, BCES00484 version 01.00, or it is still encrypted, or a game update was put into it (its EBOOT.BIN is %s...).' % h[:16])
    g.boot = boot; return g

def copy(g, name, to):
    """by way of a .part file, so that a stopped copy is never taken for a whole one"""
    os.makedirs(os.path.dirname(to), exist_ok=True)
    with open(to + '.part', 'wb') as o:
        for b in g.pieces(name): o.write(b)
    if os.path.getsize(to + '.part') != g.size(name): sys.exit('could not copy the whole of ' + name)
    os.replace(to + '.part', to)
