#!/usr/bin/env python3
"""Run the official WebAssembly spec test suite through the decompiler.

Extracts every top-level `(module ...)` from the spec repo's
test/core/**/*.wast files, converts each to binary with WABT (via
tools/wat2wasm.js), then parses and decompiles every function and
reports unsupported markers and errors by category.

Modules inside assert_invalid / assert_malformed / assert_unlinkable
are expected to be rejected, so they are counted and skipped, not
decompiled. A module WABT itself cannot assemble or validate is
counted separately from a decompiler failure.

Setup:
    git clone --depth 1 https://github.com/WebAssembly/spec
    npm install wabt        # somewhere node can resolve it,
                            # or set WABT_PATH to the package dir

Usage:
    python3 tools/spec_corpus.py path/to/spec/test/core [--json out.json]
"""

import argparse
import base64
import collections
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from wasm_decompiler.decompile import decompile_function  # noqa: E402
from wasm_decompiler.parser import parse_module  # noqa: E402

INVALID_HEADS = {"assert_invalid", "assert_malformed", "assert_unlinkable"}


def top_level_forms(text):
    """Yield (head, form_text) for each top-level s-expression."""
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if ch == ";" and text.startswith(";;", i):
            nl = text.find("\n", i)
            i = n if nl < 0 else nl + 1
        elif ch == "(" and text.startswith("(;", i):
            depth = 1
            i += 2
            while i < n and depth:
                if text.startswith("(;", i):
                    depth += 1
                    i += 2
                elif text.startswith(";)", i):
                    depth -= 1
                    i += 2
                else:
                    i += 1
        elif ch == "(":
            start = i
            depth = 0
            while i < n:
                c = text[i]
                if c == '"':
                    i += 1
                    while i < n and text[i] != '"':
                        i += 2 if text[i] == "\\" else 1
                    i += 1
                elif text.startswith(";;", i):
                    nl = text.find("\n", i)
                    i = n if nl < 0 else nl
                elif text.startswith("(;", i):
                    d = 1
                    i += 2
                    while i < n and d:
                        if text.startswith("(;", i):
                            d += 1
                            i += 2
                        elif text.startswith(";)", i):
                            d -= 1
                            i += 2
                        else:
                            i += 1
                elif c == "(":
                    depth += 1
                    i += 1
                elif c == ")":
                    depth -= 1
                    i += 1
                    if depth == 0:
                        break
                else:
                    i += 1
            form = text[start:i]
            head = form[1:].split(None, 1)[0].rstrip(")") if len(form) > 1 else ""
            yield head, form
        else:
            i += 1


def string_literals(form):
    """Decode every "..." literal in a form to bytes."""
    out = []
    i, n = 0, len(form)
    while i < n:
        if form.startswith(";;", i):
            nl = form.find("\n", i)
            i = n if nl < 0 else nl + 1
            continue
        if form.startswith("(;", i):
            depth = 1
            i += 2
            while i < n and depth:
                if form.startswith("(;", i):
                    depth += 1
                    i += 2
                elif form.startswith(";)", i):
                    depth -= 1
                    i += 2
                else:
                    i += 1
            continue
        if form[i] != '"':
            i += 1
            continue
        i += 1
        buf = bytearray()
        while i < n and form[i] != '"':
            c = form[i]
            if c == "\\" and i + 1 < n:
                nxt = form[i + 1]
                if nxt in "0123456789abcdefABCDEF" and i + 2 < n:
                    buf.append(int(form[i + 1:i + 3], 16))
                    i += 3
                elif nxt == "n":
                    buf.append(10)
                    i += 2
                elif nxt == "t":
                    buf.append(9)
                    i += 2
                elif nxt == "r":
                    buf.append(13)
                    i += 2
                elif nxt == "u" and i + 2 < n and form[i + 2] == "{":
                    end = form.index("}", i)
                    buf.extend(chr(int(form[i + 3:end], 16)).encode())
                    i = end + 1
                else:
                    buf.extend(nxt.encode())
                    i += 2
            else:
                buf.extend(c.encode())
                i += 1
        i += 1
        out.append(bytes(buf))
    return out


