import json
import os
import sys
import time
from collections import defaultdict
from gdsii.library import Library
from gdsii.elements import Boundary, SRef
from gdsii.structure import Structure

t0 = time.time()
GDS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'shiftreg_e7f285dccca5788b157d72e7fde31a92ed765c64ec86d56164426b7c1cde1625.gds2')
OUT_DIR = os.path.dirname(os.path.abspath(__file__))

with open(GDS_PATH, 'rb') as stream:
    lib = Library.load(stream)

sr = lib[-1]

layernames = {
    41: 'pwell',

    49: 'metal1',
    50: 'via',
    51: 'metal2',
    61: 'via2',
    62: 'metal3',
    30: 'via3',
    31: 'metal4',

    81: 'pin',
}
layernumbers = {v: k for k, v in layernames.items()}
m1, v1, m2, v2, m3, v3, m4 = [layernumbers[i] for i in 'metal1 via metal2 via2 metal3 via3 metal4'.split()]

boundaries_by_layer = {}


class BoundingBox(object):
    def __init__(self, x, y, w, h):
        self.x = x
        self.y = y
        self.w = w
        self.h = h

    @property
    def x2(self):
        return self.x + self.w

    @property
    def y2(self):
        return self.y + self.h

    def __repr__(self):
        return '<BoundingBox X:{}, Y:{}, W:{}, H:{}>'.format(self.x, self.y, self.w, self.h)

    def intersects(a, b):
        return not (b.x > a.x2 or b.x2 < a.x or b.y > a.y2 or b.y2 < a.y)

    def contains(self, x, y):
        return self.x <= x and self.x + self.w >= x and self.y <= y and self.y + self.h >= y


class B(object):
    def __init__(self, o):
        self.o = o
        self.xy = o.xy[:]
        self.layer = o.layer
        self.calculate_bb()

    def calculate_bb(self):
        xs = set()
        ys = set()
        for p in self.xy[:4]:
            x, y = p
            xs.add(x)
            ys.add(y)
        xs = sorted(list(xs))
        ys = sorted(list(ys))
        minx, maxx = xs[0], xs[1]
        miny, maxy = ys[0], ys[1]

        x = minx - 100
        y = miny - 100
        w = (maxx - minx) + 200
        h = (maxy - miny) + 200
        self.b = BoundingBox(x, y, w, h)

    @property
    def real_b(self):
        return BoundingBox(self.b.x + 100, self.b.y + 100, self.b.w - 200, self.b.h - 200)

    def collides(self, other):
        return self.b.intersects(other.b)

    def __repr__(self):
        return '<B X:{}, Y:{}, W:{}, H:{}>'.format(self.b.x, self.b.y, self.b.w, self.b.h)


structures = {}
for elem in list(lib):
    if type(elem) != Structure:
        continue
    name = elem.name.decode('ascii') if isinstance(elem.name, bytes) else elem.name
    structures[name] = elem

print('Structures:', list(structures.keys()))

for elem in list(sr):
    if type(elem) != Boundary:
        continue
    if elem.layer not in layernames:
        continue
    if elem.layer not in boundaries_by_layer:
        boundaries_by_layer[elem.layer] = []
    boundaries_by_layer[elem.layer].append(B(elem))


class TechMap(object):
    def __init__(self, name, *pins):
        self.name = name
        self.pins = pins


cell_translations = {
    'CNLZ': TechMap('AND2X2', ('A', (400, 6600)), ('B', (2000, 8600)), ('Y', (5200, 8600))),
    'CUWR': TechMap('NAND2X1', ('A', (400, 5800)), ('B', (3600, 10600)), ('Y', (2000, 5200))),
    'DHEA': TechMap('INVX1', ('A', (400, 3800)), ('Y', (2000, 1200))),
    'EUCC': TechMap('INVX8', ('A', (400, 5800)), ('Y', (5200, 6600))),
    'GQDV': TechMap('FILL'),
    'KZBF': TechMap('BUFX2', ('A', (400, 7800)), ('Y', (3600, 1200))),
    'LDCZ': TechMap('DFFPOSX1', ('CLK', (1200, 6800)), ('D', (2600, 8600)), ('Q', (18000, 6200))),
    'RGJP': TechMap('NOR2X1', ('A', (400, 3800)), ('B', (3600, 8600)), ('Y', (2000, 6600))),
    'SSNP': TechMap('BUFX4', ('A', (400, 8600)), ('Y', (3600, 6600))),
    'TMRO': TechMap('NAND3X1', ('A', (400, 9800)), ('B', (2000, 8600)), ('C', (3600, 11800)), ('Y', (5200, 10600))),
    'TVEG': TechMap('OR2X2', ('A', (400, 3800)), ('B', (2000, 6600)), ('Y', (5200, 8600))),
    'ZAGR': TechMap('NOR3X1', ('A', (2000, 4600)), ('B', (3600, 6600)), ('C', (5200, 8600)), ('Y', (10000, 11200))),
}


