"""Logisim Evolution circuit generator for the Am29XXX replicas.

A chip's generator script (<Part>/tools/<part>_logisim.py) describes each
circuit as components connected to named nets; this module places them on a
grid, connects every port to its net through a short wire and a tunnel, and
writes a .circ file. The port positions come from Logisim itself
(Oracle.java run on the Logisim Evolution jar), so the files always load
with every port connected.

Nets are names. Every port of a component is connected with conn={port: net}.
Multi-bit nets are sliced and joined with splitters (Circuit.bits,
Circuit.join). Subcircuits get a box appearance: inputs on the left, outputs
on the right, in the order they were declared.

Environment: LOGISIM_JAR = path to logisim-evolution-<version>-all.jar.
"""
import os
import subprocess
import sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
LIBS = ['#Wiring', '#Gates', '#Plexers', '#Arithmetic', '#Memory']

# Component kind -> library, and its port names in Logisim's port order.
GATES = ('AND Gate', 'OR Gate', 'XOR Gate', 'NAND Gate', 'NOR Gate', 'XNOR Gate')
KIND_LIB = {k: '#Gates' for k in GATES + ('NOT Gate', 'Buffer', 'Controlled Buffer')}
KIND_LIB.update({'Multiplexer': '#Plexers', 'Decoder': '#Plexers', 'BitSelector': '#Plexers',
                 'Priority Encoder': '#Plexers',
                 'Adder': '#Arithmetic', 'Subtractor': '#Arithmetic', 'Multiplier': '#Arithmetic',
                 'Comparator': '#Arithmetic', 'BitFinder': '#Arithmetic', 'Shifter': '#Arithmetic', 'Negator': '#Arithmetic',
                 'Register': '#Memory', 'Counter': '#Memory', 'D Flip-Flop': '#Memory',
                 'RAM': '#Memory', 'ROM': '#Memory',
                 'Pin': '#Wiring', 'Tunnel': '#Wiring', 'Splitter': '#Wiring', 'Constant': '#Wiring',
                 'Bit Extender': '#Wiring'})


LIB_PORTS = {}                                  # kinds from jar libraries: port names


def register_library(desc, kinds):
    """Make components of a jar library usable: desc is Logisim's library
    descriptor (jar#PATH#CLASS), kinds maps component name -> port names in
    the component's port order."""
    if desc not in LIBS:
        LIBS.append(desc)
    for k, ports in kinds.items():
        KIND_LIB[k] = desc
        LIB_PORTS[k] = list(ports)


def port_names(kind, attrs):
    if kind in LIB_PORTS:
        return LIB_PORTS[kind]
    a = dict(attrs)
    if kind in GATES:
        return ['out'] + ['in%d' % i for i in range(1, int(a.get('inputs', 2)) + 1)]
    if kind in ('NOT Gate', 'Buffer'):
        return ['out', 'in']
    if kind == 'Controlled Buffer':
        return ['out', 'in', 'ctl']
    if kind == 'Multiplexer':
        n = 1 << int(a.get('select', 1))
        return ['in%d' % i for i in range(n)] + ['sel'] + \
               (['en'] if a.get('enable') == 'true' else []) + ['out']
    if kind == 'Decoder':
        n = 1 << int(a.get('select', 1))
        return ['out%d' % i for i in range(n)] + ['sel'] + \
               (['en'] if a.get('enable') == 'true' else [])
    if kind == 'BitSelector':
        return ['out', 'in', 'sel']
    if kind in ('Adder', 'Subtractor', 'Multiplier'):
        return ['a', 'b', 'out', 'cin', 'cout']
    if kind == 'Comparator':
        return ['a', 'b', 'gt', 'eq', 'lt']
    if kind == 'Shifter':
        return ['in', 'dist', 'out']
    if kind == 'Negator':
        return ['in', 'out']
    if kind == 'BitFinder':                    # type low1 / high1 / low0 / high0
        return ['present', 'index', 'in']
    if kind == 'Register':
        return ['q', 'd', 'clk', 'clr', 'en']
    if kind == 'Counter':
        return ['q', 'd', 'clk', 'clr', 'ld', 'ud', 'en', 'carry']
    if kind == 'Bit Extender':
        return ['out', 'in'] + (['ext'] if a.get('type') == 'input' else [])
    if kind in ('Pin', 'Tunnel', 'Constant'):
        return ['p']
    if kind == 'Splitter':
        return ['whole'] + ['part%d' % i for i in range(int(a['fanout']))]
    if kind == 'ROM':
        return ['addr', 'data']
    raise ValueError('no port names for ' + kind)


