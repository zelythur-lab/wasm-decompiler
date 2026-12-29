import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from wasm_decompiler.cli import main
from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.parser import FuncType, FunctionBody, Module, WasmError

ADD_MODULE = bytes.fromhex(
    "0061736d01000000"
    "01070160027f7f017f"
    "03020100"
    "070701036164640000"
    "0a09010700200020016a0b"
    "000d046e616d650106010003616464"
)


def run(code, results=("i32",)):
    body = FunctionBody(locals=["i32"], code=bytes.fromhex(code))
    module = Module(
        types=[FuncType(["i32", "i32", "i32"], list(results))],
        func_type_indices=[0],
        bodies=[body],
        function_names={0: "f"},
    )
    return decompile_function(module, 0, body)


class DecompileTests(unittest.TestCase):
    def test_precedence_parens(self):
        self.assertEqual(run("200020016a20026c0b"), ["return (a + b) * c;"])
        self.assertEqual(run("2000200120026a6c0b"), ["return a * (b + c);"])

    def test_not_equal(self):
        self.assertEqual(run("2000200146450b"), ["return !(a == b);"])

    def test_select_ternary(self):
        self.assertEqual(
            run("2000200120002001461b0b"), ["return a == b ? a : b;"]
        )

    def test_load_store(self):
        self.assertEqual(run("20002802040b"), ["return *(i32*)(a + 4);"])
        self.assertEqual(
            run("200020013602000b", results=()), ["*(i32*)(a) = b;"]
        )

    def test_tee(self):
        self.assertEqual(run("200020016a22030b"), ["return (v0 = a + b);"])

    def test_block_unsupported(self):
        lines = run("024020000b0b")
        self.assertTrue(lines[0].startswith("// unsupported: block"))

    def test_underflow(self):
        with self.assertRaises(WasmError):
            run("6a0b")

    def test_cli_decompile(self):
        with tempfile.NamedTemporaryFile(suffix=".wasm", delete=False) as tmp:
            tmp.write(ADD_MODULE)
            path = tmp.name
        try:
            buffer = io.StringIO()
            with contextlib.redirect_stdout(buffer):
                code = main(["-d", path])
            self.assertEqual(code, 0)
            self.assertIn("return a + b;", buffer.getvalue())
        finally:
            Path(path).unlink()


if __name__ == "__main__":
    unittest.main()
