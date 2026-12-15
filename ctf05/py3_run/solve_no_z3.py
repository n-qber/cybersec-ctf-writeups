import os
import sys
import time

"""
Resolução alternativa sem Z3: Propagação Determinística Top-Down O(V).
Em vez de usar um SMT solver, exploramos o fato de que a árvore combinacional
do comparador força valores determinísticos a partir de unlocked = 1:
  - NOR(a, b, ...) == 1  ==>  todos os operandos devem ser 0
  - NAND(a, b, ...) == 0 ==>  todos os operandos devem ser 1
  - AND(a, b, ...) == 1  ==>  todos os operandos devem ser 1
  - OR(a, b, ...) == 0   ==>  todos os operandos devem ser 0
  - INV(a) == v          ==>  a deve ser 1 - v
"""

t0 = time.perf_counter()
crap_file = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'crap_extracted.txt')

exprs = {}
with open(crap_file) as f:
    for line in f:
        line = line.strip()
        if not line:
            continue
        left, right = [p.strip() for p in line.split('=')]
        if right.startswith('key['):
            bit_idx = int(right.split('[')[1].split(']')[0])
            exprs[left] = ('KEY', [bit_idx])
        else:
            op = right.split('(')[0]
            ops = [o.strip() for o in right.split('(')[1].split(')')[0].split(',')]
            exprs[left] = (op, ops)

forced_bits = {}
nodes_visited = 0


def propagate(net, target_val):
    global nodes_visited
    nodes_visited += 1
    op, args = exprs[net]
    if op == 'KEY':
        bit_idx = args[0]
        if bit_idx in forced_bits and forced_bits[bit_idx] != target_val:
            raise ValueError(f'Contradiction on key[{bit_idx}]')
        forced_bits[bit_idx] = target_val
        return

    if op.startswith('INV'):
        propagate(args[0], 1 - target_val)
    elif op.startswith('NOR') and target_val == 1:
        for a in args:
            propagate(a, 0)
    elif op.startswith('NAND') and target_val == 0:
        for a in args:
            propagate(a, 1)
    elif op.startswith('AND') and target_val == 1:
        for a in args:
            propagate(a, 1)
    elif op.startswith('OR') and target_val == 0:
        for a in args:
            propagate(a, 0)
    else:
        raise ValueError(f'Non-deterministic branch at {net} = {op}({args}) == {target_val}')


propagate('unlocked', 1)

flag_int = 0
for bit_idx, val in forced_bits.items():
    if val:
        flag_int |= (1 << bit_idx)

elapsed_ms = (time.perf_counter() - t0) * 1000.0
flag_bytes = flag_int.to_bytes(40, 'big')

print(f'Input file:       {crap_file}')
print(f'Nodes visited:    {nodes_visited} / {len(exprs)}')
print(f'Bits determined:  {len(forced_bits)} / 320 (100% deterministic, zero branching!)')
print(f'Elapsed time:     {elapsed_ms:.3f} ms (no Z3 required)')
print(f'Flag (hex):       {flag_bytes.hex()}')
print(f'Flag (ascii):     {flag_bytes.decode("ascii")}')
