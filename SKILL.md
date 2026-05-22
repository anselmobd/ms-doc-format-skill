---
name: ms-doc-format
description: >
  Reference for the Microsoft Word 97-2003 binary format (MS-DOC / [MS-DOC] spec).
  Use this skill when implementing or debugging parsing of .doc files, including:
  FIB field offsets, FKP PAPX/CHPX structures, STSH StyleSheet, StdfBase layout,
  SPRM codes (sprmPOutLvl, sprmPIlfo, sprmPIlvl, sprmCFBold, sprmCFItalic,
  sprmCSymbol, sprmPDcs), PlcfBtePapx, PlcfBteChpx, PlcfSpa, SPA structure,
  ListData, Piece Table (CLX/PlcPcd), FIB stories (ccpText, ccpFtn, ccpTxbx).
  Also use for pitfalls and bugs found empirically during implementation.
  KEY SPRM CODES: sprmPIlfo=0x460B (list index, 2 bytes), sprmPIlvl=0x260A (list
  level, 1 byte), sprmPDcs=0x442C (drop cap, DCS struct bits 0-2=fdct).
  WARNING: 0xC615 is sprmPChgTabs (tab changes), NOT sprmPNumpr!
  WARNING: detect drop caps via sprmPDcs(0x442C) NOT by regex on short uppercase lines.
---

# MS-DOC Binary Format Reference

> **Spec oficial local:** `.github/skills/ms-doc-format/references/Word97-2007BinaryFileFormat(doc)Specification.pdf`
> Extrair texto: `pdftotext ".github/skills/ms-doc-format/references/Word97-2007BinaryFileFormat(doc)Specification.pdf" - | grep -n "..."`

Referência prática para o formato binário Word 97-2003 (extensão `.doc`),
baseada na spec [MS-DOC] da Microsoft e em experiência empírica de implementação.

## Arquivos de referência

- [FIB — File Information Block](./references/fib.md)
- [FKP PAPX — Propriedades de parágrafo](./references/fkp-papx.md)
- [FKP CHPX — Propriedades de caractere](./references/fkp-chpx.md)
- [STSH — StyleSheet](./references/stsh.md)
- [ListData — Definições de lista](./references/listdata.md)
- [PlcfSpa — Formas flutuantes](./references/plcfspa.md)

## Script de diagnóstico

- [dump_fkp.py](./scripts/dump_fkp.py) — inspeciona FKPs PAPX/CHPX de um .doc

## Estrutura geral do container OLE

Um arquivo `.doc` é um **OLE Compound File** com os streams:

| Stream | Conteúdo |
|--------|----------|
| `WordDocument` | Texto + FIB + FKPs (principal) |
| `1Table` ou `0Table` | Metadados (qual usar: bit `fWhichTblStm` no FIB[0x000A], bit 9) |
| `Data` | Objetos OLE embutidos |
| `ObjectPool` | Storage de OLE embutidos |

```python
import compoundfiles
with compoundfiles.CompoundFileReader("doc.doc") as cf:
    doc = cf.open("WordDocument").read()
    fib_flags = struct.unpack_from("<H", doc, 0x000A)[0]
    tbl_name = "1Table" if (fib_flags & 0x0200) else "0Table"
    tbl = cf.open(tbl_name).read()
```

## Pitfalls conhecidos (bugs encontrados)

### 1. Guard `fc <= 0` rejeita offset válido 0

`fcStshf` pode ser **0** — significa que o STSH está no início da table stream.
Usar `fc < 0` (não `fc <= 0`) em todos os guards de leitura de streams.

### 2. Layout do StdfBase: `stk` está no word1, não no word0

O `StdfBase` tem dois WORDs relevantes:
- **word0** (`+0`): `sti` nos bits 0–11, flags nos bits 12–15
- **word1** (`+2`): `stk` nos bits 0–3, `bchUpe` nos bits 4–15

```python
# ERRADO:
std_flags = unpack("<H", stsh[base+2 : base+4])[0]
stk = (std_flags >> 12) & 0xF   # bits 12-15 do word0 = flags, NÃO stk

# CORRETO:
word0 = unpack("<H", stsh[base+2 : base+4])[0]
word1 = unpack("<H", stsh[base+4 : base+6])[0]
sti = word0 & 0x0FFF
stk = word1 & 0xF
```

### 3. Offsets do FIB para STSH

`fcStshf` / `lcbStshf` estão em `FibRgFcLcb97[0]`, que começa em **0x9A** no
WordDocument stream. Empiricamente em Word 97-2003:

```
fib[0x00A2:0x00A6] = fcStshf   (par 1 do FibRgFcLcb97, não par 0)
fib[0x00A6:0x00AA] = lcbStshf
```

