# PlcfSpa — Caixas de Texto e Imagens Flutuantes

O `PlcfSpa` (também chamado `PlcftxbxTxt` para o conteúdo de text-boxes) mapeia
posições no texto a "shapes" (caixas, imagens) ancoradas no documento.

## Localização no FIB

| Campo FIB | Offset | Descrição |
|-----------|--------|-----------|
| `fcPlcspaMom` | **0x01DA** | Offset do PlcfSpa principal (corpo) na table stream |
| `lcbPlcspaMom` | **0x01DE** | Tamanho |
| `fcPlcspaHdr` | 0x01E2 | Offset do PlcfSpa do cabeçalho/rodapé na table stream |
| `lcbPlcspaHdr` | 0x01E6 | Tamanho |
| `fcPlcftxbxTxt` | **0x025A** | Offset do PlcftxbxTxt na table stream |
| `lcbPlcftxbxTxt` | **0x025E** | Tamanho |

> **ARMADILHA**: O offset 0x011A (frequentemente listado como `fcPlcfSpa` em docs
> informais) é na verdade `fcPlcffldMom` (field chars do corpo). Confirmado
> empiricamente e via spec Word97 §FibRgFcLcb97 (linha 8496): `fcPlcspaMom` = 0x01DA.
> O offset 0x01D6 (anterior) também está **errado** — não existe campo PlcfSpa ali.

> Esses campos estão em `FibRgFcLcb97` (offsets a partir do início do FIB).

## Estrutura do PlcfSpa

```
PlcfSpa = rgfc[(n+1) × 4] + SPA[n × 26]
n = (lcb - 4) // 30
```

### SPA (26 bytes por shape)

| Offset | Tamanho | Campo | Descrição |
|--------|---------|-------|-----------|
| 0 | 4 | `lid` | Shape ID (ESCHER layer) |
| 4 | 4 | `xa` | Left em twips |
| 8 | 4 | `ya` | Top em twips |
| 12 | 4 | `xb` | Right em twips |
| 16 | 4 | `yb` | Bottom em twips |
| 20 | 2 | `fHdr` | 0=corpo, 1=header/footer |
| 22 | 2 | `bx` | Posição relativa X |
| 24 | 2 | `by` | Posição relativa Y |
| 26 – (não existe) | | | (total = 26 bytes mesmo) |

> Nota: alguns docs listam SPA como 26 ou 28 bytes dependendo da versão.
> Em Word 97: 26 bytes. Verificar com `lcb / (n * 26 + 4)`.

## PlcftxbxTxt — Conteúdo de Text Boxes

Mapeia índices de text-box para intervalos FC no story de texto de caixas.
O texto de caixas está no story `textboxes` do `WordDocument`.

```
PlcftxbxTxt = rgfc[(n+1) × 4]   (apenas FCs, sem dados extras)
```

O story de text-boxes começa em `fib["ccpText"] + fib["ccpFtn"] + fib["ccpHdd"] + fib["ccpAtn"]` (em CPs, que para Unicode = FCs / 2; para ANSI = FCs).

## Âncoras de caixas de texto no texto principal

Quando o cursor de parágrafo encontra `\x08` (U+0008) no texto:
- Indica uma âncora de shape flutuante
- O conteúdo está no story de text-boxes, mapeado pelo `PlcftxbxTxt`
- O shape pode ser uma imagem (`\x01` = imagem inline), texto flutuante, etc.

## Marcadores de objetos no texto

| Byte | Código | Significado |
|------|--------|-------------|
| `\x01` | OLE/imagem inline | Desenho inline (DRW inline) |
| `\x08` | Âncora de shape | Caixa de texto ou imagem flutuante |

## Estratégia de extração

Para cada `\x08` no texto principal:
1. Achar o FC correspondente
2. Buscar em `PlcfSpa.rgfc` o intervalo que contém o FC
3. Recuperar o índice `i` do shape
4. Usar `PlcftxbxTxt.rgfc[i]` e `[i+1]` para delimitar o texto da caixa no story de txbx
5. Extrair o texto do story de txbx no WordDocument

### Acesso ao story de text-boxes

```python
# O story de txbx começa depois dos outros stories
txbx_start_fc = (
    fib["ccpText"] + fib["ccpFtn"] + fib["ccpHdd"] +
    fib["ccpMcr"] + fib["ccpAtn"]
) * (2 if fib["fWhichTblStm"] else 1)   # * 2 se Unicode
```

> Em documentos Word 97 típicos: todos os CPs são multiplicados por 2 para obter
> offset em bytes (Unicode UTF-16LE: 2 bytes por char).
> Verificar `fib["lid"]` ou flag de Unicode no FIB.

## Simplificação para uso atual

Em vez de seguir o story de txbx, substituir `\x08` por `[caixa de texto]` e
`\x01` por `[imagem]`/`[equação]`/`[gráfico]` (como já implementado).
Deixar a extração completa de caixas para implementação futura.
