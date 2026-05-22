# FKP PAPX — Paragraph Properties

As FKPs de parágrafo mapeiam intervalos de FC para propriedades de parágrafo (PAP).
Ficam no stream `WordDocument` (não na table stream).

## Localização

`PlcfBtePapx` na table stream (offset via `fcPlcfBtePapx`/`lcbPlcfBtePapx` no FIB):

```
PlcfBtePapx = rgfc[(n+1) × 4 bytes] + a_pn[n × 4 bytes]
n = (lcb - 4) // 8
```

- `rgfc`: array de `n+1` FCs delimitando os intervalos
- `a_pn`: array de `n` números de página (`pn`); FKP em `pn * 512` no WordDocument

## Estrutura da FKP (512 bytes)

```
[0    ..  cpara*4+3]  rgfc: (cpara+1) FCs de 4 bytes cada
[cpara*4+4 .. 510 ]  BxPap: cpara entradas de 13 bytes cada
[511]                cpara: número de parágrafos na FKP
```

### BxPap (13 bytes por parágrafo)

| Bytes | Campo | Descrição |
|-------|-------|-----------|
| 0 | `bOffset` | Offset do PapxInFkp = `bOffset * 2` na FKP |
| 1–12 | `PHE` | Paragraph Height Entry (ignorar para extração de texto) |

> Se `bOffset == 0`: parágrafo sem PAPX (usa defaults do estilo).

## PapxInFkp

Localizado em `fkp[bOffset * 2]`:

### Caso `cb == 0` (formato longo):
```
[papx_off+0]  cb = 0
[papx_off+1]  cw        (count de WORDs)
[papx_off+2]  istd      (2 bytes LE) — índice de estilo aplicado
[papx_off+4]  grpprl    (cw*2 - 2 bytes) — propriedades explícitas
```

### Caso `cb != 0` (formato curto):
```
[papx_off+0]  cb        (count de bytes / 2, inclui istd)
[papx_off+1]  istd      (2 bytes LE)
[papx_off+3]  grpprl    (cb*2 - 2 bytes)
```

## SPRMs de parágrafo relevantes

| Código | Nome (spec [MS-DOC]) | spra | Operando | Descrição |
|--------|----------------------|------|----------|-----------|
| 0x2640 | `sprmPOutLvl` | 1 | 1 byte | Nível de outline: 0-5=heading, 9=corpo |
| 0x260A | `sprmPIlvl` | 1 | 1 byte | Nível na lista (0=primeiro) |
| 0x442C | `sprmPDcs` | 2 | 2 bytes (DCS) | Letra capitular (drop cap): `fdct` nos bits 0-2 |
| 0x460B | `sprmPIlfo` | 2 | 2 bytes LE | Índice 1-based no PlfLfo; 0=sem lista |
| 0xC60D | `sprmPChgTabsPapx` | 6 | var | Alterações de tabs (só FKPs/STSH) |
| 0xC615 | `sprmPChgTabs` | 6 | var | Alterações de tabs — **NÃO É sprmPNumpr!** |

> ⚠️ **Bug comum:** procurar 0xC615 para detectar lista → **nunca funciona**.
> Word 97-2003 usa 0x460B (sprmPIlfo) + 0x260A (sprmPIlvl), não 0xC615.

## Estrutura DCS — Drop Cap Specifier (operando de `sprmPDcs`)

Operando de 2 bytes (`short`). Spec [MS-DOC], seção DCS:

| Bits | Campo | Valores |
|------|-------|---------|
| 0–2 | `fdct` | 0 = sem drop cap, 1 = drop cap normal, 2 = drop cap na margem |
| 3–7 | `lines` | Número de linhas que a letra capitular ocupa |
| 8–15 | — | Reservado |

```python
# Detecção de parágrafo de letra capitular
if sprm == 0x442C:   # sprmPDcs
    dcs = struct.unpack_from('<H', operand)[0]
    fdct = dcs & 0x07   # bits 0-2
    if fdct != 0:
        # parágrafo é a letra capitular (drop cap frame)
        drop_caps.add(fc_s)
```

**Confirmação empírica (doc4.doc):**
- `fc=0x701`, texto `b'T\r'`, operando `0x442C = 0x1100` → uint16 LE = `0x0011`
- bits 0–2: `fdct = 1` (normal), bits 3–7: `lines = 2`

**Contexto:** Em Word 97-2003, uma letra capitular é armazenada como um parágrafo
`frame` separado (o `\'T'`), seguido do restante do parágrafo (`'HIS document...'`).
O parágrafo frame também tem `sprmPPc (0x261B)` para posicionamento relativo.
A junção correta usa detecção binária via `sprmPDcs`, **não** heurísticas de texto
(ex.: regex `^[A-Z]{1,3}$` — confunde com algarismos romanos I, II, III).

## Decodificação do grpprl

```python
def parse_grpprl(grpprl: bytes) -> dict:
    i = 0
    result = {}
    while i + 1 < len(grpprl):
        sprm = struct.unpack_from("<H", grpprl, i)[0]
        i += 2
        spra = sprm >> 13
        if spra == 0:   op_len = 1   # 1 byte
        elif spra == 1: op_len = 1   # 1 byte
        elif spra == 2: op_len = 2   # 2 bytes
        elif spra == 3: op_len = 4   # 4 bytes
        elif spra == 4: op_len = 2   # 2 bytes
        elif spra == 5: op_len = 2   # 2 bytes
        elif spra == 6:              # variável: 1 byte de tamanho + dados
            if i < len(grpprl):
                op_len = grpprl[i] + 1
            else:
                break
        elif spra == 7: op_len = 3   # 3 bytes
        else: break

        if i + op_len <= len(grpprl):
            result[sprm] = grpprl[i : i + op_len]
        i += op_len
    return result
```

## Exemplo de uso completo

```python
from struct import unpack

def extrai_props_paragrafo(doc_stream, table_stream, fib):
    """Retorna dict: FC_inicio -> {'istd': int, 'outline': int|None, 'lista': tuple|None}"""
    fc  = fib["fcPlcfBtePapx"]
    lcb = fib["lcbPlcfBtePapx"]
    plc = table_stream[fc : fc + lcb]
    n   = (lcb - 4) // 8

    a_pn = [unpack("<I", plc[(n+1)*4 + i*4 : (n+1)*4 + i*4 + 4])[0] for i in range(n)]

    result = {}
    for pn in a_pn:
        fkp = doc_stream[pn*512 : pn*512 + 512]
        cpara = fkp[511]
        rgfc_end = (cpara + 1) * 4

        for r in range(cpara):
            fc_s    = unpack("<I", fkp[r*4 : r*4+4])[0]
            bx_off  = rgfc_end + r * 13
            bOffset = fkp[bx_off]
            if bOffset == 0:
                continue

            papx_off = bOffset * 2
            cb = fkp[papx_off]
            if cb == 0:
                cw   = fkp[papx_off + 1]
                istd = unpack("<H", fkp[papx_off+2 : papx_off+4])[0]
                grpprl = fkp[papx_off+4 : papx_off+4 + cw*2-2]
            else:
                istd   = unpack("<H", fkp[papx_off+1 : papx_off+3])[0]
                grpprl = fkp[papx_off+3 : papx_off+3 + cb*2-2]

            props = parse_grpprl(grpprl)
            outline = props.get(0x2640)
            lista   = props.get(0xC615)
            result[fc_s] = {
                "istd":    istd,
                "outline": outline[0] if outline else None,
                "lista":   lista if lista else None,
            }
    return result
```