> **Nota:** a posição 0x00A2 é o par 1 do array (após cbRgFcLcb em 0x98 e start
> em 0x9A). O par 0 em 0x9A retorna 0 neste contexto; usar 0x00A2 funciona
> empiricamente.

### 4. Marcador interno `\x02{digit}` sobrevive a `_pre_processa_campos`

Os regex `\x13...\x14...\x15` não consomem `\x02`. O marcador injeta antes do
primeiro caractere do parágrafo heading e é detectado em `_sanitiza` após `splitlines()`.

### 5. `fcPlcfBtePapx` aponta para o WordDocument stream (não table stream)

As FKPs de PAPX e CHPX ficam no **WordDocument stream** (`doc_stream`).
Os FCs `a_pn[i]` são índices de página de 512 bytes: `page_offset = pn * 512`.

### 6. ⚠️ `sprmPNumpr (0xC615)` NÃO EXISTE — é `sprmPChgTabs`

Muitas fontes documentam `sprmPNumpr (0xC615)` como o SPRM que define pertencimento
de lista (ilfo + ilvl). **Isso está errado.** Segundo a spec [MS-DOC] e confirmado
empiricamente em 21 arquivos .doc reais:

- **0xC615 = `sprmPChgTabs`** (alterações de tab stops) — nunca encontrado em
  parágrafos de lista
- **0x460B = `sprmPIlfo`** (spra=2, 2 bytes LE): define `pap.ilfo` — índice 1-based
  no PlfLfo; `0` = sem lista
- **0x260A = `sprmPIlvl`** (spra=1, 1 byte): define `pap.ilvl` — nível 0–8

```python
# ERRADO — nunca encontra nada em Word 97-2003:
if sprm == 0xC615:   # sprmPNumpr — NOME ERRADO, CÓDIGO ERRADO
    ilfo = unpack("<H", operand[1:3])[0]

# CORRETO — conforme spec [MS-DOC] e arquivos reais:
if sprm == 0x460B:   # sprmPIlfo (2 bytes)
    ilfo = unpack("<H", operand[0:2])[0]
elif sprm == 0x260A:  # sprmPIlvl (1 byte)
    ilvl = operand[0]
```

> **Regra:** Sempre que um arquivo .doc tiver parágrafos de lista com 0x460B,
> detectar via `sprmPIlfo` + lookup no PlfLfo → LSTF → LVL → nfc.

### 7. Detecção de lista — 3 caminhos (em ordem de prioridade)

Um parágrafo pertence a uma lista se **qualquer** destes caminhos encontrar algo:

**Caminho 1 — `sprmPIlfo` (0x460B):** explícito, confiável.
```python
if sprm == 0x460B:
    ilfo = unpack("<H", operand[0:2])[0]   # 1-based; 0=sem lista
    # Lookup: PlfLfo[ilfo-1] → lsid → PlcfLst LSTF → LVL → nfc
```

**Caminho 2 — LSTF.rgistd (estilo vinculado):**
Cada LSTF tem `rgistd[9]` (18 bytes = 9 × uint16): `istd` do parágrafo associado a
cada nível. Se `rgistd[ilvl] == 0xFFF` → nível sem estilo. Se `rgistd[ilvl] == istd_do_parágrafo` → parágrafo pertence à lista nesse nível.

**Caminho 3 — Block-fill (consecutividade com sprmPIlvl):**
Parágrafos consecutivos que têm `sprmPIlvl` (0x260A) com mesmo ilvl formam um
"bloco". Se QUALQUER membro do bloco é detectado por caminho 1 ou 2, TODOS são
adicionados com o mesmo nfc. Útil para parágrafos de referências bibliográficas
onde o primeiro não tem `sprmPIlfo` explícito.

### 8. `lsid = 0xFFFFFFFB` é a lista built-in de headings (não numerar)

Quando `LSTF.lsid == 0xFFFFFFFB`, trata-se da lista de outline built-in do Word
(vinculada aos estilos Heading 1–9). Esses itens **não devem** ser renderizados
como lista numerada — os parágrafos já são tratados como headings via `sprmPOutLvl`
(0x2640) + STSH.

### 9. Letras capitulares (drop cap): detectar via `sprmPDcs (0x442C)`, não por heurística

Em Word 97-2003, uma letra capitular é armazenada como um **parágrafo frame separado**
contendo apenas a(s) letra(s) inicial(is) (ex.: `'T'`), seguido pelo restante do
parágrafo (`'HIS document...'`). Sem tratamento, a conversão produz duas linhas separadas.

**SPRM correto:** `0x442C = sprmPDcs` (spra=2, 2 bytes — estrutura DCS):
- bits 0–2: `fdct` — 0=sem drop cap, 1=normal, 2=na margem
- bits 3–7: `lines` — número de linhas que ocupa