cellcounter = {}


class MySRef(object):
    def __init__(self, o):
        self.angle = o.angle
        self.elflags = o.elflags
        self.mag = o.mag
        self.properties = o.properties
        self.strans = o.strans
        self.struct_name = o.struct_name.decode('ascii') if isinstance(o.struct_name, bytes) else o.struct_name
        self.xy = o.xy
        self.rotated = False
        self.flipped = False
        if self.strans not in [0, None]:
            if self.strans != 32768:
                raise Exception("angle of dangle")
            self.flipped = True
        if self.angle not in [0.0, 0, None]:
            if self.angle != 180.0:
                raise Exception("angle of meat")
            self.rotated = True
        self.structure = structures[self.struct_name]

    def map(self, nets, m1_grid, cell_size):
        self.pinmap = {}
        if self.struct_name not in cell_translations:
            raise Exception('Unknown tech {}'.format(self.struct_name))
        self.tech = cell_translations[self.struct_name]
        if self.tech.name not in cellcounter:
            cellcounter[self.tech.name] = 0
        self.name = '{}_{:04d}'.format(self.tech.name, cellcounter[self.tech.name]).lower()
        cellcounter[self.tech.name] += 1
        for pin_name, (x, y) in self.tech.pins:
            if self.flipped:
                y = -y
            if self.rotated:
                x = -x
                y = -y
            x += self.xy[0][0]
            y += self.xy[0][1]
            self.pinmap[pin_name] = None
            found_nets = set()
            gx, gy = x // cell_size, y // cell_size
            for net, element in m1_grid.get((gx, gy), ()):
                if element.contains(x, y):
                    found_nets.add(net)
            if len(found_nets) > 1:
                fn = list(found_nets)
                first, rest = fn[0], fn[1:]
                for r in rest:
                    first.join(r)
                self.pinmap[pin_name] = first
            elif len(found_nets) == 1:
                self.pinmap[pin_name] = list(found_nets)[0]

            if self.pinmap[pin_name] is not None:
                self.pinmap[pin_name].cells.add((self, pin_name))
            else:
                print('Floating pin', self.name, pin_name)

    def __repr__(self):
        pins = ', '.join('{}: {}'.format(k, v) for k, v in self.pinmap.items())
        return '<Cell {}, {}>'.format(self.name, pins)


cell_rows = {}
all_cells = []
for elem in list(sr):
    if type(elem) != SRef:
        continue
    elem = MySRef(elem)
    _, y = elem.xy[0]
    if y not in cell_rows:
        cell_rows[y] = []
    cell_rows[y].append(elem)
    all_cells.append(elem)

print('Cell rows:', len(cell_rows), 'Total cells:', len(all_cells))

for row, cells in cell_rows.items():
    for cell in cells:
        s = cell.structure
        for elem in list(s):
            if type(elem) != Boundary:
                continue
            b = B(elem)
            newxy = []
            for x, y in b.xy:
                if cell.flipped:
                    y = -y
                if cell.rotated:
                    x = -x
                    y = -y
                x += cell.xy[0][0]
                y += cell.xy[0][1]
                newxy.append((x, y))
            b.xy = newxy
            b.calculate_bb()
            if b.layer not in boundaries_by_layer:
                continue
            boundaries_by_layer[b.layer].append(b)
print('Instantiated cells.')

print('metal1 boundaries:', len(boundaries_by_layer[m1]))
print('metal2 boundaries:', len(boundaries_by_layer[m2]))
print('metal3 boundaries:', len(boundaries_by_layer[m3]))
print('metal4 boundaries:', len(boundaries_by_layer[m4]))

segcounter = 0

named = {
    (186900, 350400): "clock",
    (263700, 384400): "unlocked",
    (-1900, 269700): "in",
    (407200, 0): "vdd",
    (258400, 0): "gnd",
}