class Oracle:
    """Port geometry from Logisim (Oracle.java), cached per configuration."""

    def __init__(self):
        jar = os.environ.get('LOGISIM_JAR')
        if not jar or not os.path.exists(jar):
            sys.exit('circ.py: set LOGISIM_JAR to the Logisim Evolution jar')
        self.p = subprocess.Popen(
            ['java', '-Djava.awt.headless=true', '-cp', jar, os.path.join(HERE, 'Oracle.java')],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.cache = {}

    def query(self, kind, attrs):
        key = (kind, tuple(attrs))
        if key not in self.cache:
            line = '\t'.join([KIND_LIB[kind], kind] + ['%s=%s' % kv for kv in attrs])
            self.p.stdin.write(line + '\n')
            self.p.stdin.flush()
            r = self.p.stdout.readline().strip()
            if r.startswith('ERROR') or not r:
                raise RuntimeError('oracle: %s %s: %s' % (kind, attrs, r))
            parts = r.split(' | ')
            bx, by, bw, bh = map(int, parts[0].split())
            ports = []
            for q in parts[1:]:
                x, y, io, w = q.split(',')
                ports.append((int(x), int(y), io, int(w)))
            self.cache[key] = ((bx, by, bw, bh), ports)
        return self.cache[key]


_oracle = None


def oracle():
    global _oracle
    if _oracle is None:
        _oracle = Oracle()
    return _oracle


def snap(v, g=10):
    return int(round(v / g)) * g


class Comp:
    def __init__(self, kind, attrs, conn, sub=None, label=None):
        self.kind, self.attrs, self.conn, self.sub, self.label = kind, attrs, conn, sub, label
        self.loc = (0, 0)

    def geometry(self):
        if self.sub is not None:
            return self.sub.box_geometry()
        return oracle().query(self.kind, [a for a in self.attrs if a[0] != 'contents'])

    def names(self):
        if self.sub is not None:
            return [n for n, _ in self.sub.inputs] + [n for n, _ in self.sub.outputs]
        return port_names(self.kind, self.attrs)


class Circuit:
    def __init__(self, project, name, title=None):
        self.project, self.name = project, name
        self.title = title or name
        self.inputs, self.outputs = [], []     # (name, width)
        self.comps = []
        self.widths = {}
        self.n = 0
        self.pin_locs = {}
        self.consts = set()

    # ---------------------------------------------------------------- nets
    def tmp(self, hint='n'):
        self.n += 1
        return 'z%s_%d' % (hint, self.n)

    def input(self, name, width=1):
        self.inputs.append((name, width))
        self.widths[name] = width
        return name

    def output(self, name, width=1):
        self.outputs.append((name, width))
        self.widths[name] = width
        return name

    def add(self, kind, attrs=(), label=None, **conn):
        """A built-in component. attrs: sequence of (name, value) in the
        order Logisim should apply them. conn: port name -> net."""
        attrs = tuple((k, str(v)) for k, v in attrs)
        c = Comp(kind, attrs, conn, label=label)
        names = c.names()
        for p in conn:
            if p not in names:
                raise ValueError('%s has no port %s (%s)' % (kind, p, names))
        self.comps.append(c)
        return c

    def sub(self, circuit, label=None, **conn):
        c = Comp(None, (), conn, sub=circuit, label=label)
        for p in conn:
            if p not in c.names():
                raise ValueError('%s has no port %s' % (circuit.name, p))
        self.comps.append(c)
        return c

    # ------------------------------------------------------------ helpers
    def gate(self, kind, ins, out=None, width=1, label=None):
        out = out or self.tmp('g')
        conn = {'in%d' % (i + 1): n for i, n in enumerate(ins)}
        attrs = [('width', width)]
        if len(ins) != 2:
            attrs.append(('inputs', len(ins)))
        if len(ins) > 2 and kind in ('XOR Gate', 'XNOR Gate'):
            attrs.append(('xor', 'odd'))       # parity, not "exactly one"
        if len(ins) > 5:
            attrs.append(('size', 70))
        self.add(kind, attrs, label=label, out=out, **conn)
        return out

    def AND(self, *ins, out=None, width=1):
        return self.gate('AND Gate', ins, out, width)

    def OR(self, *ins, out=None, width=1):
        return self.gate('OR Gate', ins, out, width)

    def XOR(self, *ins, out=None, width=1):
        return self.gate('XOR Gate', ins, out, width)

    def XNOR(self, *ins, out=None, width=1):
        return self.gate('XNOR Gate', ins, out, width)

    def NAND(self, *ins, out=None, width=1):
        return self.gate('NAND Gate', ins, out, width)

    def NOR(self, *ins, out=None, width=1):
        return self.gate('NOR Gate', ins, out, width)

    def NOT(self, a, out=None, width=1):
        out = out or self.tmp('i')
        self.add('NOT Gate', [('width', width)], out=out, **{'in': a})
        return out

    def const(self, value, width=1):
        name = 'K%dx%X' % (width, value)
        if name not in self.widths:
            self.widths[name] = width
            self.consts.add(name)
            self.add('Constant', [('width', width), ('value', '0x%x' % value)], p=name)
        return name

    def mux(self, sel, ins, out=None, width=1, selw=None):
        selw = selw or max(1, (len(ins) - 1).bit_length())
        out = out or self.tmp('m')
        conn = {'in%d' % i: n for i, n in enumerate(ins)}
        self.add('Multiplexer', [('select', selw), ('width', width)], out=out, sel=sel, **conn)
        return out

    def bits(self, net, width, parts):
        """Split net (width bits) into parts: list of (lo, hi) inclusive
        ranges. Returns the part nets. A splitter sends each bit to one
        part, so overlapping ranges go to separate splitters."""
        groups = []                                  # [(used bits, [index])]
        for i, (lo, hi) in enumerate(parts):
            span = set(range(lo, hi + 1))
            for used, idx in groups:
                if not used & span:
                    used |= span
                    idx.append(i)
                    break
            else:
                groups.append((span, [i]))
        outs = [None] * len(parts)
        for _, idx in groups:
            bitmap = ['none'] * width
            conn = {'whole': net}
            for k, i in enumerate(idx):
                outs[i] = self.tmp('s')
                lo, hi = parts[i]
                for b in range(lo, hi + 1):
                    bitmap[b] = str(k)
                conn['part%d' % k] = outs[i]
            attrs = [('fanout', len(idx)), ('incoming', width)] + \
                    [('bit%d' % b, v) for b, v in enumerate(bitmap)]
            self.add('Splitter', attrs, **conn)
        return outs

    def bit(self, net, width, b):
        return self.bits(net, width, [(b, b)])[0]

    def split(self, net, width):
        """All bits of net, LSB first."""
        return self.bits(net, width, [(b, b) for b in range(width)])

    def join(self, nets, widths, out=None):
        """Join nets (LSB first) into one net."""
        out = out or self.tmp('j')
        total = sum(widths)
        bitmap, parts = [], {}
        for i, (n, w) in enumerate(zip(nets, widths)):
            bitmap += [str(i)] * w
            parts['part%d' % i] = n
        attrs = [('fanout', len(nets)), ('incoming', total)] + \
                [('bit%d' % b, v) for b, v in enumerate(bitmap)]
        self.add('Splitter', attrs, whole=out, **parts)
        return out

    # ------------------------------------------------------------ geometry
    def box_geometry(self):
        """Appearance of this circuit as a subcircuit: (bounds, ports),
        relative to the anchor (top-left corner of the box)."""
        n = max(len(self.inputs), len(self.outputs))
        lw = max([len(x) for x, _ in self.inputs] + [1])
        rw = max([len(x) for x, _ in self.outputs] + [1])
        w = snap(max(60, 7 * (lw + rw) + 30, 8 * len(self.title) + 20), 10)
        h = 20 * n + 30
        ports = [(0, 30 + 20 * i, 'i', wd) for i, (_, wd) in enumerate(self.inputs)]
        ports += [(w, 30 + 20 * i, 'o', wd) for i, (_, wd) in enumerate(self.outputs)]
        return (0, 0, w, h), ports

    def appearance_xml(self):
        (bx, by, w, h), ports = self.box_geometry()
        ox, oy = 50, 50
        s = ['    <appear>',
             '      <rect fill="none" height="%d" stroke="#000000" stroke-width="2" width="%d" '
             'x="%d" y="%d"/>' % (h, w, ox, oy),
             '      <text dominant-baseline="central" font-family="SansSerif" font-size="12" '
             'font-weight="bold" text-anchor="middle" x="%d" y="%d">%s</text>'
             % (ox + w // 2, oy + 12, escape(self.title))]
        names = [n for n, _ in self.inputs] + [n for n, _ in self.outputs]
        for (px, py, io, _), name in zip(ports, names):
            anchor = 'start' if io == 'i' else 'end'
            tx = ox + px + (4 if io == 'i' else -4)
            s.append('      <text dominant-baseline="central" font-family="SansSerif" '
                     'font-size="10" text-anchor="%s" x="%d" y="%d">%s</text>'
                     % (anchor, tx, oy + py, escape(name)))
        for (px, py, io, _), name in zip(ports, names):
            lx, ly = self.pin_locs[name]
            s.append('      <circ-port dir="%s" pin="%d,%d" x="%d" y="%d"/>'
                     % ('in' if io == 'i' else 'out', lx, ly, ox + px, oy + py))
        s.append('      <circ-anchor facing="east" x="%d" y="%d"/>' % (ox, oy))
        s.append('    </appear>')
        return s

    # -------------------------------------------------------------- layout
    SEQUENTIAL = ('Register', 'Counter', 'RAM', 'ROM', 'D Flip-Flop')

    def _levels(self, geo):
        """Logic depth of each component; sequential outputs start at 0."""
        driver = {}
        for c in self.comps:
            _, ports = geo[id(c)]
            for (px, py, io, w), pn in zip(ports, c.names()):
                if io == 'o' and pn in c.conn:
                    driver[c.conn[pn]] = c
        level, busy = {}, set()

        def lv(c):
            if id(c) in level:
                return level[id(c)]
            if id(c) in busy:
                return 0
            busy.add(id(c))
            _, ports = geo[id(c)]
            best = 0
            for (px, py, io, w), pn in zip(ports, c.names()):
                if io != 'o' and pn in c.conn:
                    d = driver.get(c.conn[pn])
                    if d is not None and d is not c and d.kind not in self.SEQUENTIAL:
                        best = max(best, lv(d) + 1)
            busy.discard(id(c))
            level[id(c)] = best
            return best
        for c in self.comps:
            lv(c)
        return level

    @staticmethod
    def _side(px, py, b):
        bx, by, bw, bh = b
        if px <= bx:
            return 'w'
        if px >= bx + bw:
            return 'e'
        if py <= by:
            return 'n'
        if py >= by + bh:
            return 's'
        d = {'w': px - bx, 'e': bx + bw - px, 'n': py - by, 's': by + bh - py}
        return min(d, key=d.get)

    def _routes(self, b, ports, names, conn):
        """Wires and tunnels for one component, relative to its location.
        Ports on a side closer than 30 apart fan out to a 30 pitch before
        their tunnels. Returns (wires, tunnels, extents w/e/n/s)."""
        wires, tunnels = [], []
        ext = {'w': 0, 'e': 0, 'n': 0, 's': 0}
        by_side = {'w': [], 'e': [], 'n': [], 's': []}
        for (px, py, io, w), pn in zip(ports, names):
            if pn in conn:
                by_side[self._side(px, py, b)].append((px, py, conn[pn], w))
        for side, lst in by_side.items():
            if not lst:
                continue
            horiz = side in 'we'
            sgn = -1 if side in 'wn' else 1
            facing = {'w': 'east', 'e': 'west', 'n': 'south', 's': 'north'}[side]
            lst.sort(key=lambda t: t[1] if horiz else t[0])
            along = [t[1] if horiz else t[0] for t in lst]
            tight = any(b2 - a2 < 30 for a2, b2 in zip(along, along[1:]))
            n = len(lst)
            if horiz and tight:
                centre = snap(sum(along) / n)
                targets = [centre + 30 * i - snap(15 * (n - 1)) for i in range(n)]
                # nearest-to-centre ports jog furthest out, so nothing crosses
                order = sorted(range(n), key=lambda i: -abs(targets[i] - along[i]))
                jog = {i: 10 + 10 * r for r, i in enumerate(order)}
                xend = 10 + 10 * n
                for i, (px, py, net, w) in enumerate(lst):
                    x1 = px + sgn * jog[i]
                    x2 = px + sgn * xend
                    t = targets[i]
                    wires.append(((px, py), (x1, py)))
                    if t != py:
                        wires.append(((x1, py), (x1, t)))
                    wires.append(((x1, t), (x2, t)))
                    tunnels.append((x2, t, facing, net, w))
                ext[side] = xend
                lo, hi = min(targets + along), max(targets + along)
                ext['n'] = max(ext['n'], b[1] - lo + 15)
                ext['s'] = max(ext['s'], hi - (b[1] + b[3]) + 15)
            else:
                for i, (px, py, net, w) in enumerate(lst):
                    L = 10 + (30 * i if (not horiz and tight) else 0)
                    tx, ty = (px + sgn * L, py) if horiz else (px, py + sgn * L)
                    wires.append(((px, py), (tx, ty)))
                    tunnels.append((tx, ty, facing, net, w))
                    ext[side] = max(ext[side], L)
        return wires, tunnels, ext

    def prune(self):
        """Drop logic whose results go nowhere: output ports on nets nothing
        else uses are disconnected, components left with no connected output
        are removed, and splitters lose parts nothing uses; repeated until
        nothing changes. (Generic helpers such as wide.py build whole words
        of which a caller may use a few bits.) Inputs are never touched, so
        a misspelt input net is still reported as a net with one connection."""
        while True:
            count = {}
            for n, _ in self.inputs + self.outputs:
                count[n] = count.get(n, 0) + 1
            for c in self.comps:
                for n in c.conn.values():
                    count[n] = count.get(n, 0) + 1
            changed = False
            keep = []
            for c in self.comps:
                if c.kind == 'Splitter':
                    if count.get(c.conn['whole'], 0) < 2:
                        changed = True
                        continue
                    parts = sorted(int(p[4:]) for p in c.conn if p.startswith('part'))
                    live = [i for i in parts if count[c.conn['part%d' % i]] > 1]
                    if not live:
                        changed = True
                        continue
                    if len(live) < len(parts):
                        changed = True
                        new = {o: i for i, o in enumerate(live)}
                        a = dict(c.attrs)
                        attrs = [('fanout', str(len(live))), ('incoming', a['incoming'])]
                        for k, v in c.attrs:
                            if k.startswith('bit'):
                                attrs.append((k, str(new[int(v)]) if v != 'none' and int(v) in new
                                              else 'none'))
                        conn = {'whole': c.conn['whole']}
                        conn.update({'part%d' % new[o]: c.conn['part%d' % o] for o in live})
                        c.attrs, c.conn = tuple(attrs), conn
                    keep.append(c)
                    continue
                _, ports = c.geometry()
                outs = [nm for nm, pt in zip(c.names(), ports) if pt[2] == 'o' and nm in c.conn]
                if outs:
                    dead = [nm for nm in outs if count[c.conn[nm]] < 2]
                    if len(dead) == len(outs):
                        changed = True
                        continue
                    for nm in dead:
                        del c.conn[nm]
                        changed = True
                keep.append(c)
            self.comps = keep
            if not changed:
                return

    def layout(self):
        """Place pins and components in columns by logic depth, connect
        every port to a tunnel named after its net; return the XML body."""
        self.prune()
        xml, wires, tunnels = [], [], []

        def tl(net):                       # tunnel length along its axis
            return 7 * len(net) + 20

        def width_of(net, w):
            if net not in self.widths:
                self.widths[net] = w
            elif self.widths[net] != w:
                raise ValueError('%s: net %s is %d bits and %d bits'
                                 % (self.name, net, self.widths[net], w))

        geo = {id(c): c.geometry() for c in self.comps}
        level = self._levels(geo)
        foot = {}
        for c in self.comps:
            b, ports = geo[id(c)]
            ws, ts, ext = self._routes(b, ports, c.names(), c.conn)
            lab = {s: 0 for s in 'wens'}
            for (tx, ty, facing, net, w) in ts:
                s = {'east': 'w', 'west': 'e', 'south': 'n', 'north': 's'}[facing]
                lab[s] = max(lab[s], tl(net))
            left = ext['w'] + lab['w'] + 10
            right = ext['e'] + lab['e'] + 10
            top = max(ext['n'] + lab['n'], 10) + 10
            bottom = max(ext['s'] + lab['s'], 10) + 10
            foot[id(c)] = (left, right, top, bottom, ws, ts)
        cols = {}
        for c in self.comps:
            cols.setdefault(level[id(c)], []).append(c)
        HMAX = 1400
        x = 60 + max([tl(n) for n, _ in self.inputs] + [40]) + 40
        # input pins
        y = 40
        for name, w in self.inputs:
            self.pin_locs[name] = (x - tl(name) - 30, y)
            y += 30
        for lvl in sorted(cols):
            y, colw = 40, 0
            for c in cols[lvl]:
                (bx, by, bw, bh), _ = geo[id(c)]
                left, right, top, bottom, _, _ = foot[id(c)]
                h = top + bh + bottom
                if y + h > HMAX and y > 40:
                    x += colw + 20
                    y, colw = 40, 0
                c.loc = (snap(x + left - bx), snap(y + top - by))
                y += h + 10
                colw = max(colw, left + bw + right)
            x += colw + 20
        ox = x + 40
        y = 40
        for name, w in self.outputs:
            self.pin_locs[name] = (ox, y)
            y += 30
        # emit
        for name, w in self.inputs:
            loc = self.pin_locs[name]
            xml.append(comp_xml('#Wiring', 'Pin', loc,
                                [('appearance', 'NewPins'), ('width', w), ('label', name)]))
            wires.append((loc, (loc[0] + 10, loc[1])))
            tunnels.append((loc[0] + 10, loc[1], 'west', name, w))
        for name, w in self.outputs:
            loc = self.pin_locs[name]
            width_of(name, w)
            xml.append(comp_xml('#Wiring', 'Pin', loc,
                                [('appearance', 'NewPins'), ('facing', 'west'), ('type', 'output'),
                                 ('width', w), ('label', name)]))
            wires.append((loc, (loc[0] - 10, loc[1])))
            tunnels.append((loc[0] - 10, loc[1], 'east', name, w))
        for c in self.comps:
            lx, ly = c.loc
            _, _, _, _, ws, ts = foot[id(c)]
            for (a, b2) in ws:
                wires.append(((lx + a[0], ly + a[1]), (lx + b2[0], ly + b2[1])))
            for (tx, ty, facing, net, w) in ts:
                width_of(net, w)
                tunnels.append((lx + tx, ly + ty, facing, net, w))
            if c.sub is not None:
                attrs = [('label', c.label)] if c.label else []
                xml.append(comp_xml(None, c.sub.name, c.loc, attrs))
            else:
                attrs = list(c.attrs) + ([('label', c.label)] if c.label else [])
                xml.append(comp_xml(KIND_LIB[c.kind], c.kind, c.loc, attrs))
        count = {}
        for t in tunnels:
            count[t[3]] = count.get(t[3], 0) + 1
        lonely = [n for n, k in count.items() if k < 2]
        if lonely:
            raise ValueError('%s: nets with one connection: %s' % (self.name, ', '.join(lonely)))
        for tx, ty, facing, net, w in tunnels:
            xml.append(comp_xml('#Wiring', 'Tunnel', (tx, ty),
                                [('facing', facing), ('width', w), ('label', net)]))
        for (a, b2) in wires:
            if a != b2:
                xml.append('    <wire from="(%d,%d)" to="(%d,%d)"/>' % (a + b2))
        return xml


def comp_xml(lib, kind, loc, attrs):
    libattr = ' lib="%d"' % LIBS.index(lib) if lib else ''
    s = ['    <comp%s loc="(%d,%d)" name="%s">' % (libattr, loc[0], loc[1], escape(kind))]
    for k, v in attrs:
        if '\n' in str(v):                     # multi-line values (ROM contents) as text
            s.append('      <a name="%s">%s</a>' % (k, escape(str(v))))
        else:
            s.append('      <a name="%s" val="%s"/>' % (k, escape(str(v), {'"': '&quot;'})))
    s.append('    </comp>')
    return '\n'.join(s)


class Project:
    def __init__(self, main, sim_limit=None):
        """sim_limit: Logisim's "iterations until oscillation" (default
        1000), to raise for circuits deeper than that."""
        self.circuits = []
        self.main = main
        self.sim_limit = sim_limit

    def circuit(self, name, title=None):
        c = Circuit(self, name, title)
        self.circuits.append(c)
        return c

    def write(self, path):
        out = ['<?xml version="1.0" encoding="UTF-8" standalone="no"?>',
               '<project source="5.1.0" version="1.0">',
               '  This file is intended to be loaded by Logisim-evolution v5.1.0'
               '(https://github.com/logisim-evolution/).',
               '  Generated by the Am29XXX tools/logisim generator; edit the generator, not this file.']
        for i, lib in enumerate(LIBS):
            out.append('  <lib desc="%s" name="%d"/>' % (lib, i))
        out.append('  <main name="%s"/>' % escape(self.main))
        if self.sim_limit:
            out += ['  <options>', '    <a name="simlimit" val="%d"/>' % self.sim_limit,
                    '  </options>']
        # Subcircuits must be laid out (pin locations known) before parents
        # use their appearance, so lay out in reverse order of use.
        bodies = {}
        for c in self.circuits:
            bodies[c.name] = c.layout()
        for c in self.circuits:
            out.append('  <circuit name="%s">' % escape(c.name))
            out.append('    <a name="appearance" val="custom"/>')
            out.append('    <a name="circuit" val="%s"/>' % escape(c.name))
            out.extend(c.appearance_xml())
            out.extend(bodies[c.name])
            out.append('  </circuit>')
        out.append('</project>')
        with open(path, 'w') as f:
            f.write('\n'.join(out) + '\n')


# ------------------------------------------------------------------ testing
class Vectors:
    """A Logisim test vector file. cols: list of (pin, width). Rows are
    dicts pin -> int, or None / missing for don't care. seq=True numbers the
    rows as one sequence (set 1), so state carries from row to row."""

    def __init__(self, cols, seq=False):
        self.cols, self.seq, self.rows = cols, seq, []

    def row(self, values):
        self.rows.append(values)

    def write(self, path):
        head = (['<set>', '<seq>'] if self.seq else []) + \
               [n if w == 1 else '%s[%d]' % (n, w) for n, w in self.cols]
        lines = [' '.join(head)]
        for i, r in enumerate(self.rows):
            f = ['1', str(i + 1)] if self.seq else []
            for n, w in self.cols:
                v = r.get(n)
                if v is None:
                    f.append('<DC>')
                elif w == 1:
                    f.append(str(v & 1))
                else:
                    f.append('0x%x' % (v & ((1 << w) - 1)))
            lines.append(' '.join(f))
        with open(path, 'w') as fh:
            fh.write('\n'.join(lines) + '\n')


def run_tests(circ_path, circuit, vector_path):
    """Run a test vector in Logisim; print the report, return failures."""
    jar = os.environ.get('LOGISIM_JAR')
    r = subprocess.run(['java', '-Djava.awt.headless=true', '-cp', jar,
                        os.path.join(HERE, 'RunTests.java'), circ_path, circuit, vector_path],
                       capture_output=True, text=True)
    out = (r.stdout + r.stderr).replace('\r', '\n')
    keep = [ln for ln in out.split('\n') if ln.strip() and not ln.strip().isdigit()]
    print('\n'.join(keep[:60]))
    return r.returncode


def main(build, circ_path, vec_path=None, circuit=None, vectors=None):
    """Common driver for <part>_logisim.py: build the project, write it,
    and (unless --no-test) write and run the test vectors."""
    project = build()
    os.makedirs(os.path.dirname(os.path.abspath(circ_path)), exist_ok=True)
    project.write(circ_path)
    print('wrote', circ_path)
    if vectors is None or '--no-test' in sys.argv:
        return 0
    os.makedirs(os.path.dirname(os.path.abspath(vec_path)), exist_ok=True)
    vectors().write(vec_path)
    failed = run_tests(circ_path, circuit or project.main, vec_path)
    if failed:
        print('LOGISIM TEST FAILED')
        return 1
    print('LOGISIM TEST PASSED')
    return 0


# ------------------------------------------------------------- expressions
import ast as _ast  # noqa: E402


def _expr(c, node, width):
    if isinstance(node, _ast.Name):
        return node.id
    if isinstance(node, _ast.Constant):
        return c.const(int(node.value), width)
    if isinstance(node, _ast.UnaryOp) and isinstance(node.op, _ast.Invert):
        return c.NOT(_expr(c, node.operand, width), width=width)
    if isinstance(node, _ast.BinOp):
        kind = {_ast.BitOr: 'OR Gate', _ast.BitAnd: 'AND Gate', _ast.BitXor: 'XOR Gate'}[type(node.op)]
        terms = []

        def flat(n):
            if isinstance(n, _ast.BinOp) and type(n.op) is type(node.op):
                flat(n.left)
                flat(n.right)
            else:
                terms.append(_expr(c, n, width))
        flat(node)
        return c.gate(kind, terms, width=width)
    raise ValueError('expr: unsupported ' + _ast.dump(node))


def _circuit_expr(self, text, out=None, width=1):
    """Gates for a boolean expression over nets: ~ & | ^, names, 0/1.
    Python precedence applies (~ then & then ^ then |)."""
    net = _expr(self, _ast.parse(text, mode='eval').body, width)
    if out is None:
        return net
    if net in self.consts:                    # a constant: buffer it
        self.add('Buffer', [('width', width)], out=out, **{'in': net})
    else:
        self.rename(net, out)
    return out


def _rename(self, old, new):
    for comp in self.comps:
        for k, v in comp.conn.items():
            if v == old:
                comp.conn[k] = new
    if old in self.widths:
        self.widths[new] = self.widths.pop(old)


Circuit.expr = _circuit_expr
Circuit.rename = _rename


def _rom(self, addr, data, aw, dw, table, label=None):
    """A ROM (addr aw bits -> data dw bits) holding table[0 .. 2**aw-1]."""
    words = []                              # runs of 4 or more as N*value
    k = 0
    while k < len(table):
        n = 1
        while k + n < len(table) and table[k + n] == table[k]:
            n += 1
        words += ['%d*%x' % (n, table[k])] if n >= 4 else ['%x' % table[k]] * n
        k += n
    rows = [' '.join(words[i:i + 8]) for i in range(0, len(words), 8)]
    contents = 'addr/data: %d %d\n%s\n' % (aw, dw, '\n'.join(rows))
    self.add('ROM', [('addrWidth', aw), ('dataWidth', dw), ('appearance', 'logisim_evolution'),
                     ('contents', contents)], label=label, addr=addr, data=data)
    return data


Circuit.rom = _rom


def _buf(self, net, width=1):
    """A buffer (one gate delay) from net; returns the new net."""
    out = self.tmp('b')
    self.add('Buffer', [('width', width)], out=out, **{'in': net})
    return out


Circuit.add_buf = _buf
