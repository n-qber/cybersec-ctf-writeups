# Análise, Execução e Extensão do Write-up — ShiftRegister (VLSI / Hardware Hacking CTF)

## 1. Análise dos Arquivos do Write-up

O desafio **ShiftRegister** consiste na engenharia reversa de uma máscara VLSI no processo **AMI 0.35 µm** fornecida no formato **GDSII** (`shiftreg_*.gds2`). O circuito implementa um **registrador de deslocamento SIPO** (*Serial-In, Parallel-Out*) de **320 bits** acoplado a uma rede lógica combinacional que compara o conteúdo interno e ativa o pino `unlocked = 1` quando os 320 bits correspondem à flag.

| Arquivo | Função no Write-up Original | Observações Técnicas |
| :--- | :--- | :--- |
| [README.md](./README.md) | Resumo do fluxo de execução (`extract.py` → `render*.py` → `solve.py`). | Código original foi escrito em **Python 2**. |
| [shiftreg_...gds2](./shiftreg_e7f285dccca5788b157d72e7fde31a92ed765c64ec86d56164426b7c1cde1625.gds2) | Layout físico GDSII do chip `mkShiftReg` (1,69 MB). | Contém 12 células padrão com nomes ofuscados (`CNLZ`, `CUWR`, `LDCZ`, etc.) + top-level `mkShiftReg`, distribuídas em 10 linhas (*cell rows*) com 1.106 instâncias. |
| [extract.py](./extract.py) | Pipeline principal de extração de layout para netlist e equações lógicas. | 1) Extrai retângulos das camadas `metal1`–`metal4` e `via`–`via3`; 2) Agrupa geometrias em `segments.json`; 3) Conecta camadas via `vias` gerando `nets.json`; 4) Mapeia pinos das 12 células padrão (`cell_translations`); 5) Remove buffers (`BUFX2`/`BUFX4`); 6) Rastreia os 320 estágios de `DFFPOSX1`; 7) Percorre o grafo combinacional a partir de `unlocked` e gera `netlist.v`. Possui um bug na `QuadTree` (linha 83) que torna a segmentação $O(N^2)$ e um mapeamento fixo `'gen00053908': 'next'`. |
| [rendersegments.py](./rendersegments.py) | Renderiza `segments.json` em arquivos SVG individuais por camada de metal (`layer-49.svg`, `51`, `62`, `31`). | Importa `colors` (não utilizado). |
| [rendernets.py](./rendernets.py) | Renderiza todas as 3.085 nets interconectadas (`nets.json`) em `nets.svg`. | Importa `colors` (não utilizado). |
| [netlist.v](./netlist.v) | Netlist Verilog gerada pelo `extract.py` (3.980 linhas: 2.973 wires e 994 células). | No write-up original é gerada apenas como artefato de inspeção, sem simulação. |
| [crap.txt](./crap.txt) | 642 atribuições combinacionais de `unlocked` até `key[0..319]`. | Saída textual da função `_recurse(net_unlocked)`. |
| [solve.py](./solve.py) | Constrói as restrições em **Z3** (`BitVec('key', 320)`), força `unlocked == True` e decodifica a flag em ASCII. | Usa sintaxe Python 2 (`.decode('hex')` e `hex()[2:-1]`). |

---

## 2. Passo a Passo para Execução (Ambiente Atual em Python 3)

Como os scripts originais foram escritos para Python 2, preservamos todos os arquivos originais intactos e criamos adaptações compatíveis com Python 3 em `py3_run/`:

