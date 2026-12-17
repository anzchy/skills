#!/usr/bin/env python3
"""Fake playwright-cli for tests.

Appends every invocation to $FAKE_PW_LOG. On `snapshot` it replays the next
fixture named in $FAKE_PW_SEQ (comma separated, last one repeats), writes it
under ./.playwright-cli/ and prints the same "- [Snapshot](path)" line the
real CLI prints.
"""
import os
import shutil
import sys
from pathlib import Path

args = sys.argv[1:]
with open(os.environ["FAKE_PW_LOG"], "a", encoding="utf-8") as log:
    log.write(" ".join(args) + "\n")

if args and args[0] == "snapshot":
    seq = os.environ["FAKE_PW_SEQ"].split(",")
    counter = Path(os.environ["FAKE_PW_LOG"] + ".n")
    n = int(counter.read_text()) if counter.exists() else 0
    counter.write_text(str(n + 1))
    name = seq[min(n, len(seq) - 1)]
    out = Path(".playwright-cli")
    out.mkdir(exist_ok=True)
    dest = out / f"page-{n}.yml"
    shutil.copy(Path(os.environ["FAKE_PW_FIXTURES"]) / name, dest)
    print("### Snapshot")
    if os.environ.get("FAKE_PW_INLINE"):
        # Real `playwright-cli snapshot` prints the yaml inline, not a file link.
        print("```yaml")
        print(dest.read_text(encoding="utf-8").rstrip("\n"))
        print("```")
    else:
        print(f"- [Snapshot]({dest})")