```python
if sprm == 0x442C:
    dcs = struct.unpack_from('<H', operand)[0]
    if dcs & 0x07:   # fdct != 0
        drop_caps.add(fc_s)   # FC do parágrafo é uma letra capitular
```

**Confirmação empírica (doc4.doc):** `fc=0x701`, texto `b'T\r'`, operando `0x0011`:
`fdct=1` (normal), `lines=2`.

**⚠️ Armadilha:** usar regex `^[A-Z]{1,3}$` como heurística para detectar drop caps
confunde **algarismos romanos** (I, II, III) usados como rótulos de seção com letras
capitulares, unindo-os incorretamente ao parágrafo seguinte. Usar sempre `sprmPDcs`.

O parágrafo drop cap também contém `sprmPPc (0x261B)` de posicionamento, mas
`sprmPDcs` é suficiente e mais confiável para a detecção.

**Padrão de integração (sistema de marcadores):**
Injetar `'\x04'` no primeiro caractere do parágrafo frame durante `_extrai_piece_range`.
Em `_sanitiza`, bufferizar o conteúdo marcado com `\x04` e prefixar à linha seguinte:

```python
# Em _extrai_piece_range:
if drop_caps and fc_atual in drop_caps:
    chars[k] = '\x04' + chars[k]

# Em _sanitiza:
if '\x04' in linha:
    is_drop_cap = True
    linha = linha.replace('\x04', '', 1)
# ...
if is_drop_cap:
    drop_cap_buffer = conteudo   # não emitir ainda
else:
    if drop_cap_buffer:
        conteudo = drop_cap_buffer + conteudo
        drop_cap_buffer = ''
    linhas_finais.append(conteudo)
```

## Mecanismo de Listas (Word 97-2003)

Conforme spec [MS-DOC], seção "List Tables":

```
PlcfLst (table stream, offset fcPlcfLst / 0x02E2):
  cLst[2]          ← número de LSTFs
  LSTF[cLst]       ← definições das listas (28 bytes cada)
  LVL[cLst × 9]   ← ou cLst × 1 se fSimpleList=1 (LVLF + grpprl + xst)

PlfLfo (table stream, offset fcPlfLfo / 0x02EA):
  cLfo[4]          ← número de LFOs
  LFO[cLfo]        ← instâncias de lista (16 bytes cada)
  LFOLVL[...]      ← overrides por nível (8 bytes cada, se clfolvl>0)
```

### LSTF (28 bytes)

| Offset | Bytes | Campo | Descrição |
|--------|-------|-------|-----------|
| 0 | 4 | `lsid` | ID único; `0xFFFFFFFB` = outline built-in |
| 4 | 4 | `tplc` | Código de template |
| 8 | 18 | `rgistd[9]` | istd vinculado a cada nível (uint16 × 9); `0xFFF` = sem estilo |
| 26 | 1 | `flags` | bit 0: `fSimpleList` (1 nível vs 9 níveis) |
| 27 | 1 | — | reservado |

### LVLF (28 bytes) + dados variáveis

| Offset | Bytes | Campo | Descrição |
|--------|-------|-------|-----------|
| 0 | 4 | `iStartAt` | Número de início |
| 4 | 1 | `nfc` | Formato: 0=árabe, 1=maiúsc. roman, 2=minusc. roman, 3=maiusc. letra, 4=minusc. letra, 23=bullet (•), 255=none |
| 5 | 1 | `flags` | jc(2bits), fLegal(1), fNoRestart(1), fPrev(1), fPrevSpace(1), fWord6(1) |
| 6 | 9 | `rgbxchNums[9]` | Template de número (posições) |
| 15 | 1 | `ixchFollow` | 0=tab, 1=espaço, 2=nada |
| 16–23 | 8 | — | Word 6.0 compat (dxaSpace, dxaIndent) |
| 24 | 1 | `cbGrpprlChpx` | Bytes do grpprl CHPX do nível |
| 25 | 1 | `cbGrpprlPapx` | Bytes do grpprl PAPX do nível |
| 26 | 1 | `ilvlRestartLim` | Restart de nível |
| 27 | 1 | `grfhic` | Flags HTML compat |

**Ordem no disco após LVLF:** `grpprlPapx[cbGrpprlPapx]` + `grpprlChpx[cbGrpprlChpx]`
+ string XST com o template do número (uint16 de tamanho + chars uint16).

> ⚠️ **Atenção à ordem:** `cbGrpprlChpx` está no offset 24 e `cbGrpprlPapx` no
> offset 25 — os nomes são invertidos em relação à ordem no disco!

### LFO (16 bytes) + LFOLVLs

| Offset | Bytes | Campo | Descrição |
|--------|-------|-------|-----------|
| 0 | 4 | `lsid` | Referência ao LSTF com este lsid |
| 4–11 | 8 | — | reservado |
| 12 | 1 | `clfolvl` | Número de LFOLVLs de override (usualmente 0) |
| 13–15 | 3 | — | reservado |

