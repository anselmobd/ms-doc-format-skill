#!/usr/bin/env python3
"""
dump_fkp.py — Diagnóstico de FKPs (PAPX e CHPX) de um arquivo .doc

Uso:
    python dump_fkp.py <arquivo.doc> [--papx] [--chpx] [--max-fkp N]

Requer: compoundfiles (pip install compoundfiles)
"""
import sys
import struct
import argparse
from pathlib import Path

try:
    import compoundfiles
except ImportError:
    print("Instale: pip install compoundfiles", file=sys.stderr)
    sys.exit(1)


def unpack_at(fmt, data, offset):
    size = struct.calcsize(fmt)
    return struct.unpack_from(fmt, data, offset)[0]


def le_fib(doc_stream: bytes) -> dict:
    fib = {}
    fib["wIdent"]       = unpack_at("<H", doc_stream, 0x00)
    fib["fWhichTbl"]    = (unpack_at("<H", doc_stream, 0x000A) >> 9) & 1
    # FibRgFcLcb97
    fib["fcStshf"]       = unpack_at("<i", doc_stream, 0x00A2)
    fib["lcbStshf"]      = unpack_at("<I", doc_stream, 0x00A6)
    fib["fcPlcfBtePapx"] = unpack_at("<i", doc_stream, 0x0102)
    fib["lcbPlcfBtePapx"]= unpack_at("<I", doc_stream, 0x0106)
    fib["fcPlcfBteChpx"] = unpack_at("<i", doc_stream, 0x00FA)
    fib["lcbPlcfBteChpx"]= unpack_at("<I", doc_stream, 0x00FE)
    fib["fcClx"]         = unpack_at("<i", doc_stream, 0x01A2)
    fib["lcbClx"]        = unpack_at("<I", doc_stream, 0x01A6)
    return fib


def parse_grpprl(grpprl: bytes) -> list[tuple[int, bytes]]:
    i = 0
    result = []
    while i + 1 < len(grpprl):
        sprm = struct.unpack_from("<H", grpprl, i)[0]
        i += 2
        spra = sprm >> 13
        if spra == 0:   op_len = 1
        elif spra == 1: op_len = 1
        elif spra == 2: op_len = 2
        elif spra == 3: op_len = 4
        elif spra == 4: op_len = 2
        elif spra == 5: op_len = 2
        elif spra == 6:
            if i < len(grpprl):
                op_len = grpprl[i] + 1
            else: break
        elif spra == 7: op_len = 3
        else: break
        if i + op_len <= len(grpprl):
            result.append((sprm, grpprl[i : i + op_len]))
        i += op_len
    return result


SPRM_NAMES = {
    0x2640: "sprmPOutLvl",
    0x260A: "sprmPIlvl",
    0xC615: "sprmPNumpr",
    0x0835: "sprmCFBold",
    0x0836: "sprmCFItalic",
    0x6A03: "sprmCSymbol",
}


def dump_papx_fkp(doc_stream: bytes, table_stream: bytes, fib: dict, max_fkp: int):
    fc  = fib["fcPlcfBtePapx"]
    lcb = fib["lcbPlcfBtePapx"]
    if lcb < 8:
        print("[PAPX] PlcfBtePapx muito pequeno")
        return

    plc = table_stream[fc : fc + lcb]
    n   = (lcb - 4) // 8
    print(f"[PAPX] PlcfBtePapx: n={n} FKPs")

    for i in range(min(n, max_fkp)):
        pn    = struct.unpack_from("<I", plc, (n+1)*4 + i*4)[0]
        fkp   = doc_stream[pn*512 : pn*512 + 512]
        cpara = fkp[511]
        print(f"\n  FKP pn={pn} cpara={cpara}")

        for r in range(cpara):
            fc_s    = struct.unpack_from("<I", fkp, r*4)[0]
            fc_e    = struct.unpack_from("<I", fkp, r*4+4)[0]
            bx_off  = (cpara+1)*4 + r*13
            bOffset = fkp[bx_off]

            if bOffset == 0:
                print(f"    para[{r}] fc={fc_s:#010x}..{fc_e:#010x} bOffset=0 (default)")
                continue

            papx_off = bOffset * 2
            cb = fkp[papx_off]
            if cb == 0:
                cw   = fkp[papx_off + 1]
                istd = struct.unpack_from("<H", fkp, papx_off+2)[0]
                grpprl = fkp[papx_off+4 : papx_off+4 + cw*2-2]
            else:
                istd   = struct.unpack_from("<H", fkp, papx_off+1)[0]
                grpprl = fkp[papx_off+3 : papx_off+3 + cb*2-2]

            sprms = parse_grpprl(grpprl)
            sprm_str = ", ".join(
                f"{SPRM_NAMES.get(c, f'0x{c:04X}')}={v.hex()}"
                for c, v in sprms
            )
            print(f"    para[{r}] fc={fc_s:#010x}..{fc_e:#010x} istd={istd} [{sprm_str}]")


