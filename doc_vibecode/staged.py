import json
import os
import subprocess
import sys


def reject_nonfinite(value):
    raise ValueError(f"Número fora da sintaxe JSON: {value}")


def check_staged():
    paths = subprocess.check_output(
        [
            "git",
            "diff",
            "--cached",
            "--name-only",
            "--diff-filter=ACMR",
            "-z",
            "--",
            "docs/gerado/",
            "docs/fluxos/modelos/",
        ]
    ).split(b"\0")
    failed = False
    for path in paths:
        if not path.endswith(b".json"):
            continue
        content = subprocess.check_output(["git", "show", b":" + path])
        try:
            json.loads(content, parse_constant=reject_nonfinite)
        except (ValueError, UnicodeDecodeError) as error:
            print(f"{os.fsdecode(path)}: {error}", file=sys.stderr)
            failed = True
    return int(failed)
