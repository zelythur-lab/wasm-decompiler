# Changelog

## 1.8.0

- Block-result `r<N>` variables are inlined when assigned once and
  used once (multi-exit and multi-value results keep theirs, as they
  must). On the spec suite this halves result assignments
  (1048 -> 525) and cuts declarations by more than half

## 1.7.0

- Official spec test suite wired up (`tools/spec_corpus.py` +
  `tools/wat2wasm.js`): extracts every module from the spec repo's
  test/core, assembles with WABT, decompiles all functions.
  2053 of 2283 modules assemble with the available WABT build;
  all 7644 functions decompile with zero unsupported, zero errors
  (4967 expected-invalid modules skipped)
- Fixes found by the suite: branches to the function-level label
  render as `return`; `if` block params reach the else branch;
  try_table catch labels target enclosing frames; exnref and other
  abstract ref block types; relaxed-simd opcodes 256-275 named with
  correct arity; ref-typed global/table imports and memory64 limits
  parse; exn heap type corrected to -23

## 1.6.0

- Fixed the remaining stack-underflow functions in Dart DevTools and
  CanvasKit: `return` now pops exactly the function's result count
  instead of eating a value carried across an enclosing block
- Dead-code tracking reworked around alternate exits: code after an
  `if`/`block` whose body returns is live again when the condition
  can be false or a branch targets the block, and a branch to an
  outer block correctly skips the inner tail
- `throw` shows its tag arguments; multi-value `return` and
  multi-value block branches render as tuples; `v128.andnot` handled
- All seven real-world binaries (webp_codec, openjpeg, qcms, jbig2,
  Dart DevTools, CanvasKit, Perfetto trace_processor; 56118
  functions total) now decompile with zero unsupported and zero
  errors


## 1.5.0

- WasmGC real-world test: Dart DevTools main.dart.wasm (36647
  functions), CanvasKit (11911) and Perfetto trace_processor (6477)
  decompile with zero unsupported; a handful of functions still hit
  stack underflow
- Abstract heap valtypes (structref, arrayref, noneref, ...), GC
  global init expressions, ref.cast/test variants, br_on_cast(_fail),
  call_ref/return_call_ref, array.set/new_data/new_elem, legacy
  try/catch with tag parameters
- Block types that are reference types, multi-value calls and blocks

## 1.4.0

- Real-world stress test: webp_codec, jbig2, openjpeg and qcms .wasm
  binaries (1083 functions total) now decompile with zero unsupported
  and zero errors
- SIMD table: narrow/extend/extadd/shift/conversion opcodes named
  (50 more); extract_lane_s/_u, load/store lane and
  promote/demote handled with correct arity
- Fixed dead-code tracking: unreachable code after a branch to an
  outer block no longer resumes with a wrong stack

## 1.3.0

- Tag imports parse (C++ -fwasm-exceptions modules no longer fail with
  "unknown import kind 4")
- memory64 support: i64 data-segment offsets, u64 memarg offsets, and
  proper global init-expression parsing (wasm64 stress sample passes
  with zero unsupported)

## 1.2.0

- SIMD opcode table completed for comparisons, v128 bitwise ops and
  per-shape arithmetic (116 more opcodes named, verified against clang
  intrinsics); unknown SIMD opcodes no longer cascade into stack
  underflow
- Fixed void function calls being dropped from pseudocode
  (`log_i32(a);` now appears)
- Found by stress-testing stress.c with -mrelaxed-simd -msimd128 and an
  imported-function sample; both now in the test corpus

## 1.1.0

- Stress corpus: larger clang sample (structs, function pointers, floats,
  i64, switch, string parser; 17 functions) at -O0/-Os/-O2/-O3, all zero
  unsupported
- Readability: arithmetic children of bitwise operators are parenthesized,
  e.g. `(v2 - 48) & 255` instead of `v2 - 48 & 255`

## 1.0.0

- First public release
- MIT license

## 0.9.0

- README rewritten with install, usage, real clang-output example,
  feature list and honest limitations
- This changelog

## 0.8.0

- Exceptions proposal: `try_table`, `try`/`catch`, `throw`, `throw_ref`,
  tag section parsing
- Threads proposal: atomic loads/stores/RMW, wait/notify, fence (0xFE)
- Bulk memory/table operations decompile instead of `// unsupported`
- CLI: `--func` to show one function, `-o` to write output to a file

## 0.7.0

- GC proposal: struct/array types, rec groups, sub types, ref heap types,
  `struct.new/get/set`, `array.new/get/len`, `ref.test/cast` (0xFB)
- Larger clang corpus sample (hash, sort, binary search, matrix multiply,
  primes, collatz) with zero unsupported instructions

## 0.6.0

- SIMD proposal decoding and rendering (0xFD): loads/stores, splat,
  lane extract/replace, shuffle/swizzle, `v128.const`
- Fixed `call_indirect` treating the table index as an argument

## 0.5.0

- Validated against real `clang --target=wasm32 -O2` output
- Packaging: pyproject, `wasmdec` console command
- Fixed name-section parsing rejecting real-world modules

## 0.4.0

- While-condition sugar: block+loop+exit-check folds into `while (cond)`
- Data-segment string annotations on pointer constants
- Unknown sections are skipped instead of erroring

## 0.3.0

- Control-flow reconstruction: block/loop/if/else/br/br_if/br_table as
  labeled blocks, `while`, `if`, labeled break/continue, `switch`

## 0.2.0

- Straight-line pseudocode recovery (`-d`): stack simulation, operator
  precedence, calls, memory access, `select` as ternary

## 0.1.0

- Parser (sections, LEB128, name section) and disassembler (187 opcodes)
- CLI with imports/exports/function listing
