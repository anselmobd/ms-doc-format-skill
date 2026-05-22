# STSH — StyleSheet

O STSH define os estilos do documento. Fica na **table stream** no offset
`fcStshf` com tamanho `lcbStshf` (lidos do FIB em 0x00A2/0x00A6).

> **Guard crítico:** `fcStshf` pode ser **0** (STSH no início da table stream).
> Usar `fc < 0` como guard (não `fc <= 0`).

## Estrutura do STSH

```
[0..1]          cbStshi   (2 bytes) — tamanho da Stshi (não conta estes 2 bytes)
[2..cbStshi+1]  Stshi     — cabeçalho do stylesheet
[cbStshi+2 ..]  STD[]     — array de cstd entradas
```

### Campos da Stshi (a partir do offset 2 do STSH)

| Offset na Stshi | Campo | Tamanho | Descrição |
|----------------|-------|---------|-----------|
| 0 | `cstd` | 2 | Número de estilos no array |
| 2 | `cbSTDBaseInFile` | 2 | Tamanho do StdfBase em cada STD |
| 4 | `fStdStylenameWritten` | 1 | Flag |
| ... | ... | ... | outros campos |

Em Python: `cstd = stsh[2:4]`, `cbSTDBase = stsh[4:6]` (usando offsets absolutos).

## Estrutura de cada STD

```
[std_base+0 .. std_base+1]   std_size   (2 bytes) — tamanho do STD (excluindo estes 2)
[std_base+2 .. std_base+2+cbSTDBase-1]  StdfBase  (cbSTDBase bytes)
[std_base+2+cbSTDBase ..]    resto do STD (nome, UPXS, etc.)
```

> Se `std_size == 0`: estilo não definido (slot vazio). Avançar `std_base += 2`.

## Layout do StdfBase (CRÍTICO)

`cbSTDBase` é tipicamente **10 bytes** em Word 97-2003.

| Offset no StdfBase | Bytes | Campo | Descrição |
|-------------------|-------|-------|-----------|
| **+0** | 2 | **word0** | `sti[11:0]` + flags[15:12] |
| **+2** | 2 | **word1** | `stk[3:0]` + `bchUpe[15:4]` |
| +4 | 2 | `grLhd` | flags de herança |
| +6 | 2 | `istdBase` | índice do estilo base |
| +8 | 2 | `istdNext` | índice do próximo estilo |

### Extração de sti e stk

```python
word0 = unpack("<H", stsh[std_base + 2 : std_base + 4])[0]
word1 = unpack("<H", stsh[std_base + 4 : std_base + 6])[0]
sti   = word0 & 0x0FFF    # bits 0-11 do word0: built-in style ID
stk   = word1 & 0x000F    # bits 0-3  do word1: style kind
```

> ⚠️ **Bug comum:** ler `stk` de `word0 >> 12` está **errado** — esses bits são
> flags (fScratch, fInvalHeight, fHasUpe, fMassCopy), não `stk`.
> `stk` **sempre** está em `word1 & 0xF`.

### Valores de sti (built-in style IDs)

| sti | Estilo |
|-----|--------|
| 0 | Normal |
| 1 | Heading 1 |
| 2 | Heading 2 |
| 3 | Heading 3 |
| 4 | Heading 4 |
| 5 | Heading 5 |
| 6 | Heading 6 |
| 7 | Heading 7 |
| 8 | Heading 8 |
| 9 | Heading 9 |
| 65 | Default Paragraph Font |
| 4094 | estilo customizado (não built-in) |

### Valores de stk (style kind)

| stk | Tipo |
|-----|------|
| 1 | Parágrafo |
| 2 | Caractere |
| 3 | Tabela |
| 4 | Numeração |

## Mapa istd → heading_level

```python
from struct import unpack

def extrai_map_estilos_heading(table_stream: bytes, fib: dict) -> dict[int, int]:
    """Retorna {istd: level_0based} para sti 1-6 (Heading 1-6)."""
    fc  = fib.get("fcStshf",  0)
    lcb = fib.get("lcbStshf", 0)
    # Guard: fc pode ser 0 (STSH no início); usar fc < 0, não fc <= 0
    if not table_stream or fc < 0 or lcb < 6 or fc + lcb > len(table_stream):
        return {}

    stsh = table_stream[fc : fc + lcb]
    cbStshi   = unpack("<H", stsh[0:2])[0]
    cstd      = unpack("<H", stsh[2:4])[0]
    cbSTDBase = unpack("<H", stsh[4:6])[0]

    std_base = cbStshi + 2
    result = {}
    for istd in range(cstd):
        if std_base + 2 > len(stsh):
            break
        std_size = unpack("<H", stsh[std_base : std_base + 2])[0]
        if std_size > 0 and cbSTDBase >= 4 and std_base + 6 <= len(stsh):
            word0 = unpack("<H", stsh[std_base + 2 : std_base + 4])[0]
            word1 = unpack("<H", stsh[std_base + 4 : std_base + 6])[0]
            sti = word0 & 0x0FFF
            stk = word1 & 0xF
            if stk == 1 and 1 <= sti <= 6:
                result[istd] = sti - 1   # 0-based: Heading 1 → 0
        std_base += 2 + std_size

    return result
```
