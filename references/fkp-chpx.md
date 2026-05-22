# FKP CHPX — Character Properties

As FKPs de caractere mapeiam intervalos de FC para propriedades de run (CHP).
Ficam no stream `WordDocument` (não na table stream).

## Localização

`PlcfBteChpx` na table stream (offset via `fcPlcfBteChpx`/`lcbPlcfBteChpx` no FIB):

```
PlcfBteChpx = rgfc[(n+1) × 4 bytes] + a_pn[n × 4 bytes]
n = (lcb - 4) // 8
```

## Estrutura da FKP (512 bytes)

```
[0    ..  crun*4+3]  rgfc: (crun+1) FCs
[crun*4+4 .. 510 ]  rgb: crun offsets de 1 byte cada (BxChp)
[511]                crun: número de runs
```

### BxChp (1 byte por run)

O byte é o offset do `ChpxInFkp` = `rgb[r] * 2` na FKP.

> Se `rgb[r] == 0`: run sem CHPX (usa defaults do estilo).

## ChpxInFkp

```
[chpx_off]     cb     (1 byte) — tamanho do grpprl em bytes
[chpx_off+1 .. chpx_off+cb]  grpprl
```

## SPRMs de caractere relevantes

| Código | Nome | spra | Operando | Descrição |
|--------|------|------|----------|-----------|
| 0x0835 | `sprmCFBold` | 0 | 1 byte | 0=normal, 1=negrito, 128=toggle |
| 0x0836 | `sprmCFItalic` | 0 | 1 byte | 0=normal, 1=itálico, 128=toggle |
| 0x0837 | `sprmCFStrike` | 0 | 1 byte | 0=normal, 1=tachado simples, 128=toggle |
| 0x2826 | `sprmCFDStrike` | 1 | 1 byte | 0=normal, 1=tachado duplo, 128=toggle |
| 0x6A03 | `sprmCSymbol` | 3 | 4 bytes | Símbolo: `ftc(2) + xchar(2)` |
| 0x0800 | `sprmCFRMarkDel` | 1 | 1 byte | Revisão: deleção |
| 0x0801 | `sprmCFRMarkIns` | 1 | 1 byte | Revisão: inserção |

### Valores de sprmCFBold / sprmCFItalic / sprmCFStrike / sprmCFDStrike

| Valor | Significado |
|-------|-------------|
| 0 | Desligado |
| 1 | Ligado |
| 128 | Toggle (inverte herança do estilo base) |
| 129 | Toggle + ligar (raro; tratar como ligado) |

> Abordagem segura: `ativo = (val & 1) == 1`.
> Valor `128` puro → herança do estilo; para simplificação, tratar como desligado
> (documentos jurídicos raramente usam toggle puro sem formatação explícita).
>
> `sprmCFDStrike` (double-strikethrough) → mesma saída markdown `~~...~~` que `sprmCFStrike`.
> Se ambos estiverem no mesmo run, um único `~~` é suficiente.

## Mapeamento FC → formatação

```python
from struct import unpack

def extrai_props_caractere(doc_stream, table_stream, fib):
    """Retorna dict: FC -> {'bold': bool, 'italic': bool, 'simbolo': str|None}"""
    fc  = fib["fcPlcfBteChpx"]
    lcb = fib["lcbPlcfBteChpx"]
    plc = table_stream[fc : fc + lcb]
    n   = (lcb - 4) // 8

    a_pn = [unpack("<I", plc[(n+1)*4 + i*4 : (n+1)*4 + i*4 + 4])[0] for i in range(n)]

    result = {}
    for pn in a_pn:
        fkp  = doc_stream[pn*512 : pn*512 + 512]
        crun = fkp[511]
        for r in range(crun):
            fc_s     = unpack("<I", fkp[r*4 : r*4+4])[0]
            chpx_off = fkp[(crun+1)*4 + r] * 2
            if chpx_off == 0:
                continue
            cb     = fkp[chpx_off]
            grpprl = fkp[chpx_off+1 : chpx_off+1+cb]
            props  = parse_grpprl(grpprl)   # mesma função do fkp-papx.md

            bold_b   = props.get(0x0835)
            italic_b = props.get(0x0836)
            sym_b    = props.get(0x6A03)

            result[fc_s] = {
                "bold":    bool(bold_b   and (bold_b[0] & 1)),
                "italic":  bool(italic_b and (italic_b[0] & 1)),
                "simbolo": sym_b,
            }
    return result
```

## Aplicação de formatação em `_extrai_piece_range`

A formatação se aplica a **runs** (intervalos FC). Cada entry em `result` vale do
seu FC até o próximo FC no mapa. Para aplicar:

1. Construir lista ordenada de FC → props
2. Para cada caractere `k` com `fc_atual`, fazer bisect para achar o run ativo
3. Envolver `chars[k]` com `**` (bold) ou `*` (italic) apenas se for run completo

> **Cuidado:** aplicar apenas em texto visível. Espaços puros, `\r`, `\x07`, `\x08`
> não devem receber marcadores markdown — quebra tabelas e headings.
