# ShiftRegister — Engenharia Reversa de Máscara VLSI (CTF-BR)

Estudo, reprodução em Python 3, apresentação e extensões do write-up do desafio de Hardware Hacking **ShiftRegister** (máscara VLSI no processo AMI 0.35 µm em formato GDSII).

## Conteúdo do Repositório

- [relatorio_shiftregister.md](./relatorio_shiftregister.md) — Relatório completo com análise dos arquivos, passo a passo, prints de todas as etapas e novas contribuições.
- [apresentacao.html](./apresentacao.html) — Apresentação interativa em HTML (abrir direto no navegador; setas `←`/`→` navegam, `F` para tela cheia).
- [py3_run/](./py3_run/) — Scripts portados para Python 3 e novas adições:
  - [extract_py3.py](./py3_run/extract_py3.py) — Extração GDSII otimizada com **Spatial Hash Grid + Union-Find** (~2s) e detecção automática do pino `next`.
  - [rendersegments_py3.py](./py3_run/rendersegments_py3.py) e [rendernets_py3.py](./py3_run/rendernets_py3.py) — Renderização SVG das camadas Metal 1–4 e das 3.085 nets.
  - [solve_py3.py](./py3_run/solve_py3.py) — Resolução via Z3 + verificação de unicidade.
  - [solve_no_z3.py](./py3_run/solve_no_z3.py) — **Contribuição:** solver alternativo determinístico $O(V)$ sem Z3 (< 1 ms).
  - [simulate_netlist.py](./py3_run/simulate_netlist.py) — **Contribuição:** simulador gate-level da `netlist.v` + PoC de *Fault Injection* em `nor2x1_0006`.
- [prints/](./prints/) — Prints de terminal e renderizações PNG das camadas de metal e nets.
- Arquivos originais do write-up (Python 2): `extract.py`, `rendersegments.py`, `rendernets.py`, `solve.py`, `netlist.v`, `crap.txt` e `shiftreg_*.gds2`.

## Execução Rápida (Python 3)

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 1. Extrair segmentos, nets, netlist.v e equações combinacionais do GDSII (~2s)
.venv/bin/python py3_run/extract_py3.py

# 2. Resolver a flag com Z3 e com o solver determinístico O(V) sem Z3
.venv/bin/python py3_run/solve_py3.py
.venv/bin/python py3_run/solve_no_z3.py

# 3. Simular a netlist.v ciclo a ciclo + PoC de Fault Injection
.venv/bin/python py3_run/simulate_netlist.py

# 4. (Opcional) Renderizar SVGs das camadas e das nets
.venv/bin/python py3_run/rendersegments_py3.py
.venv/bin/python py3_run/rendernets_py3.py
```

---

## Write-up Original (README)

> Warning: Это Говнокод.
>
> The task was to reverse an AMI0.35um VLSI mask. The chip was a simple SIPO shift register with an internal combinatorial network that would compare the state of the shift register and output a logical 1 if the data was correct.
>
> I wrote all the stack to perform this from scratch, here's a short howto (blogpost incoming):
>
> Run `extract.py` to generate segments per layer (`segments.json`), then nets (`nets.json`), then map cells and create netlist (`netlist.v`) and dump pseudocode assignements of shift register data comparison combinatorial logic. You can comment out the invocation of segmenter.segment() to skip the slowest part of the process and continue the second half of the process (net creation) from `segments.json`.
>
> You can render the segments and nets to SVG via `render{nets,segments}.py`.
>
> Feed the assignements to `solve.py` via `crap.txt` to get the flag.
