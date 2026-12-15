import os
import sys
import z3

crap_file = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'crap_extracted.txt')
print('Solving:', crap_file)

with open(crap_file) as f:
    d = f.read()

key = z3.BitVec('key', 320)

var = {}

for line in d.split('\n')[::-1]:
    line = line.strip()
    if not line:
        continue

    left, right = line.split('=')
    left = left.strip()
    right = right.strip()

    if right.startswith('key'):
        bit = int(right.split('[')[1].split(']')[0])
        var[left] = (key >> bit) & 1
    else:
        operation = right.split('(')[0]
        operands = right.split('(')[1].split(')')[0].split(',')
        operands = [o.strip() for o in operands]
        if operation == 'AND2X2':
            var[left] = var[operands[0]] & var[operands[1]]
        elif operation == 'INVX1':
            var[left] = (~var[operands[0]]) & 1
        elif operation == 'NAND2X1':
            var[left] = (~(var[operands[0]] & var[operands[1]])) & 1
        elif operation == 'NAND3X1':
            var[left] = (~(var[operands[0]] & var[operands[1]] & var[operands[2]])) & 1
        elif operation == 'NOR2X1':
            var[left] = (~(var[operands[0]] | var[operands[1]])) & 1
        elif operation == 'NOR3X1':
            var[left] = (~(var[operands[0]] | var[operands[1]] | var[operands[2]])) & 1
        elif operation == 'OR2X2':
            var[left] = var[operands[0]] | var[operands[1]]
        else:
            raise Exception('Unknown operation: {}'.format(operation))

s = z3.Solver()
s.add(var['unlocked'] == 1)

res = s.check()
print('Z3 check:', res)
model = s.model()

flag_int = model[key].as_long()
flag_bytes = flag_int.to_bytes(40, 'big')
print('Flag (hex):', flag_bytes.hex())
print('Flag (ascii):', flag_bytes.decode('ascii', errors='replace'))

# Also check uniqueness: is there any other solution?
s.add(key != flag_int)
print('Second solution check:', s.check())
