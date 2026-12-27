#!/usr/bin/env python3
"""Convert Saal Designer project files (.sswpr / .sswprm) to/from plain ZIP.

A Saal project file is an ordinary ZIP archive (stored/deflate entries,
usually ZIP64) whose record signatures start with "SW" instead of "PK":
local header SW\\x03\\x04, central dir SW\\x01\\x02, ZIP64 end SW\\x06\\x06.
The ZIP64 locator (PK\\x06\\x07) and, in ZIP64 files, the classic end record
(PK\\x05\\x06) keep "PK"; without ZIP64 the end record is SW\\x05\\x06.
Found in ZipSG.as (`alternativeSignature`) of Saal Designer 4.7 and confirmed
on a real export. Reading accepts either prefix everywhere.

Usage:
  sswprm_zip.py unpack  project.sswprm  project.zip
  sswprm_zip.py pack    project.zip     project.sswprm
  sswprm_zip.py verify  project.sswprm   check every entry's CRC32 (the app does
                                         not, so a file damaged in transfer loads
                                         with broken, colour-shifted images)
"""
import struct
import sys

PREFIXES = (b"PK", b"SW", b"SK")  # SK: never seen, kept as a harmless alias


def convert(data: bytearray, to_saal: bool) -> bytearray:
    def sig(off, kind, saal_prefix):
        if data[off:off + 4] not in tuple(p + kind for p in PREFIXES):
            raise ValueError(f"expected ..{kind!r} at {off}, got {bytes(data[off:off + 4])!r}")
        data[off:off + 2] = saal_prefix if to_saal else b"PK"

    eocd = max(data.rfind(p + b"\x05\x06") for p in PREFIXES)
    if eocd < 0:
        raise ValueError("end-of-central-directory record not found")
    n_entries, cd_size, cd_off = struct.unpack_from("<HII", data, eocd + 10)

    loc = eocd - 20  # ZIP64 locator sits right before the EOCD
    zip64 = loc >= 0 and data[loc + 2:loc + 4] == b"\x06\x07" and data[loc:loc + 2] in PREFIXES
    # Saal keeps PK on the classic EOCD and the locator when it writes ZIP64.
    sig(eocd, b"\x05\x06", b"PK" if zip64 else b"SW")
    if zip64:
        sig(loc, b"\x06\x07", b"PK")
        z64 = struct.unpack_from("<Q", data, loc + 8)[0]
        sig(z64, b"\x06\x06", b"SW")
        n_entries, cd_size, cd_off = struct.unpack_from("<QQQ", data, z64 + 32)

    p = cd_off
    for _ in range(n_entries):
        sig(p, b"\x01\x02", b"SW")
        name_len, extra_len, comment_len = struct.unpack_from("<HHH", data, p + 28)
        local_off = struct.unpack_from("<I", data, p + 42)[0]
        if local_off == 0xFFFFFFFF:  # real offset is in the ZIP64 extra field
            e, end = p + 46 + name_len, p + 46 + name_len + extra_len
            while e < end:
                hid, hlen = struct.unpack_from("<HH", data, e)
                if hid == 1:
                    vals = struct.unpack_from("<" + "Q" * (hlen // 8), data, e + 4)
                    usize, csize = struct.unpack_from("<II", data, p + 20)[::-1]
                    i = (usize == 0xFFFFFFFF) + (csize == 0xFFFFFFFF)
                    local_off = vals[i]
                e += 4 + hlen
        sig(local_off, b"\x03\x04", b"SW")
        p += 46 + name_len + extra_len + comment_len
    return data


def verify(path):
    import io
    import zipfile
    data = convert(bytearray(open(path, "rb").read()), to_saal=False)
    with zipfile.ZipFile(io.BytesIO(bytes(data))) as z:
        bad = []
        for info in z.infolist():
            try:
                z.read(info)
            except Exception as e:  # BadZipFile on CRC mismatch
                bad.append(f"{info.filename}: {e}")
    print(f"{len(z.infolist())} entries, {len(bad)} damaged")
    for b in bad:
        print("  DAMAGED", b)
    sys.exit(1 if bad else 0)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "verify":
        return verify(sys.argv[2])
    if len(sys.argv) != 4 or sys.argv[1] not in ("pack", "unpack"):
        sys.exit(__doc__)
    mode, src_path, dst_path = sys.argv[1:]
    data = bytearray(open(src_path, "rb").read())
    open(dst_path, "wb").write(convert(data, to_saal=(mode == "pack")))


if __name__ == "__main__":
    main()
