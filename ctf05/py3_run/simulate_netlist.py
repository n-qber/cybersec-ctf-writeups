import os
import re
import sys

"""
Simulador Gate-Level da netlist.v (SIPO Shift Register + Lógica Combinacional).
Valida a flag diretamente na netlist Verilog extraída do GDS2, aplicando 320
pulsos de clock no pino serial 'in' (com 'next' = 1) e verificando 'unlocked'.
Também demonstra a vulnerabilidade de Single Point of Failure (Fault Injection)
na porta final NOR2X1 que dirige 'unlocked'.
"""

netlist_file = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), 'netlist.v')
FLAG = b'CTF-BR{A_fLaG_prINTeD_inTO_pUr3-SIlicOn}'

cell_re = re.compile(r'^(\w+)\s+(\w+)\((.*)\);$')
pin_re = re.compile(r'\.(\w+)\((\w+)\)')

dffs = []
comb_gates = []
all_nets = set()

with open(netlist_file) as f:
    for line in f:
        line = line.strip()
        m = cell_re.match(line)
        if not m:
            continue
        cell_type, cell_name, pins_str = m.groups()
        if cell_type == 'FILL':
            continue
        pins = dict(pin_re.findall(pins_str))
        all_nets.update(pins.values())
        if cell_type == 'DFFPOSX1':
            dffs.append((cell_name, pins))
        else:
            comb_gates.append((cell_type, cell_name, pins))

print(f'Loaded netlist: {netlist_file}')
print(f'  DFFPOSX1 (flip-flops): {len(dffs)}')
print(f'  Combinational gates:   {len(comb_gates)}')

# Find final gate driving 'unlocked'
unlocked_driver = [g for g in comb_gates if g[2].get('Y') == 'unlocked'][0]
print(f'  Driver of "unlocked":  {unlocked_driver[0]} {unlocked_driver[1]}({unlocked_driver[2]})')


def eval_comb(state, fault_net=None, fault_val=None):
    changed = True
    iters = 0
    while changed and iters < 200:
        changed = False
        iters += 1
        for cell_type, cell_name, pins in comb_gates:
            y = pins['Y']
            if fault_net and y == fault_net:
                val = fault_val
            elif cell_type.startswith('INV'):
                val = 1 - state[pins['A']]
            elif cell_type == 'AND2X2':
                val = state[pins['A']] & state[pins['B']]
            elif cell_type == 'OR2X2':
                val = state[pins['A']] | state[pins['B']]
            elif cell_type == 'NAND2X1':
                val = 1 - (state[pins['A']] & state[pins['B']])
            elif cell_type == 'NAND3X1':
                val = 1 - (state[pins['A']] & state[pins['B']] & state[pins['C']])
            elif cell_type == 'NOR2X1':
                val = 1 - (state[pins['A']] | state[pins['B']])
            elif cell_type == 'NOR3X1':
                val = 1 - (state[pins['A']] | state[pins['B']] | state[pins['C']])
            else:
                raise ValueError(f'Unsupported gate: {cell_type}')
            if state[y] != val:
                state[y] = val
                changed = True


def simulate_serial(bits_msb_to_lsb, fault_net=None, fault_val=None):
    state = {n: 0 for n in all_nets}
    state['next'] = 1  # Enable shift register
    eval_comb(state, fault_net, fault_val)
    unlock_cycles = []
    for cycle, bit in enumerate(bits_msb_to_lsb, start=1):
        state['in'] = bit
        eval_comb(state, fault_net, fault_val)
        # Rising clock edge: sample all D inputs simultaneously, then update Q
        next_q = {pins['Q']: state[pins['D']] for _, pins in dffs}
        state.update(next_q)
        eval_comb(state, fault_net, fault_val)
        if state['unlocked'] == 1:
            unlock_cycles.append(cycle)
    return state['unlocked'], unlock_cycles


flag_int = int.from_bytes(FLAG, 'big')
# Stage 0 holds bit 0 (LSB of flag_int), Stage 319 holds bit 319 (MSB of flag_int).
# Since bit shifted in first reaches stage 319 after 320 clocks, we feed MSB first (bit 319 -> bit 0)!
bits_msb_first = [(flag_int >> i) & 1 for i in range(319, -1, -1)]

print('\n[Test 1] Feeding correct 320-bit flag serially (MSB first -> bit 319..0):')
final_u, cycles = simulate_serial(bits_msb_first)
print(f'  Final unlocked = {final_u} | Asserted on clock cycle(s): {cycles}')
assert final_u == 1 and cycles == [320], 'Expected unlock only at cycle 320!'

print('\n[Test 2] Feeding wrong flag (1 single bit flipped at bit 0):')
bad_bits = bits_msb_first[:]
bad_bits[-1] ^= 1
final_u_bad, cycles_bad = simulate_serial(bad_bits)
print(f'  Final unlocked = {final_u_bad} | Asserted on clock cycle(s): {cycles_bad}')
assert final_u_bad == 0, 'Expected locked for wrong flag!'

print('\n[Test 3] Fault Injection PoC: all-zero key (320 zeros) + single fault on unlocked driver:')
zero_bits = [0] * 320
final_u_fi, _ = simulate_serial(zero_bits, fault_net='unlocked', fault_val=1)
print(f'  Key = 0x00...00 | Fault on {unlocked_driver[1]} (output stuck-at-1) => unlocked = {final_u_fi}')
assert final_u_fi == 1
print('\nAll netlist simulations PASSED!')
