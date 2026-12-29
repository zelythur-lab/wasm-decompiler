# wasm-decompiler

Work in progress.

A lightweight, dependency-free WebAssembly binary reader and disassembler.
The goal is readable pseudocode output rather than a fully optimizing
decompiler. v0.5 is validated against real clang wasm32 output and is packaged (pyproject, `wasmdec` command); there are no
external dependencies, only the Python standard library.

## Usage

Run from the repository root:

    python3 -m wasm_decompiler file.wasm

Optional flag:

    -d, --decompile   decompile bodies to straight-line pseudocode
    --version         show the version and exit

Output is written in a fixed order. First the imports, one per line:

    import <module>.<name> : func<type_index>

Non-function imports print the kind number instead of `func<type_index>`.

Next the exports, one per line:

    export <name> = func <index>

Non-function exports print the kind number instead of `func <index>`.

Finally every function, imported functions first occupying the leading
indices and function bodies starting after the last import:

    func <index> <name> (<params>) -> (<results>)
      locals: <type1, type2, ...>
      <instruction>
      <instruction>

The function name comes from the name section and is empty when absent.
The locals line is omitted when there are no locals. Each instruction is
indented two spaces. block/loop/if increase indentation by one layer after
printing, end decreases by one layer before printing, and else decreases,
prints, then increases back. Each layer is two spaces and the base layer
is two spaces.

Read failures and malformed binaries print `error: ...` to stderr and
exit with status 1, without a traceback.

## Example

    $ python3 -m wasm_decompiler add.wasm
    export add = func 0
    func 0 add (i32, i32) -> (i32)
      local.get 0
      local.get 1
      i32.add
      end

    $ python3 -m wasm_decompiler -d add.wasm
    export add = func 0
    func 0 add (i32, i32) -> (i32)
      return a + b;

Control flow is reconstructed with labeled blocks, `while (true)` loops,
`if`/`else`, labeled `break`/`continue`, and `switch` for `br_table`.
Block results are carried through `r<N>` variables. The common
block+loop+exit-check shape is folded into a real `while (cond)` loop,
and `i32.const` pointers into data segments are annotated with the
string they point at, e.g. `1024 /* "hello" */`.

## Roadmap

- v0.6: more real-world binaries, SIMD/GC proposals

## Tests

Run the test suite with unittest discovery:

    python3 -m unittest discover -s tests -v

No pip installation is provided yet (the project is not published), and no
license is included at this stage.
