from __future__ import annotations

"""Command line interface for the wasm-decompiler tool.

Reads a WebAssembly binary and prints a readable disassembly: imports,
exports, then every function with its signature, locals, and instructions.
Only the Python standard library is used.
"""

import argparse
import sys
from typing import List, Optional, Sequence

from wasm_decompiler import __version__
from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.disasm import decode, format_instruction
from wasm_decompiler.parser import WasmError, parse_module


def _format_signature(params: List[str], results: List[str]) -> str:
    """Render parameter/result lists as "(p1, p2) -> (r1)".

    Empty lists render as "()" so every function keeps a stable shape.
    """
    param_text = ", ".join(params)
    result_text = ", ".join(results)
    return f"({param_text}) -> ({result_text})"


def _render_import(entry) -> str:
    """Render one import entry as a single output line.

    Function imports print "func<type_index>"; other kinds print the
    kind number instead.
    """
    if entry.kind == 0:
        return (
            f"import {entry.module}.{entry.name} : func{entry.type_index}"
        )
    return f"import {entry.module}.{entry.name} : {entry.kind}"


def _render_export(entry) -> str:
    """Render one export entry as a single output line.

    Function exports print "func <index>"; other kinds print the kind
    number instead of the word "func".
    """
    if entry.kind == 0:
        return f"export {entry.name} = func {entry.index}"
    return f"export {entry.name} = {entry.kind} {entry.index}"


def _render_instructions(code: bytes) -> List[str]:
    """Decode a function body and render each instruction with indentation.

    block/loop/if increase the indent after printing, end decreases it
    before printing, and else decreases, prints, then increases back.
    Each indent layer is two spaces and the base layer is two spaces.
    """
    lines: List[str] = []
    indent = 1
    for instruction in decode(code):
        if instruction.name == "end":
            indent -= 1
        elif instruction.name == "else":
            indent -= 1
        lines.append("  " * indent + format_instruction(instruction))
        if instruction.name in ("block", "loop", "if"):
            indent += 1
        elif instruction.name == "else":
            indent += 1
    return lines


def _render_function(module, index: int, import_count: int, decompile: bool = False) -> List[str]:
    """Render one function (imported or local) as output lines."""
    lines: List[str] = []
    if index < import_count:
        entry = [e for e in module.imports if e.kind == 0][index]
        func_type = module.types[entry.type_index]
        params = func_type.params
        results = func_type.results
        local_names: List[str] = []
        code = b""
    else:
        body_index = index - import_count
        func_type = module.types[module.func_type_indices[body_index]]
        params = func_type.params
        results = func_type.results
        local_names = module.bodies[body_index].locals
        code = module.bodies[body_index].code
    name = module.function_names.get(index, "")
    lines.append(f"func {index} {name} {_format_signature(params, results)}")
    if local_names:
        lines.append(f"  locals: {', '.join(local_names)}")
    if decompile and index >= import_count:
        body = module.bodies[index - import_count]
        lines.extend("  " + line for line in decompile_function(module, index, body))
    else:
        lines.extend(_render_instructions(code))
    return lines


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Command line entry point for the wasm_decompiler tool."""
    argument_parser = argparse.ArgumentParser(prog="wasm_decompiler")
    argument_parser.add_argument("file", help="WebAssembly binary to read")
    argument_parser.add_argument(
        "-d",
        "--decompile",
        action="store_true",
        help="decompile function bodies to straight-line pseudocode",
    )
    argument_parser.add_argument(
        "--version", action="version", version=__version__
    )
    argument_parser.add_argument(
        "-o", "--output", help="write output to this file instead of stdout"
    )
    argument_parser.add_argument(
        "--func", help="only show the function with this name or index"
    )
    try:
        args = argument_parser.parse_args(argv)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else 1
        return code

    try:
        with open(args.file, "rb") as handle:
            data = handle.read()
    except OSError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    try:
        module = parse_module(data)
    except WasmError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    import_count = sum(1 for e in module.imports if e.kind == 0)
    out: List[str] = []

    if not args.func:
        for entry in module.imports:
            out.append(_render_import(entry))
        for entry in module.exports:
            out.append(_render_export(entry))

    try:
        for index in range(import_count + len(module.bodies)):
            if args.func and args.func not in (
                str(index),
                module.function_names.get(index, ""),
            ):
                continue
            out.extend(
                _render_function(module, index, import_count, args.decompile)
            )
    except WasmError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    text = "\n".join(out) + ("\n" if out else "")
    if args.output:
        try:
            with open(args.output, "w", encoding="utf-8") as handle:
                handle.write(text)
        except OSError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
