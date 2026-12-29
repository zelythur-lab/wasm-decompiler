import unittest

from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.parser import FuncType, FunctionBody, Module


def run(code, params=("i32", "i32"), locals_=()):
    body = FunctionBody(locals=list(locals_), code=bytes.fromhex(code))
    module = Module(
        types=[FuncType(list(params), ["i32"])],
        func_type_indices=[0],
        bodies=[body],
        function_names={0: "f"},
    )
    return decompile_function(module, 0, body)


class ControlFlowTests(unittest.TestCase):
    def test_if_else_max(self):
        self.assertEqual(
            run("200020014a047f20000520010b0b"),
            [
                "i32 r0;",
                "if (a > b) {",
                "  r0 = a;",
                "} else {",
                "  r0 = b;",
                "}",
                "return r0;",
            ],
        )

    def test_loop_sum(self):
        lines = run(
            "410021014101210202400340200220004a0d01200120026a2101200241016a21020c000b0b20010b",
            params=("i32",),
            locals_=("i32", "i32"),
        )
        self.assertIn("L0: {", lines)
        self.assertIn("  L1: while (true) {", lines)
        self.assertIn("    if (v1 > a) break L0;", lines)
        self.assertIn("    continue L1;", lines)
        self.assertEqual(lines[-1], "return v0;")

    def test_block_br_value(self):
        self.assertEqual(
            run("027f20000c000b0b"),
            ["i32 r0;", "L0: {", "  r0 = a;", "  break L0;", "}", "return r0;"],
        )

    def test_br_table_switch(self):
        lines = run("0240024020000e020001000b0b41010b")
        self.assertIn("    switch (a) {", lines)
        self.assertIn("      case 0: break L1;", lines)
        self.assertIn("      case 1: break L0;", lines)
        self.assertIn("      default: break L1;", lines)
        self.assertEqual(lines[-1], "return 1;")


if __name__ == "__main__":
    unittest.main()
