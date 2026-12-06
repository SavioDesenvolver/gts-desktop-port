#!/usr/bin/env python3
"""
01_extract.py - Extract the Grand Truck Simulator APK and rebuild the canonical
Unity 4.6.8f1 player-data layout.

The APK stores several large Unity serialized files chopped into fixed 1 MiB
pieces named "<file>.splitN".  This tool concatenates them back byte-for-byte
(the original header's own "file size" field is used as an integrity check)
and writes a clean Data/ tree that the rest of the port pipeline consumes.

Usage:
    python tools/01_extract.py [--apk PATH] [--out DIR]
"""
import argparse
import collections
import os
import struct
import sys
import zipfile

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

UNITY_VERSION = b"4.6.8f1"


def find_default_apk():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    for cand in (
        os.path.join(here, "grand-truck-simulator-1-13.apk"),
        os.path.expanduser("~/Downloads/grand-truck-simulator-1-13.apk"),
    ):
        if os.path.isfile(cand):
            return cand
    return None


def read_serialized_header(data: bytes):
    """Return (metadata_size, file_size, version, data_offset, unity_ver) or None."""
    if len(data) < 24:
        return None
    try:
        meta, fsize, ver, doff = struct.unpack(">4I", data[:16])
        nul = data.index(b"\x00", 20)
        uv = data[20:nul].decode("ascii", "replace")
        return meta, fsize, ver, doff, uv
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apk", default=find_default_apk())
    ap.add_argument("--out", default=os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "work", "Data"))
    args = ap.parse_args()

    if not args.apk or not os.path.isfile(args.apk):
        sys.exit("APK not found. Pass --apk PATH")
    if not zipfile.is_zipfile(args.apk):
        sys.exit(f"Not a zip/apk: {args.apk}")

    print(f"[*] APK   : {args.apk}")
    print(f"[*] Output: {args.out}")

    zf = zipfile.ZipFile(args.apk)
    entries = zf.namelist()
    prefix = "assets/bin/Data/"
    data_entries = [e for e in entries if e.startswith(prefix)]

    # group split chunks:  assets/bin/Data/<base>.splitN
    groups = collections.defaultdict(list)
    for e in data_entries:
        rest = e[len(prefix):]
        if ".split" in rest:
            base, _, idx = rest.rpartition(".split")
            if idx.isdigit():
                groups[base].append(int(idx))
                continue

    os.makedirs(args.out, exist_ok=True)

    # 1. write every non-split file verbatim
    written = 0
    for e in data_entries:
        rest = e[len(prefix):]
        if rest in groups or (".split" in rest and rest.rsplit(".split", 1)[1].isdigit()):
            continue
        dest = os.path.join(args.out, rest)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with zf.open(e) as src, open(dest, "wb") as dst:
            dst.write(src.read())
        written += 1

    # 2. concatenate split groups
    rebuilt = 0
    ok = True
    for base, idxs in sorted(groups.items()):
        idxs.sort()
        if idxs != list(range(idxs[0], idxs[-1] + 1)):
            print(f"[!] {base}: non-contiguous chunks {idxs}")
        blob = b"".join(zf.read(f"{prefix}{base}.split{i}") for i in idxs)
        dest = os.path.join(args.out, base)
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "wb") as f:
            f.write(blob)
        rebuilt += 1

        hdr = read_serialized_header(blob)
        status = "?"
        if hdr:
            meta, fsize, ver, doff, uv = hdr
            match = fsize == len(blob)
            status = f"header_ok={match} unity={uv} version={ver}"
            ok = ok and match and uv.encode() == UNITY_VERSION
        print(f"[+] rebuilt {base:34} {len(idxs):3} chunks -> {len(blob):,} bytes  {status}")

    print(f"[*] Copied {written} files, rebuilt {rebuilt} split files")
    if ok:
        print("[OK] All reassembled serialized files are intact (Unity 4.6.8f1).")
    else:
        print("[!] One or more files failed integrity checks.")


if __name__ == "__main__":
    main()
