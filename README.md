# ms-doc-format-skill

Skill de referência para parsing e depuração do formato binário Microsoft Word 97-2003 (`.doc`), baseado na especificação [MS-DOC] e em observações empíricas acumuladas durante implementação.

O objetivo deste repositório é fornecer uma base prática para agentes, automações ou desenvolvedores que precisem entender estruturas como FIB, FKPs PAPX/CHPX, STSH, listas, Piece Table (CLX/PlcPcd), formas flutuantes e SPRMs relevantes.

## O que este skill cobre

- offsets e campos importantes do FIB
- estruturas FKP de parágrafo (`PAPX`) e caractere (`CHPX`)
- StyleSheet (`STSH`) e layout de `StdfBase`
- tabelas de listas (`PlcfLst`, `PlfLfo`, `LSTF`, `LVL`, `LFOLVL`)
- Piece Table (`CLX` / `PlcPcd`)
- SPRMs importantes, com ênfase em casos que costumam gerar bugs
- pitfalls empíricos de arquivos `.doc` reais

## Estrutura do repositório

- [SKILL.md](./SKILL.md): definição do skill e conteúdo principal de referência
- [references/fib.md](./references/fib.md): notas sobre o File Information Block
- [references/fkp-papx.md](./references/fkp-papx.md): FKPs de propriedades de parágrafo
- [references/fkp-chpx.md](./references/fkp-chpx.md): FKPs de propriedades de caractere
- [references/stsh.md](./references/stsh.md): StyleSheet e estruturas relacionadas
- [references/listdata.md](./references/listdata.md): estruturas de listas
- [references/plcfspa.md](./references/plcfspa.md): formas flutuantes e `PlcfSpa`
- [scripts/dump_fkp.py](./scripts/dump_fkp.py): utilitário para inspecionar FKPs PAPX/CHPX em arquivos `.doc`
- `references/Word97-2007BinaryFileFormat(doc)Specification.pdf`: cópia local da especificação usada como fonte principal

## Como usar este repositório como skill

Este projeto foi organizado para ser usado como um skill baseado em `SKILL.md`.

Em um repositório que consome skills do GitHub Copilot, o formato esperado normalmente é:

```text
.github/
  skills/
    ms-doc-format/
      SKILL.md
      references/
      scripts/
```

Na prática, este repositório funciona como a fonte do conteúdo desse diretório. O arquivo [SKILL.md](./SKILL.md) concentra:

- o nome e a descrição do skill
- quando ele deve ser usado
- o corpo principal da referência técnica
- exemplos e alertas sobre armadilhas frequentes

## Uso recomendado

Use este skill quando estiver implementando ou depurando:

- leitura de streams `WordDocument`, `0Table` e `1Table`
- parsing de `FIB`, `STSH`, `CLX` e `Piece Table`
- resolução de estilos e levels de lista
- detecção de headings, listas numeradas e drop caps
- interpretação de SPRMs em `grpprl`

Ele é especialmente útil para evitar erros recorrentes, como:

- tratar `0xC615` como `sprmPNumpr` em vez de `sprmPChgTabs`
- ler `stk` do `word0` do `StdfBase` em vez do `word1`
- assumir que `fcStshf == 0` é inválido
- tentar detectar drop cap por heurística textual em vez de `sprmPDcs`

## Script de diagnóstico

O script [scripts/dump_fkp.py](./scripts/dump_fkp.py) ajuda a inspecionar FKPs em um `.doc` real.

### Requisito

```bash
pip install compoundfiles
```

### Exemplos

```bash
python scripts/dump_fkp.py arquivo.doc
python scripts/dump_fkp.py arquivo.doc --papx
python scripts/dump_fkp.py arquivo.doc --chpx --max-fkp 10
```

O script:

- abre o container OLE do arquivo `.doc`
- lê o `WordDocument` e escolhe `0Table` ou `1Table` via `fWhichTbl`
- extrai offsets principais do FIB
- percorre FKPs PAPX e/ou CHPX
- decodifica `grpprl` e imprime SPRMs encontrados

## Fonte principal

A principal fonte normativa está em `references/Word97-2007BinaryFileFormat(doc)Specification.pdf`.

O conteúdo do skill complementa a especificação com observações práticas e correções de armadilhas encontradas durante implementação, o que torna o material mais útil para debugging do que uma leitura isolada da spec.

## Manutenção

Ao atualizar este skill, prefira:

- registrar descobertas empíricas diretamente em [SKILL.md](./SKILL.md) quando forem regras gerais ou pitfalls importantes
- manter detalhes de estruturas em arquivos específicos dentro de [references](./references)
- adicionar exemplos reproduzíveis ao script ou à documentação quando um bug novo for confirmado