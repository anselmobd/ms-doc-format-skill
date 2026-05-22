# FIB — File Information Block

O FIB é os primeiros bytes do stream `WordDocument`. Tem seções de tamanho variável,
mas em Word 97-2003 os offsets abaixo são fixos.

## Estrutura (Word 97-2003)

| Seção | Offset | Tamanho | Descrição |
|-------|--------|---------|-----------|
| `FibBase` | 0x0000 | 32 bytes | Cabeçalho fixo |
| `csw` | 0x0020 | 2 bytes | Qtd de WORDs do FibRgW97 (=14) |
| `FibRgW97` | 0x0022 | 28 bytes | Campos de 16 bits |
| `cslw` | 0x003E | 2 bytes | Qtd de DWORDs do FibRgLw97 (=22) |
| `FibRgLw97` | 0x0040 | 88 bytes | Campos de 32 bits |
| `cbRgFcLcb` | 0x0098 | 2 bytes | Qtd de pares fc/lcb (=186 para Word97) |
| `FibRgFcLcb97` | 0x009A | variável | Pares fc(4)+lcb(4) |

## Campos do FibBase

| Offset | Tamanho | Campo | Uso |
|--------|---------|-------|-----|
| 0x0000 | 2 | `wIdent` | Magic: 0xA5EC (Word doc) |
| 0x000A | 2 | `flags` | Bit 9: `fWhichTblStm` (0=`0Table`, 1=`1Table`) |

## Campos do FibRgLw97 (offsets no FIB)

| Offset FIB | Campo | Descrição |
|------------|-------|-----------|
| 0x004C | `ccpText` | Chars do corpo principal |
| 0x0050 | `ccpFtn` | Chars de notas de rodapé |
| 0x0054 | `ccpHdd` | Chars de cabeçalho/rodapé |
| 0x005C | `ccpAtn` | Chars de anotações |
| 0x0060 | `ccpEdn` | Chars de notas finais |
| 0x0064 | `ccpTxbx` | Chars de caixas de texto |

## Campos do FibRgFcLcb97 (offsets no FIB)

Cada par ocupa 8 bytes: `fc(4 bytes LE) + lcb(4 bytes LE)`.

| Offset FIB | Campo fc | Campo lcb | Descrição |
|------------|----------|-----------|-----------|
| **0x00A2** | `fcStshf` | `lcbStshf` | StyleSheet (STSH) na table stream |
| 0x00FA | `fcPlcfBteChpx` | `lcbPlcfBteChpx` | Tabela de FKPs CHPX no WordDocument |
| 0x0102 | `fcPlcfBtePapx` | `lcbPlcfBtePapx` | Tabela de FKPs PAPX no WordDocument |
| ~~0x011A~~ | ~~`fcPlcfSpa`~~ | — | **ERRO**: 0x011A é `fcPlcffldMom` (field chars), NÃO PlcfSpa! |
| 0x01A2 | `fcClx` | `lcbClx` | CLX (Piece Table) na table stream |
| **0x01DA** | `fcPlcspaMom` | `lcbPlcspaMom` | **PlcfSpa (FSPA) principal** (corpo) na table stream |
| 0x01E2 | `fcPlcspaHdr` | `lcbPlcspaHdr` | PlcfSpa do cabeçalho/rodapé na table stream |
| **0x025A** | `fcPlcftxbxTxt` | `lcbPlcftxbxTxt` | PlcftxbxTxt (CP ranges por shape na story txbx) na table stream |
| **0x02E2** | `fcPlcfLst` | `lcbPlcfLst` | PlcfLst (definições de lista LSTF+LVL) na table stream |
| **0x02EA** | `fcPlfLfo` | `lcbPlfLfo` | PlfLfo (instâncias LFO) na table stream |

> **Atenção:** `fcStshf` pode ser **0** (STSH no início da table stream).
> Guard correto: `fc < 0` (não `fc <= 0`).

## Leitura em Python

```python
from struct import unpack

def le_fib(doc_stream: bytes) -> dict:
    fib = doc_stream[:1472]
    flags = unpack("<H", fib[0x000A:0x000C])[0]
    return {
        "fWhichTblStm":    (flags >> 9) & 1,
        "ccpText":         unpack("<I", fib[0x004C:0x0050])[0],
        "ccpFtn":          unpack("<I", fib[0x0050:0x0054])[0],
        "ccpTxbx":         unpack("<I", fib[0x0064:0x0068])[0],
        "fcStshf":         unpack("<I", fib[0x00A2:0x00A6])[0],
        "lcbStshf":        unpack("<I", fib[0x00A6:0x00AA])[0],
        "fcPlcfBteChpx":   unpack("<I", fib[0x00FA:0x00FE])[0],
        "lcbPlcfBteChpx":  unpack("<I", fib[0x00FE:0x0102])[0],
        "fcPlcfBtePapx":   unpack("<I", fib[0x0102:0x0106])[0],
        "lcbPlcfBtePapx":  unpack("<I", fib[0x0106:0x010A])[0],
        # ATENÇÃO: 0x011A é fcPlcffldMom (field chars), NÃO PlcfSpa!
        # PlcfSpa real: fcPlcspaMom @ 0x01DA, lcbPlcspaMom @ 0x01DE
        "fcPlcspaMom":     unpack("<I", fib[0x01DA:0x01DE])[0],
        "lcbPlcspaMom":    unpack("<I", fib[0x01DE:0x01E2])[0],
        "fcPlcftxbxTxt":   unpack("<I", fib[0x025A:0x025E])[0],
        "lcbPlcftxbxTxt":  unpack("<I", fib[0x025E:0x0262])[0],
        "fcClx":           unpack("<I", fib[0x01A2:0x01A6])[0],
        "lcbClx":          unpack("<I", fib[0x01A6:0x01AA])[0],
        "fcPlcfLst":       unpack("<I", fib[0x02E2:0x02E6])[0],   # pair 73 de FibRgFcLcb97
        "lcbPlcfLst":      unpack("<I", fib[0x02E6:0x02EA])[0],
        "fcPlfLfo":        unpack("<I", fib[0x02EA:0x02EE])[0],   # pair 74
        "lcbPlfLfo":       unpack("<I", fib[0x02EE:0x02F2])[0],
    }
```

## Stories (CP ranges no Piece Table)

O Piece Table cobre todas as stories em sequência. Os limites são:

| Story | CP início | CP fim (exclusivo) |
|-------|-----------|-------------------|
| Corpo | 0 | `ccpText` |
| Notas de rodapé | `ccpText` | `ccpText + ccpFtn` |
| Cabeçalho/rodapé | anterior + `ccpHdd` | ... |
| Caixas de texto | ... | ... + `ccpTxbx` |
