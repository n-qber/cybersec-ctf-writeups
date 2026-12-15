# Slide: Address Book — as 8 entradas possíveis

| Tipo | `entry_id` | `calloc` | Campos específicos (além do header) |
|---|---:|---:|---|
| Person | `0x5984` | `0x100` | `address[100]`, `phone[16]` |
| Shop | `0x6847` | `0x148` | `address[100]`, `phone[16]`, `open_time[50]`, `business[22]` |
| **Hospital** | **`0x2975`** | **`0x1C0`** | `director[100]`, `address[100]`, `phone[16]`, `open_time[50]`, `surface`, `total_bed`, `emergency_bed`, `operating_rooms`, `awards[30]`, `cured/dead/lost` |
| Police | `0x5985` | `0x130` | `address[100]`, `phone[16]`, `open_time[50]`, `nb_policeman` |
| Fire | `0x3267` | `0x100` | `address[100]`, `phone[16]`, `nb_fireman`, `nb_trucks` |
| Association | `0x1532` | `0x120` | `address[100]`, `phone[16]`, `purpose[32]` |
| **Attraction Park** | **`0x2795`** | **`0x198`** | `director[100]`, `address[100]`, `phone[16]`, `open_time[50]`, `surface`, `nb_attraction` |
| Garden | `0x8762` | `0x120` | `address[100]`, `surface`, `open_time[50]` |

**Header comum (0x78 bytes):**

```
0x00  entry_id (u32)
0x08  next
0x10  name[100]
0x78  union (campos específicos do tipo)
```

---

## Slide 2 (opcional): o bug

`load_xml_attraction_park()` aloca **0x198** bytes, mas grava `entry_id = 0x2975` (Hospital). O dispatcher usa o `entry_id`, então o objeto passa a ser lido como `hospital_t` (**0x1C0**).

| Offset | Attraction Park (0x198) | Leitura como Hospital (0x1C0) |
|---|---|---|
| `0x188` | `print` (8 bytes) | `operating_rooms` (u16) |
| `0x18A` | `print[2..7]` | `awards[30]` |
| `0x198` | **fim da alocação** | `awards` continua... |
| `0x1A8` | próximo chunk do heap | `nb_cured`, `nb_dead`, `nb_lost` |
| `0x1B0` | próximo chunk do heap | `print` (ponteiro) |
| `0x1B8` | próximo chunk do heap | `manage_fns` (ponteiro) |

Consequência:

- `awards` começa 2 bytes dentro do `print` → leak do binário;
- `nb_cured/dead/lost` em `0x1A8` caem no chunk vizinho → leak de heap.

---

## Notas para falar

1. O programa tem 8 tipos de entrada. Cada tipo tem um `entry_id` e um tamanho de alocação diferente.
2. Todas compartilham o mesmo header de `0x78` bytes (`entry_id`, `next` e `name[100]`).
3. O dispatcher (`manage_entry`, `export_xml`, etc.) decide como interpretar o objeto **pelo `entry_id`**, não pelo tipo real da alocação.
4. O bug: o XML de attraction park grava o ID de hospital (`0x2975`) numa alocação de `0x198`, mas hospital espera `0x1C0`.
5. Hospital e attraction park só diferem a partir de `0x182`: hospital tem dois `u16` a mais antes de `awards`.
6. Por isso `awards` (0x18A) cai no meio do ponteiro `print` (0x188), e os contadores em `0x1A8` já estão fora da alocação.
7. O leak do binário vem dos bytes altos do ponteiro `print`; o leak de heap vem do `next` do person entry que está no chunk seguinte.