class Segmenter(object):
    def __init__(self, stackup, layers):
        self.s = stackup
        self.metal = [self.s[0], self.s[2], self.s[4], self.s[6]]
        self.l = layers
        self.sl = {}

    def segmentize_metal(self, m):
        global segcounter
        elems = self.l[m]
        n = len(elems)
        parent = list(range(n))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i

        def union(i, j):
            ri, rj = find(i), find(j)
            if ri != rj:
                parent[rj] = ri
                return True
            return False

        # Spatial hash grid for fast exact intersection detection
        cell_size = 4000
        grid = defaultdict(list)
        names = []
        for idx, elem in enumerate(elems):
            name = named.get((elem.real_b.x, elem.real_b.y))
            if name is not None:
                print('Found segment:', name)
                names.append(name)
            else:
                names.append('gen{:08d}'.format(segcounter))
            segcounter += 1

            b = elem.b
            x0, x1 = b.x // cell_size, b.x2 // cell_size
            y0, y1 = b.y // cell_size, b.y2 // cell_size
            for gx in range(x0, x1 + 1):
                for gy in range(y0, y1 + 1):
                    grid[(gx, gy)].append(idx)

        joins = 0
        for bucket in grid.values():
            blen = len(bucket)
            if blen < 2:
                continue
            for i in range(blen):
                ei = bucket[i]
                bi = elems[ei].b
                for j in range(i + 1, blen):
                    ej = bucket[j]
                    if find(ei) != find(ej) and bi.intersects(elems[ej].b):
                        union(ei, ej)
                        joins += 1

        groups = defaultdict(list)
        group_names = defaultdict(set)
        for idx in range(n):
            r = find(idx)
            groups[r].append(elems[idx])
            if not names[idx].startswith('gen'):
                group_names[r].add(names[idx])

        segs = []
        for r, group_elems in groups.items():
            if group_names[r]:
                sname = '_'.join(sorted(group_names[r]))
            else:
                sname = names[r]
            segs.append({'name': sname, 'e': group_elems})
        self.sl[m] = segs
        print('{}: {} boundaries -> {} segments ({} joins, max {} elems)'.format(
            layernames[m], n, len(segs), joins, max(len(s['e']) for s in segs)))

    def segmentize(self, f):
        for m in self.metal:
            self.segmentize_metal(m)

        layers = {}
        for layer, segments in self.sl.items():
            layers[layer] = []
            for segment in segments:
                s = {
                    'name': segment['name'],
                    'e': [(e.real_b.x, e.real_b.y, e.real_b.w, e.real_b.h) for e in segment['e']]
                }
                layers[layer].append(s)
        json.dump(layers, f)


s = Segmenter([m1, v1, m2, v2, m3, v3, m4], boundaries_by_layer)
seg_path = os.path.join(OUT_DIR, 'segments.json')
with open(seg_path, 'w') as f:
    s.segmentize(f)
print('Wrote segments.json in {:.2f}s'.format(time.time() - t0))


class NetElement(BoundingBox):
    def __init__(self, x, y, w, h, layer):
        super(NetElement, self).__init__(x, y, w, h)
        self.layer = layer


class Net(object):
    def __init__(self, name, elements, start_layer):
        self.name = name
        self.elements = [NetElement(x, y, w, h, start_layer) for x, y, w, h in elements]
        self.vias = []
        self.nc = None
        self.cells = set()

    def join(self, other):
        if other is self:
            return
        self.vias = list(set(self.vias) | set(other.vias))
        self.elements = list(set(self.elements) | set(other.elements))
        realnames = set()
        if not self.name.startswith('gen'):
            realnames.add(self.name)
        if not other.name.startswith('gen'):
            realnames.add(other.name)
        if realnames:
            self.name = '_'.join(sorted(realnames))
        for (cell, pin_name) in other.cells:
            cell.pinmap[pin_name] = self
            self.cells.add((cell, pin_name))
        self.nc.nets.discard(other)

    def __repr__(self):
        return '<Net {}>'.format(self.name)


with open(seg_path) as f:
    data = json.load(f)


