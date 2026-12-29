from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from wasm_decompiler.cli import main
from wasm_decompiler.disasm import decode
from wasm_decompiler.parser import WasmError, parse_module

ADD_MODULE = bytes([
    0x00, 0x61, 0x73, 0x6d,  # magic
    0x01, 0x00, 0x00, 0x00,  # version 1
    # type section (id 1): one function type (i32, i32) -> i32
    0x01, 0x07,
    0x01, 0x60, 0x02, 0x7f, 0x7f, 0x01, 0x7f,
    # function section (id 3): one function using type index 0
    0x03, 0x02,
    0x01, 0x00,
    # export section (id 7): export "add" = func 0
    0x07, 0x07,
    0x01, 0x03, 0x61, 0x64, 0x64, 0x00, 0x00,
    # code section (id 10): local.get 0; local.get 1; i32.add; end
    0x0a, 0x09,
    0x01, 0x07, 0x00, 0x20, 0x00, 0x20, 0x01, 0x6a, 0x0b,
    # name section (id 0): function 0 is named "add"
    0x00, 0x0d,
    0x04, 0x6e, 0x61, 0x6d, 0x65,
    0x01, 0x06,
    0x01, 0x00, 0x03, 0x61, 0x64, 0x64,
])


class AddModuleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.module = parse_module(ADD_MODULE)

    def test_type_section(self) -> None:
        self.assertEqual(len(self.module.types), 1)
        func_type = self.module.types[0]
        self.assertEqual(func_type.params, ["i32", "i32"])
        self.assertEqual(func_type.results, ["i32"])

    def test_export_section(self) -> None:
        self.assertEqual(len(self.module.exports), 1)
        export = self.module.exports[0]
        self.assertEqual(export.name, "add")
        self.assertEqual(export.kind, 0)
        self.assertEqual(export.index, 0)

    def test_function_names(self) -> None:
        self.assertEqual(self.module.function_names.get(0), "add")

    def test_decoded_instruction_names(self) -> None:
        instructions = decode(self.module.bodies[0].code)
        self.assertEqual(
            [ins.name for ins in instructions],
            ["local.get", "local.get", "i32.add", "end"],
        )

    def test_i32_const_negative_one(self) -> None:
        instructions = decode(bytes([0x41, 0x7F]))
        self.assertEqual(len(instructions), 1)
        self.assertEqual(instructions[0].name, "i32.const")
        self.assertEqual(instructions[0].operands[0], -1)

    def test_blocktype_minus_64(self) -> None:
        instructions = decode(bytes([0x02, 0x40, 0x0B]))
        self.assertEqual(len(instructions), 2)
        self.assertEqual(instructions[0].name, "block")
        self.assertEqual(instructions[0].operands[0], -64)

    def test_bad_magic_raises(self) -> None:
        with self.assertRaises(WasmError):
            parse_module(b"\x00\x00\x00\x00\x01\x00\x00\x00")

    def test_unknown_opcode_raises(self) -> None:
        with self.assertRaises(WasmError):
            decode(bytes([0xFD]))


class CliTests(unittest.TestCase):
    def test_main_prints_i32_add(self) -> None:
        with tempfile.NamedTemporaryFile(suffix=".wasm", delete=False) as tmp:
            tmp.write(ADD_MODULE)
            path = tmp.name
        try:
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                return_code = main([path])
            self.assertEqual(return_code, 0)
            self.assertIn("i32.add", buffer.getvalue())
        finally:
            Path(path).unlink()

    def test_main_version(self) -> None:
        buffer = io.StringIO()
        with contextlib.redirect_stdout(buffer):
            return_code = main(["--version"])
        self.assertEqual(return_code, 0)
        from wasm_decompiler import __version__
        self.assertIn(__version__, buffer.getvalue())

    def test_main_missing_file(self) -> None:
        buffer = io.StringIO()
        with contextlib.redirect_stderr(buffer):
            return_code = main(["/nonexistent/does-not-exist.wasm"])
        self.assertEqual(return_code, 1)
        self.assertIn("error:", buffer.getvalue())

    def test_main_bad_magic(self) -> None:
        with tempfile.NamedTemporaryFile(suffix=".wasm", delete=False) as tmp:
            tmp.write(b"\x00\x00\x00\x00\x01\x00\x00\x00")
            path = tmp.name
        try:
            buffer = io.StringIO()
            with contextlib.redirect_stderr(buffer):
                return_code = main([path])
            self.assertEqual(return_code, 1)
            self.assertIn("error:", buffer.getvalue())
        finally:
            Path(path).unlink()


if __name__ == "__main__":
    unittest.main()