1. **Preparar ambiente virtual e dependências** ([requirements.txt](./requirements.txt)):
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```
2. **Executar a extração do GDSII** ([extract_py3.py](./py3_run/extract_py3.py)):
   - Corrige decodificação de nomes `bytes -> str` no `python-gdsii` em Python 3;
   - Substitui a `QuadTree` quebrada ($O(N^2)$) por **Spatial Hash Grid + Union-Find** (reduzindo a extração completa de vários minutos para **~2,1 segundos**);
   - Detecta automaticamente o sinal `next` (enable do shift register) a partir da porta `AND2X2` conectada ao pino `in`.
   ```bash
   .venv/bin/python py3_run/extract_py3.py
   ```
3. **Renderizar as camadas de metal e as nets conectadas** ([rendersegments_py3.py](./py3_run/rendersegments_py3.py) e [rendernets_py3.py](./py3_run/rendernets_py3.py)):
   ```bash
   .venv/bin/python py3_run/rendersegments_py3.py
   .venv/bin/python py3_run/rendernets_py3.py
   ```
4. **Resolver a lógica combinacional com Z3 e recuperar a flag** ([solve_py3.py](./py3_run/solve_py3.py)):
   ```bash
   .venv/bin/python py3_run/solve_py3.py py3_run/crap_extracted.txt
   .venv/bin/python py3_run/solve_py3.py crap.txt
   ```

---

## 3. Execução e Prints de Cada Etapa

### Etapa 1 — Inspeção dos Arquivos e Estruturas do GDSII
![Etapa 1 — Inspeção dos arquivos e estruturas GDS2](./prints/01_inspecao_e_setup.png)

### Etapa 2 — Extração Completa do Layout GDSII (`extract_py3.py`)
A extração encontrou exatamente os mesmos números do write-up original: **3.085 nets únicas**, **112 buffers removidos**, **320 estágios do shift register**, **642 equações combinacionais** (`crap_extracted.txt`) e **2.973 wires + 994 células** (`netlist.v`), tudo em **2,06 segundos**.

![Etapa 2 — Extração do layout GDS2](./prints/02_extracao_gds2.png)

### Etapa 3 — Renderização Visual das Camadas de Metal e das Nets Conectadas

| Metal 1 (Layer 49 — 6.567 segmentos) | Metal 2 (Layer 51 — 3.669 segmentos) |
| :---: | :---: |
| ![Metal 1 (Layer 49) — 6.567 segmentos nas 10 linhas de células padrão](./prints/03a_layer_49_metal1.png) | ![Metal 2 (Layer 51) — 3.669 segmentos de roteamento intermediário](./prints/03b_layer_51_metal2.png) |

| Metal 3 (Layer 62 — 1.363 segmentos) | Metal 4 (Layer 31 — 124 segmentos) |
| :---: | :---: |
| ![Metal 3 (Layer 62) — 1.363 segmentos incluindo barramentos VDD/GND](./prints/03c_layer_62_metal3.png) | ![Metal 4 (Layer 31) — 124 segmentos superiores](./prints/03d_layer_31_metal4.png) |

**Todas as 3.085 nets interconectadas via Vias 1–3:**

![Nets Completas — Todas as 3.085 nets interconectadas via Vias 1–3](./prints/03e_nets_completo.png)

### Etapa 4 — Resolução com Z3 e Verificação do Resultado Final
Tanto o arquivo recém-extraído (`py3_run/crap_extracted.txt`) quanto o `crap.txt` original do repositório retornam `sat` com a **exata mesma flag** e `unsat` ao buscar uma segunda solução (provando unicidade matemática):

> **Flag recuperada:** `CTF-BR{A_fLaG_prINTeD_inTO_pUr3-SIlicOn}`

![Etapa 4 — Resolução com Z3 e verificação de unicidade](./prints/04_solucao_z3_flag.png)

---

## 4. Propostas de Novas Adições ao Write-up (Implementadas e Verificadas)

Para enriquecer o write-up original, propomos e implementamos **três adições complementares** cobrindo algoritmo alternativo, validação em nível de circuito e segurança ofensiva de hardware:

### Adição 1 — Resolução Alternativa em Tempo Linear $O(V)$ sem Z3 ([solve_no_z3.py](./py3_run/solve_no_z3.py))
Ao inspecionar o grafo combinacional extraído, nota-se que a árvore de comparação é **100% determinística** quando forçamos `unlocked = 1` de cima para baixo (*top-down unit propagation*):
- `NOR(a, b, ...) == 1` $\implies$ todas as entradas devem ser `0`
- `NAND(a, b, ...) == 0` $\implies$ todas as entradas devem ser `1`
- `AND(a, b, ...) == 1` $\implies$ todas as entradas devem ser `1`
- `OR(a, b, ...) == 0` $\implies$ todas as entradas devem ser `0`
- `INV(a) == v` $\implies$ `a = 1 - v`

Isso elimina completamente a necessidade de um SMT solver (Z3): o script percorre todos os **642/642 nós** com **zero ramificações** e determina os **320/320 bits** da flag em **< 1 ms** (~0,94 ms).

### Adição 2 — Simulador Gate-Level da `netlist.v` ([simulate_netlist.py](./py3_run/simulate_netlist.py))
No write-up original, `netlist.v` é gerada, mas nunca simulada. Implementamos um simulador digital em Python que carrega os **320 flip-flops `DFFPOSX1`** e as **643 portas combinacionais** diretamente da `netlist.v`, validando o comportamento físico ponta a ponta do chip:
- Injeta a flag serialmente no pino `in` (MSB primeiro, bit 319 até bit 0) com `next = 1` ao longo de **320 pulsos de `clock`**;
- Confirma que `unlocked` permanece `0` nos ciclos 1..319 e sobe para `1` **exatamente no ciclo 320**;
- Confirma que inverter apenas 1 bit da flag mantém `unlocked == 0`.

### Adição 3 — Análise de Vulnerabilidades de Hardware (Fault Injection / FIB Bypass)
Do ponto de vista de **Hardware Security**, a netlist extraída expõe duas vulnerabilidades críticas que permitiriam contornar a autenticação **sem sequer descobrir a flag de 320 bits**:
1. **Single Point of Failure (SPOF) em `nor2x1_0006`**: Toda a decisão de autenticação converge para uma única porta `NOR2X1` que dirige o sinal `unlocked`. Em um chip físico real, um atacante pode aplicar **Laser Fault Injection (LFI)**, **EMFI / Voltage Glitching** no instante da amostragem ou **microcirurgia via FIB (Focused Ion Beam)** para cortar a trilha de saída da `nor2x1_0006` e conectá-la diretamente ao barramento `vdd` (ou aterrar suas duas entradas), fazendo `unlocked = 1` mesmo com uma chave toda zerada (`0x00...00`). Esse cenário foi validado no `[Test 3]` do simulador.
2. **Ausência de Ofuscação / Camouflaging no Layout**: Apesar dos nomes das células no GDSII estarem randomizados (`CNLZ`, `LDCZ`, etc.), as geometrias internas das células padrão AMI 0.35 µm são idênticas às da biblioteca pública OSU, permitindo o mapeamento direto de todas as portas. Contramedidas reais incluiriam *gate camouflaging*, *logic locking*, registrador de saída com redundância (DMR/TMR) e detecção de falhas.

![Etapa 5 — Execução das novas adições: Solver O(V) sem Z3 + Simulador da netlist.v + PoC de Fault Injection](./prints/05_novas_adicoes_verificacao.png)
