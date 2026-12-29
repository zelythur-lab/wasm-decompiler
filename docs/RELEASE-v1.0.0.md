# wasm-decompiler v1.0.0

First public release. Turn a `.wasm` binary into readable C-like pseudocode
with a lightweight, dependency-free Python CLI.

WABT removed `wasm-decompile` in 1.0.42 and Ghidra has no built-in
WebAssembly support — this fills the gap for quick reverse-engineering and
CTF work.

## Highlights

- Disassembly and pseudocode decompilation (`wasmdec -d file.wasm`)
- Control-flow reconstruction: labeled blocks, `if`/`else`, `while` loops,
  labeled break/continue, `switch` for `br_table`
- Data-segment string annotations: `65536 /* "hello wasm" */`
- Proposal coverage: SIMD, GC (struct/array), exceptions (`try_table`),
  threads atomics, bulk memory, sign-extension, saturating truncation
- Validated against real clang wasm32 output (plain, `-msimd128`,
  `-matomics`) with zero unsupported instructions on the sample corpus
- Standard library only, Python 3.10+

## Install

```sh
git clone https://github.com/zelythur-lab/wasm-decompiler
cd wasm-decompiler
pip install .
wasmdec -d file.wasm
```

## Limitations

Output is pseudocode for reading, not recompilable source. Rare proposal
opcodes print as `// unsupported: ...` comments instead of failing.
