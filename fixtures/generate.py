#!/usr/bin/env python3
"""Make 121 synthetic test photos like the ones used in QE19.

    python3 fixtures/generate.py OUTPUT_FOLDER

Python standard library plus macOS `sips` (built into macOS) for the JPEG step.

The study used the 121 JPEGs in this folder (Bulk-000.jpg ... Bulk-120.jpg). Their
SHA-256 values are in data/CONTENTS.sha256, and check_numbers.py checks them. For a
repeat run, import those files: they are the closest match to the original.

This script exists so anyone can see that the photos are plain colour gradients and
make their own. It draws the same kind of image: 600 x 420 pixels, four gradient
patterns that repeat (photo i uses pattern i mod 4), and the same JPEG comment
"ForthTap synthetic QA image NNN; no client photography". The bytes will not match the
originals, because JPEG encoders differ. Photos made here make a new experiment.
"""
import hashlib, struct, subprocess, sys, tempfile
from pathlib import Path

W, H = 600, 420


def pixel(x, y, k):
    """Pattern k: red grows left to right, green top to bottom, blue along the diagonal."""
    r = (8 + x / 3 + 32 * k / 3) % 240
    g = (8 + y / 2 + 19 * k) % 240
    b = (8 + (x + y) / 5 + 29 * k) % 240
    return int(r), int(g), int(b)


def bmp(path, k):
    row_pad = (4 - W * 3 % 4) % 4
    rows = []
    for y in range(H - 1, -1, -1):          # BMP stores the bottom row first
        line = bytearray()
        for x in range(W):
            r, g, b = pixel(x, y, k)
            line += bytes((b, g, r))
        rows.append(bytes(line) + b'\0' * row_pad)
    body = b''.join(rows)
    header = struct.pack('<2sIHHI', b'BM', 54 + len(body), 0, 0, 54)
    info = struct.pack('<IiiHHIIiiII', 40, W, H, 1, 24, 0, len(body), 2835, 2835, 0, 0)
    path.write_bytes(header + info + body)


def with_comment(jpeg, text):
    """Insert a JPEG COM segment right after the start-of-image marker."""
    assert jpeg[:2] == b'\xff\xd8'
    data = text.encode('ascii')
    return jpeg[:2] + b'\xff\xfe' + struct.pack('>H', len(data) + 2) + data + jpeg[2:]


def main():
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    out = Path(sys.argv[1]).expanduser()
    out.mkdir(parents=True, exist_ok=False)          # never overwrite an existing folder
    with tempfile.TemporaryDirectory() as tmp:
        patterns = []
        for k in range(4):
            src, dst = Path(tmp) / f'p{k}.bmp', Path(tmp) / f'p{k}.jpg'
            bmp(src, k)
            subprocess.run(['sips', '-s', 'format', 'jpeg', '-s', 'formatOptions', '94', str(src), '--out', str(dst)],
                           check=True, capture_output=True)
            patterns.append(dst.read_bytes())
    lines = []
    for i in range(121):
        name = f'Bulk-{i:03d}.jpg'
        data = with_comment(patterns[i % 4], f'ForthTap synthetic QA image {i:03d}; no client photography')
        (out / name).write_bytes(data)
        lines.append(f'{hashlib.sha256(data).hexdigest()}  {name}')
    (out / 'fixtures.sha256').write_text('\n'.join(lines) + '\n')
    print(f'121 photos written to {out}, with fixtures.sha256. Record this hash list with your results.')


if __name__ == '__main__':
    main()