Após todos os LFOs: `LFOLVL[sum_de_todos_clfolvl]`.

### Algoritmo de lookup (pap.ilfo → nfc)

Conforme spec [MS-DOC], seção "Paragraph List Formatting":
1. `ilfo` → indexar `PlfLfo[ilfo-1]` → obter `lsid` e verificar LFOLVLs de override
2. Se LFOLVL com `fFormatting=1` existe para `ilvl` → usar LVL do LFOLVL
3. Caso contrário → buscar LSTF com `lsid` igual no PlcfLst → usar LVL[ilvl]
4. Aplicar `lvl.grpprlPapx` ao PAP (indentação, tabs)
5. Usar `nfc`, `iStartAt`, `grpprlChpx` para renderizar o número

## CLX / Piece Table (Formato Complexo)

Word 97+ sempre usa CLX para localizar texto e propriedades.
O CLX está em `table_stream[fcClx : fcClx + lcbClx]`.

```
CLX = [clxtGrpprl*]  clxtPlcfpcd
```

Cada bloco começa com um byte `clxt`:
- `clxt = 1` (clxtGrpprl): seguido de `cb(2 bytes)` + `grpprl(cb bytes)`
- `clxt = 2` (clxtPlcfpcd): seguido de `lcb(4 bytes)` + `plcfpcd(lcb bytes)`

```python
def le_plcfpcd(clx: bytes) -> tuple[bytes, ...]:
    """Retorna (rgcp, rgpcd) do PlcPcd no CLX."""
    i = 0
    while i < len(clx):
        clxt = clx[i]; i += 1
        if clxt == 1:          # grpprl — pular
            cb = unpack_from("<H", clx, i)[0]; i += 2 + cb
        elif clxt == 2:        # PlcPcd
            lcb = unpack_from("<I", clx, i)[0]; i += 4
            plcfpcd = clx[i : i + lcb]
            n_pieces = (lcb - 4) // 12   # cada PCD = 8 bytes; CP = 4 bytes
            rgcp = plcfpcd[: (n_pieces + 1) * 4]
            rgpcd = plcfpcd[(n_pieces + 1) * 4 :]
            return rgcp, rgpcd
    return b"", b""
```

### PCD (Piece Descriptor, 8 bytes)

| Offset | Bytes | Campo | Descrição |
|--------|-------|-------|-----------|
| 0 | 2 | `prm` | flags; bit 1 (`fCompressed`) = texto ANSI comprimido |
| 2 | 4 | `fc` | Offset no WordDocument stream; se comprimido, `fc_real = fc >> 1` |
| 6 | 2 | — | reservado |

Se `fCompressed=1`: texto ANSI 1 byte/char; `fc_real = (fc & ~1) >> 1`.
Se `fCompressed=0`: texto UTF-16LE 2 bytes/char; `fc_real = fc & ~1`.

## SPRMs de parágrafo relevantes (spec [MS-DOC])

| Código | Nome (spec) | spra | Operando | Propriedade |
|--------|-------------|------|----------|-------------|
| 0x2640 | `sprmPOutLvl` | 1 | 1 byte | `pap.lvl` 0-5=heading, 9=corpo |
| 0x260A | `sprmPIlvl` | 1 | 1 byte | `pap.ilvl` nível 0-8 na lista |
| 0x460B | `sprmPIlfo` | 2 | 2 bytes LE | `pap.ilfo` índice 1-based no PlfLfo; 0=sem lista |
| 0xC60D | `sprmPChgTabsPapx` | 6 | var | alterações de tabs (só em FKPs/STSH) |
| 0xC615 | `sprmPChgTabs` | 6 | var | alterações de tabs (formato geral) |
| 0x261B | `sprmPPc` | 1 | 3 bytes | posição do parágrafo (pcVert, pcHorz) |
| 0xC63E | `sprmPAnld80` | 6 | var | compat Word 6.0 (anld); só se `pap.ilfo==2047` |

> ⚠️ **0xC615 NÃO é `sprmPNumpr`** — é `sprmPChgTabs`. O SPRM que define lista é **0x460B**.

## SPRMs de caractere relevantes

| Código | Nome | spra | Operando | Propriedade |
|--------|------|------|----------|-------------|
| 0x0835 | `sprmCFBold` | 0 | 1 byte | `chp.fBold` |
| 0x085A | `sprmCFItalic` | 0 | 1 byte | `chp.fItalic` |
| 0x6A09 | `sprmCSymbol` | 3 | 4 bytes | símbolo (`ftc`+`xchar`) |
| 0xEA3F | `sprmCSizePos` | 7 | 3 bytes | tamanho e posição |