def dump_chpx_fkp(doc_stream: bytes, table_stream: bytes, fib: dict, max_fkp: int):
    fc  = fib["fcPlcfBteChpx"]
    lcb = fib["lcbPlcfBteChpx"]
    if lcb < 8:
        print("[CHPX] PlcfBteChpx muito pequeno")
        return

    plc = table_stream[fc : fc + lcb]
    n   = (lcb - 4) // 8
    print(f"[CHPX] PlcfBteChpx: n={n} FKPs")

    for i in range(min(n, max_fkp)):
        pn   = struct.unpack_from("<I", plc, (n+1)*4 + i*4)[0]
        fkp  = doc_stream[pn*512 : pn*512 + 512]
        crun = fkp[511]
        print(f"\n  FKP pn={pn} crun={crun}")

        for r in range(crun):
            fc_s     = struct.unpack_from("<I", fkp, r*4)[0]
            fc_e     = struct.unpack_from("<I", fkp, r*4+4)[0]
            chpx_off = fkp[(crun+1)*4 + r] * 2
            if chpx_off == 0:
                print(f"    run[{r}] fc={fc_s:#010x}..{fc_e:#010x} (default)")
                continue

            cb     = fkp[chpx_off]
            grpprl = fkp[chpx_off+1 : chpx_off+1+cb]
            sprms  = parse_grpprl(grpprl)
            sprm_str = ", ".join(
                f"{SPRM_NAMES.get(c, f'0x{c:04X}')}={v.hex()}"
                for c, v in sprms
            )
            print(f"    run[{r}] fc={fc_s:#010x}..{fc_e:#010x} [{sprm_str}]")


def main():
    parser = argparse.ArgumentParser(description="Dump FKPs de .doc")
    parser.add_argument("doc_file", help="Arquivo .doc")
    parser.add_argument("--papx", action="store_true", help="Dump PAPX FKPs")
    parser.add_argument("--chpx", action="store_true", help="Dump CHPX FKPs")
    parser.add_argument("--max-fkp", type=int, default=5, help="Máx. FKPs a mostrar (default=5)")
    args = parser.parse_args()

    if not args.papx and not args.chpx:
        args.papx = args.chpx = True

    with compoundfiles.CompoundFileReader(args.doc_file) as cf:
        doc_stream   = cf.open("WordDocument").read()
        fib          = le_fib(doc_stream)
        tbl_name     = "1Table" if fib["fWhichTbl"] else "0Table"
        try:
            table_stream = cf.open(tbl_name).read()
        except Exception:
            tbl_name     = "0Table" if fib["fWhichTbl"] else "1Table"
            table_stream = cf.open(tbl_name).read()

    print(f"Arquivo: {args.doc_file}")
    print(f"Table stream: {tbl_name}")
    print(f"fWhichTbl={fib['fWhichTbl']}")
    print()

    if args.papx:
        dump_papx_fkp(doc_stream, table_stream, fib, args.max_fkp)
    if args.chpx:
        dump_chpx_fkp(doc_stream, table_stream, fib, args.max_fkp)


if __name__ == "__main__":
    main()
