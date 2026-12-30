# wasm-decompiler

Turn a `.wasm` binary into readable C-like pseudocode. Lightweight Python
CLI, standard library only, no dependencies — no Ghidra install needed for a
first look at a WebAssembly module.

WABT removed its `wasm-decompile` tool in 1.0.42 and Ghidra has no built-in
WebAssembly support, so this fills the gap for quick reverse-engineering and
CTF work: point it at a `.wasm` file and read pseudocode instead of raw
stack-machine instructions.

## Install

From source (Python 3.10+):

```sh
git clone https://github.com/zelythur-lab/wasm-decompiler
cd wasm-decompiler
pip install .
wasmdec --version
```

Or run without installing, from the repository root:

```sh
python3 -m wasm_decompiler file.wasm
```

## Usage

```sh
wasmdec file.wasm              # disassembly
wasmdec -d file.wasm           # decompile to pseudocode
wasmdec -d --func gcd file.wasm   # only one function (name or index)
wasmdec -d -o out.txt file.wasm   # write to a file
```

## Example

Real output. The input is `gcd` from `tests/samples/sample.c`, compiled with
`clang --target=wasm32 -O2`:

```text
$ wasmdec -d --func gcd sample.wasm
func 2 gcd (i32, i32) -> (i32)
  locals: i32
  L0: {
    if (b) break L0;
    return a;
  }
  L1: while (true) {
    b = a % (v0 = b);
    a = v0;
    if (b) continue L1;
  }
  return v0;
```

Parameters are named `a`, `b`, `c`… and locals `v0`, `v1`…. Pointers into
data segments are annotated with the string they reference:

```text
  return 65536 /* "hello wasm" */;
```

## What it handles

- Core instruction set, sign-extension, saturating truncation, bulk memory
- Control-flow reconstruction: labeled blocks, `if`/`else`, `while` loops
  (the common block+loop+exit-check shape folds into a real `while (cond)`),
  labeled `break`/`continue`, `switch` for `br_table`
- SIMD proposal (0xFD prefix): loads/stores, splat, lane extract/replace,
  shuffle/swizzle, `v128.const`
- GC proposal: struct/array types, rec groups, ref types, `struct.new/get/set`,
  `array.new/get/len`, `ref.test/cast`
- Exceptions proposal: `try_table`, `throw`, `throw_ref`, tag section
- Threads proposal: atomic loads/stores/RMW, wait/notify, fence
- Name section function names, data-segment string annotations
- Unknown sections are skipped; malformed binaries print a clear
  `error: ...` and exit 1, never a traceback

Validated against real clang wasm32 output (plain, `-msimd128`, `-matomics`)
with zero unsupported instructions across the sample corpus in
`tests/samples/`, against seven real-world binaries (webp_codec, openjpeg,
qcms, jbig2, Dart DevTools, CanvasKit, Perfetto trace_processor; 56,118
functions, zero unsupported, zero errors), and against the official
WebAssembly spec test suite (`tools/spec_corpus.py`): of 2,283 modules in
`test/core`, 2,053 assemble with WABT and all 7,644 of their functions
decompile with zero unsupported and zero errors. The remaining modules use
syntax the available WABT build cannot assemble yet.

## Limitations

This is a readability tool, not an optimizing decompiler:

- Output is pseudocode for reading, not recompilable source
- Multi-exit block results travel through `r<N>` variables (single-exit
  ones are inlined); some loop shapes stay as
  `while (true)` with labeled breaks instead of folding to `while (cond)`
- Rare proposal opcodes outside the lists above print as
  `// unsupported: ...` comments instead of failing
- No type inference beyond signatures; memory accesses render as
  `*(i32*)(addr + offset)`

## Tests

```sh
python3 -m unittest discover -s tests -v
```

## License

MIT. See [LICENSE](LICENSE).