class NetConnector(object):
    def __init__(self, nets, adjacency):
        self.nets = nets
        self.adj = self._get_adjacent_vias(adjacency)
        for net in self.nets:
            net.nc = self

    def _get_adjacent_vias(self, adj):
        res = {}
        for a in adj:
            layer = a[0]
            via_layers = a[1:]
            res[layer] = []
            for via_layer in via_layers:
                res[layer] += boundaries_by_layer[via_layer]
        return res

    def connect(self, f):
        print('Matching vias to nets...')
        cell_size = 4000
        via_grids = {}
        for layer, vias in self.adj.items():
            vg = defaultdict(list)
            for via in vias:
                b = via.b
                for gx in range(b.x // cell_size, b.x2 // cell_size + 1):
                    for gy in range(b.y // cell_size, b.y2 // cell_size + 1):
                        vg[(gx, gy)].append(via)
            via_grids[layer] = vg

        for net in self.nets:
            matched_vias = set()
            for element in net.elements:
                vg = via_grids[element.layer]
                seen_v = set()
                for gx in range(element.x // cell_size, element.x2 // cell_size + 1):
                    for gy in range(element.y // cell_size, element.y2 // cell_size + 1):
                        for via in vg.get((gx, gy), ()):
                            if via not in seen_v:
                                seen_v.add(via)
                                if element.intersects(via.b):
                                    matched_vias.add(via)
            net.vias = list(matched_vias)

        print('Joining nets cross-metal...')
        via_to_net = {}
        for net in list(self.nets):
            if net not in self.nets:
                continue
            for via in list(net.vias):
                if via not in via_to_net:
                    via_to_net[via] = net
                    continue
                other_net = via_to_net[via]
                if other_net is net:
                    continue
                net.join(other_net)
                for v2 in other_net.vias:
                    via_to_net[v2] = net
                via_to_net[via] = net

        print(len(self.nets), 'unique nets')

        # Build spatial grid for metal1 elements for fast pin mapping
        m1_grid = defaultdict(list)
        for net in self.nets:
            for element in net.elements:
                if element.layer != m1:
                    continue
                for gx in range(element.x // cell_size, element.x2 // cell_size + 1):
                    for gy in range(element.y // cell_size, element.y2 // cell_size + 1):
                        m1_grid[(gx, gy)].append((net, element))

        for cell in all_cells:
            cell.map(self.nets, m1_grid, cell_size)

        out_data = []
        for net in self.nets:
            out_data.append({
                'name': net.name,
                'e': [(e.x, e.y, e.w, e.h) for e in net.elements]
            })
        json.dump(out_data, f)


nets = set()
for layer, segments in data.items():
    layer = int(layer)
    for segment in segments:
        nets.add(Net(segment['name'], segment['e'], layer))

nc = NetConnector(nets, [(m1, v1), (m2, v1, v2), (m3, v2, v3), (m4, v3)])

nets_path = os.path.join(OUT_DIR, 'nets.json')
with open(nets_path, 'w') as f:
    nc.connect(f)
print('Wrote nets.json in {:.2f}s'.format(time.time() - t0))

for net in nc.nets:
    if 'unlocked' in net.name:
        print('Unlocked net:', net)

print('Propagating buffers...')
changed = None
while changed != 0:
    changed = 0
    for cell in list(all_cells):
        if not cell.tech.name.startswith('BUF'):
            continue
        a = cell.pinmap['A']
        y = cell.pinmap['Y']
        if a == y:
            print('Loop?', cell, a, y)
            continue
        a.join(y)
        all_cells.remove(cell)
        changed += 1
    print(changed, 'buffers removed.')

net_in = None
for net in nc.nets:
    if net.name == 'in':
        net_in = net
        break

# Automatically identify the 'next' (shift enable / reset_n) net connected to the input AND2X2 gate
net_next = None
for cell, pin_name in net_in.cells:
    if cell.tech.name == 'AND2X2' and pin_name in ['A', 'B']:
        other_pin = 'A' if pin_name == 'B' else 'B'
        net_next = cell.pinmap[other_pin]
        print('Auto-detected next/enable net:', net_next.name, '-> renaming to "next"')
        net_next.name = 'next'
        break

print('Discovering shift register stages...')
stages = []
cur = net_in
while True:
    next_ = None
    for cell, pin_name in cur.cells:
        if pin_name in ['A', 'B'] and cell.tech.name == 'AND2X2':
            other_pin_name = 'A' if pin_name == 'B' else 'B'
            if cell.pinmap[other_pin_name].name != 'next':
                continue
            y = cell.pinmap['Y']
            for cell2, pin_name2 in y.cells:
                if cell2.tech.name == 'DFFPOSX1' and pin_name2 == 'D':
                    next_ = cell2.pinmap['Q']
                    break
            if next_ is not None:
                break
        if cell.tech.name == 'INVX1' and pin_name == 'A':
            inv_out = cell.pinmap['Y']
            for cell2, pin_name2 in inv_out.cells:
                if cell2.tech.name == 'NOR2X1' and pin_name2 in ['A', 'B']:
                    y = cell2.pinmap['Y']
                    for cell3, pin_name3 in y.cells:
                        if cell3.tech.name == 'DFFPOSX1' and pin_name3 == 'D':
                            next_ = cell3.pinmap['Q']
                            break
                    if next_ is not None:
                        break
            if next_ is not None:
                break
    if next_ is None:
        break
    cur = next_
    stages.append(next_)

print('Found', len(stages), 'shift register stages!')
stage_to_bitn = {s: i for i, s in enumerate(stages)}

print('Discovering combinatorial checks...')
net_unlocked = None
for net in nc.nets:
    if net.name == 'unlocked':
        net_unlocked = net

seen = set()
assignments = []


def _recurse(c):
    if c in stage_to_bitn:
        stage_id = stage_to_bitn[c]
        v = 'key[{}]'.format(stage_id)
        assignments.append('{} = {}'.format(c.name, v))
        return v

    source = None
    for cell, pin_name in c.cells:
        if pin_name == 'Y' and not cell.tech.name.startswith('BUF'):
            source = cell
            break
    cell = source
    if cell is None:
        raise Exception('no source for {}'.format(c))
    if cell in seen:
        raise Exception('loop? {}'.format(cell))
    seen.add(cell)

    args = ', '.join([v.name for k, v in cell.pinmap.items() if k != 'Y'])
    assignments.append('{} = {}({})'.format(c.name, cell.tech.name, args))
    if cell.tech.name.startswith('NOR2'):
        return ('NOR', (_recurse(cell.pinmap['A']), _recurse(cell.pinmap['B'])))
    elif cell.tech.name.startswith('NOR3'):
        return ('NOR', (_recurse(cell.pinmap['A']), _recurse(cell.pinmap['B']), _recurse(cell.pinmap['C'])))
    elif cell.tech.name.startswith('OR'):
        return ('OR', (_recurse(cell.pinmap['A']), _recurse(cell.pinmap['B'])))
    elif cell.tech.name.startswith('NAND2'):
        return ('NAND', (_recurse(cell.pinmap['A']), _recurse(cell.pinmap['B'])))
    elif cell.tech.name.startswith('NAND3'):
        return ('NAND', (_recurse(cell.pinmap['A']), _recurse(cell.pinmap['B']), _recurse(cell.pinmap['C'])))
    elif cell.tech.name.startswith('AND'):
        return ('AND', (_recurse(cell.pinmap['A']), _recurse(cell.pinmap['B'])))
    elif cell.tech.name.startswith('INV'):
        return ('NOT', (_recurse(cell.pinmap['A']),))
    else:
        raise Exception("Can't symbolize {}".format(cell))


top = _recurse(net_unlocked)

crap_path = os.path.join(OUT_DIR, 'crap_extracted.txt')
with open(crap_path, 'w') as f:
    for line in assignments:
        f.write(line + '\n')
print('Wrote {} combinatorial assignments to crap_extracted.txt'.format(len(assignments)))

netlist_path = os.path.join(OUT_DIR, 'netlist.v')
with open(netlist_path, 'w') as f:
    f.write('module shiftreg(\n')
    f.write('    output wire unlocked,\n')
    f.write('    input wire clock,\n')
    f.write('    input wire in\n')
    f.write(');\n\n')

    f.write('// autogenerated nets\n')
    for net in nc.nets:
        f.write('wire {};\n'.format(net.name))
    f.write('\n\n')

    f.write('// mapped cells\n')
    for cell in all_cells:
        pins = [(k, v.name) for k, v in cell.pinmap.items()]
        pindef = ', '.join('.{}({})'.format(k, v) for k, v in pins)
        f.write('{} {}({});\n'.format(cell.tech.name, cell.name, pindef))
    f.write('\n\n')

    f.write('endmodule;\n')

print('Wrote netlist.v ({} nets, {} cells) in {:.2f}s total!'.format(len(nc.nets), len(all_cells), time.time() - t0))
