# ListData — Estrutura de Listas

As listas no .doc são definidas pelo `ListData` na table stream e referenciadas
a partir dos PAPX dos parágrafos.

## Localização no FIB

| Campo FIB | Offset decimal | Offset hex | Descrição |
|-----------|---------------|------------|---------- |
| `fcPlcfLst` | 738 | 0x02E2 | Offset do PlcfLst na table stream |
| `lcbPlcfLst` | 742 | 0x02E6 | Tamanho do PlcfLst |
| `fcPlfLfo` | 746 | 0x02EA | Offset do PlfLfo na table stream |
| `lcbPlfLfo` | 750 | 0x02EE | Tamanho do PlfLfo |

> Esses são offsets absolutos a partir do início do WordDocument stream (FibRgFcLcb97, par 73 e 74).

## PlcfLst — Lista de definições de lista (LSTF)

```
PlcfLst = cLst(2) + LSTF[cLst]
```

### LSTF (28 bytes por lista)

| Offset | Tamanho | Campo | Descrição |
|--------|---------|-------|-----------|
| 0 | 4 | `lsid` | ID único da lista |
| 4 | 4 | `tplc` | Código de template |
| 8 | 18 | `rgistdPara[9]` | istd associado a cada nível (2 bytes × 9) |
| 26 | 1 | `flags` | bit0=fSimpleList (lista simples = 1 nível) |
| 27 | 1 | reservado |

Após todos os LSTFs, seguem `9 × cLst` LVLFs (um por nível de cada lista).

### LVLF (28 bytes por nível)

| Offset | Tamanho | Campo | Descrição |
|--------|---------|-------|-----------|
| 0 | 4 | `iStartAt` | Número de início |
| 4 | 1 | `nfc` | Formato numérico: 0=arábico, 3=romano, 4=letra maiúscula, 5=letra minúscula, 23=bullet (•), 255=none |
| 5 | 1 | `flags` | bits: jc(2), fLegal(1), fNoRestart(1), fPrev(1), fPrevSpace(1), fWord6(1) |
| 6 | 9 | `rgbxchNums[9]` | Posição dos números no template XST (zero-terminated) |
| 15 | 1 | `ixchFollow` | 0=tab, 1=espaço, 2=nada |
| 16 | 4 | `dxaSpace` | Espaço (Word 6.0) |
| 20 | 4 | `dxaIndent` | Indentação (Word 6.0) |
| 24 | 1 | `cbGrpprlChpx` | Tamanho do grpprl CHPX do nível |
| 25 | 1 | `cbGrpprlPapx` | Tamanho do grpprl PAPX do nível |
| 26 | 1 | `ilvlRestartLim` | Limite de nível para restart |
| 27 | 1 | `grfhic` | Flags de compatibilidade HTML |

> **Ordem no disco após LVLF:** `grpprlPapx` (cbGrpprlPapx bytes) + `grpprlChpx` (cbGrpprlChpx bytes) + string XST do número.
> ⚠️ cbGrpprlChpx está em offset 24 e cbGrpprlPapx em offset 25 — atenção à ordem invertida!

Após cada LVLF: `grpprl_papx` + `grpprl_chpx` + string de template do número.

## PlfLfo — Lista de instâncias de lista (LFO)

```
PlfLfo = cLfo(4) + LFO[cLfo]
```

### LFO (16 bytes)

| Offset | Tamanho | Campo | Descrição |
|--------|---------|-------|-----------|
| 0 | 4 | `lsid` | Referência à lista em PlcfLst |
| 4 | 4 | reservado |
| 8 | 4 | reservado |
| 12 | 1 | `clfolvl` | Nº de LFOLVLs de override |
| 13 | 3 | reservado |

Após todos os LFOs: `LFOLVL[sum(clfolvl)]` (overrides de nível).

## Referência nos PAPX dos parágrafos

Conforme spec [MS-DOC], seção "SPRM Definitions":

- **`sprmPIlfo` (0x460B, spra=2, 2 bytes LE):** define `pap.ilfo` — índice 1-based no PlfLfo (0 = sem lista, 2047 = compat Word 6.0)
- **`sprmPIlvl` (0x260A, spra=1, 1 byte):** define `pap.ilvl` — nível 0–8