def extract_modules(core_dir):
    """Return (jobs, invalid_count); jobs are dicts with wat or raw bytes."""
    jobs = []
    invalid = 0
    for root, _dirs, files in os.walk(core_dir):
        for name in sorted(files):
            if not name.endswith(".wast"):
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, core_dir)
            with open(path, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
            for index, (head, form) in enumerate(top_level_forms(text)):
                if head in INVALID_HEADS:
                    invalid += 1
                elif head == "module":
                    job = {"id": f"{rel}#{index}", "file": rel}
                    rest = form[len("(module"):].lstrip()
                    if rest.startswith("$"):
                        rest = rest.split(None, 1)[1].lstrip() \
                            if len(rest.split(None, 1)) > 1 else ""
                    if rest.startswith("binary"):
                        job["raw"] = b"".join(string_literals(form))
                    elif rest.startswith("quote"):
                        job["wat"] = b"".join(
                            string_literals(form)).decode(
                                "utf-8", "replace")
                        if not job["wat"].lstrip().startswith("(module"):
                            job["wat"] = f"(module {job['wat']})"
                    else:
                        job["wat"] = form
                    jobs.append(job)
    return jobs, invalid


def assemble(jobs):
    """Fill job['raw'] for wat jobs via the node WABT helper."""
    wat_jobs = [j for j in jobs if "wat" in j]
    helper = os.path.join(os.path.dirname(__file__), "wat2wasm.js")
    proc = subprocess.Popen(
        ["node", helper], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        text=True)
    for job in wat_jobs:
        proc.stdin.write(json.dumps(
            {"id": job["id"], "wat": job["wat"]}) + "\n")
    proc.stdin.close()
    by_id = {j["id"]: j for j in wat_jobs}
    for line in proc.stdout:
        result = json.loads(line)
        job = by_id[result["id"]]
        if "b64" in result:
            job["raw"] = base64.b64decode(result["b64"])
        else:
            job["assemble_error"] = result["error"]
    proc.wait()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("core_dir", help="spec repo test/core directory")
    parser.add_argument("--json", help="write full results to this file")
    args = parser.parse_args()

    jobs, invalid = extract_modules(args.core_dir)
    assemble(jobs)

    stats = collections.Counter()
    failures = []
    unsupported = collections.Counter()
    for job in jobs:
        if "raw" not in job:
            stats["wabt_rejected"] += 1
            failures.append({**job, "stage": "assemble",
                             "error": job.get("assemble_error", "?")})
            continue
        try:
            module = parse_module(job["raw"])
        except Exception as exc:  # noqa: BLE001 - report, don't crash
            stats["parse_errors"] += 1
            failures.append({"id": job["id"], "file": job["file"],
                             "stage": "parse", "error": str(exc)})
            continue
        stats["modules"] += 1
        imports = sum(1 for imp in module.imports if imp.kind == 0)
        for index, body in enumerate(module.bodies):
            stats["functions"] += 1
            try:
                lines = decompile_function(module, index + imports, body)
            except Exception as exc:  # noqa: BLE001
                stats["decompile_errors"] += 1
                failures.append({"id": job["id"], "file": job["file"],
                                 "stage": "decompile",
                                 "func": index + imports,
                                 "error": str(exc)})
                continue
            for line in lines:
                if "// unsupported:" in line:
                    stats["unsupported"] += 1
                    unsupported[line.strip()] += 1

    print(f"wast files modules: {len(jobs)} "
          f"(+{invalid} expected-invalid skipped)")
    print(f"assembled+parsed:   {stats['modules']}")
    print(f"wabt rejected:      {stats['wabt_rejected']}")
    print(f"parse errors:       {stats['parse_errors']}")
    print(f"functions:          {stats['functions']}")
    print(f"decompile errors:   {stats['decompile_errors']}")
    print(f"unsupported lines:  {stats['unsupported']}")
    if unsupported:
        print("\nunsupported by instruction:")
        for line, count in unsupported.most_common(30):
            print(f"  {count:5d}  {line}")
    if failures:
        print("\nfailures by file:")
        by_file = collections.Counter(f["file"] for f in failures)
        for name, count in by_file.most_common(30):
            print(f"  {count:5d}  {name}")
        print("\nfirst failures:")
        for failure in failures[:20]:
            print(f"  {failure['id']} [{failure['stage']}] "
                  f"{failure['error']}")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump({"stats": dict(stats),
                       "unsupported": dict(unsupported),
                       "failures": [
                           {k: v for k, v in f.items()
                            if k not in ("wat", "raw")}
                           for f in failures]}, fh, indent=1)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
