#!/usr/bin/env python3
"""CSV column count by the brief's scanner.

For each LF-separated line, output the number of fields followed by LF.

Scanner: a double-quote toggles the in-quotes flag, except that a
double-quote immediately followed by another double-quote while inside
quotes consumes both as one literal quote and leaves the flag on.  A comma
while the flag is off is a field boundary.  The flag resets each line, so
an empty line has one field.

Equivalence used for speed: splitting a line at its double-quotes gives
pieces that alternate outside / inside quotes.  A doubled quote inside
quotes only inserts an empty piece between the pair, so the parity of
the piece index still tells whether that piece lies outside quotes
(after any run of quotes the scanner flag equals the parity flag, and
the pieces where the two could differ are empty).  Therefore the field
count is one plus the commas in the even-indexed pieces.  All scanning
of the bytes themselves is done by C-level bytes operations.
"""

import os
import sys

_QUOTE = 0x22  # "
_COMMA = b","
_QUOTE_B = b'"'


def count_fields(line: bytes) -> int:
    """Return the field count of one line (without its LF)."""
    if _QUOTE not in line:
        return line.count(_COMMA) + 1
    outside = b"".join(line.split(_QUOTE_B)[::2])
    return outside.count(_COMMA) + 1


def convert(data: bytes) -> bytes:
    """Convert whole input file bytes to whole output file bytes."""
    if not data:
        return b""
    lines = data.split(b"\n")
    if data.endswith(b"\n"):
        # The piece after the final LF is not a further line.  Empty
        # lines before it (including a last empty line, which makes the
        # file end in two LFs) are kept by split() and counted.
        lines.pop()
    out = []
    append = out.append
    # Most lines have few fields; pre-seed their encodings so the common
    # case is a plain dict hit with no formatting.
    cache = {n: b"%d\n" % n for n in range(1, 65)}
    cache_get = cache.get
    quote = _QUOTE
    comma = _COMMA
    quote_b = _QUOTE_B
    for line in lines:
        # Inlined count_fields(): a function call per line is measurable
        # on a 500,000-line file.
        if quote not in line:
            n = line.count(comma) + 1
        else:
            n = b"".join(line.split(quote_b)[::2]).count(comma) + 1
        encoded = cache_get(n)
        if encoded is None:
            encoded = b"%d\n" % n
            cache[n] = encoded
        append(encoded)
    return b"".join(out)


def _write_output(path: str, data: bytes) -> None:
    parent = os.path.dirname(os.path.abspath(path))
    os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(data)
    os.chmod(path, 0o644)


def _convert_file(in_path: str, out_path: str) -> None:
    with open(in_path, "rb") as fh:
        data = fh.read()
    _write_output(out_path, convert(data))


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) == 2:
        # Explicit input/output file paths (used by tests).  This is the
        # only mode that may write wherever the caller points it.
        _convert_file(argv[0], argv[1])
        return 0
    if argv:
        sys.stderr.write("usage: main.py [input-file output-file]\n")
        return 2

    input_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(output_dir, exist_ok=True)
    for name in sorted(os.listdir(input_dir)):
        in_path = os.path.join(input_dir, name)
        if not os.path.isfile(in_path):
            continue
        if name.endswith(".in"):
            out_name = name[:-3] + ".out"
        else:
            out_name = name + ".out"
        _convert_file(in_path, os.path.join(output_dir, out_name))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