> ⚠️ **ATENÇÃO:** 0xC615 é `sprmPChgTabs` (tab changes), **não** `sprmPNumpr`!
> O código que procura 0xC615 para listas está ERRADO e nunca encontrará nada.
> Verificado empiricamente: 21 arquivos Word 97-2003 usam ZERO instâncias de 0xC615
> em parágrafos de lista; todos usam 0x460B + 0x260A.

```python
def parse_list_sprms(grpprl: bytes) -> tuple[int, int, bool]:
    """Retorna (ilfo, ilvl, has_explicit_ilvl) do grpprl de um PAPX."""
    ilfo, ilvl, has_ilvl = 0, 0, False
    i = 0
    while i + 1 < len(grpprl):
        sprm = unpack_from("<H", grpprl, i)[0]; i += 2
        spra = sprm >> 13
        if spra == 6 and i < len(grpprl): op_len = grpprl[i] + 1
        elif spra in (0, 1): op_len = 1
        elif spra in (2, 4, 5): op_len = 2
        elif spra == 3: op_len = 4
        elif spra == 7: op_len = 3
        else: break
        if i + op_len > len(grpprl): break
        operand = grpprl[i : i + op_len]
        if sprm == 0x460B and len(operand) >= 2:   # sprmPIlfo
            ilfo = unpack("<H", operand[0:2])[0]
        elif sprm == 0x260A:                        # sprmPIlvl
            ilvl = operand[0]; has_ilvl = True
        i += op_len
    return ilfo, ilvl, has_ilvl
```

## Algoritmo para detectar parágrafo de lista

```python
from struct import unpack

def parse_numpr(operando: bytes) -> tuple[int, int] | None:
    """OBSOLETO — 0xC615 é sprmPChgTabs, não sprmPNumpr.
    Usar parse_list_sprms() acima com 0x460B (sprmPIlfo).
    """
    raise DeprecationWarning("Use sprmPIlfo (0x460B), not sprmPNumpr (0xC615)")
```

## Mapeamento ilfo → tipo de lista

```python
def carrega_listas(table_stream: bytes, fib: dict) -> dict[int, dict]:
    """Retorna {ilfo_1based: {'bullet': bool, 'lsid': int}}"""
    fc_lst  = fib.get("fcPlcfLst",  0)   # FIB offset 738 (0x2E2)
    lcb_lst = fib.get("lcbPlcfLst", 0)   # FIB offset 742 (0x2E6)
    fc_lfo  = fib.get("fcPlfLfo",   0)   # FIB offset 746 (0x2EA)
    lcb_lfo = fib.get("lcbPlfLfo",  0)   # FIB offset 750 (0x2EE)

    if lcb_lst < 2 or lcb_lfo < 4:
        return {}

    lst_data = table_stream[fc_lst : fc_lst + lcb_lst]
    lfo_data = table_stream[fc_lfo : fc_lfo + lcb_lfo]

    cLst = unpack("<H", lst_data[0:2])[0]
    lstfs = {}
    for i in range(cLst):
        off = 2 + i * 28
        lsid  = unpack("<I", lst_data[off : off+4])[0]
        flags = lst_data[off + 26]
        fSimpleList = bool(flags & 0x01)
        lstfs[lsid] = {"lsid": lsid, "simple": fSimpleList}

    cLfo = unpack("<I", lfo_data[0:4])[0]
    result = {}
    for i in range(cLfo):
        off  = 4 + i * 16
        lsid = unpack("<I", lfo_data[off : off+4])[0]
        result[i + 1] = lstfs.get(lsid, {})   # ilfo é 1-based

    return result
```

## Renderização markdown

| Tipo | ilvl | Markdown |
|------|------|----------|
| Bullet (nfc=23) | 0 | `- texto` |
| Bullet | 1 | `  - texto` |
| Bullet | 2 | `    - texto` |
| Numerado (nfc=0) | 0 | `1. texto` (ou `N.`) |
| Numerado | 1 | `  1. texto` |

> Parágrafos de lista consecutivos: separar com `\n` (não `\n\n`).
> Listas separadas por corpo de texto: usar `\n\n`.
