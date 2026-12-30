import unittest

from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.parser import FuncType, FunctionBody, Module


def run(code, params=("i32",), results=("i32",)):
    body = FunctionBody(locals=[], code=bytes.fromhex(code))
    module = Module(
        types=[FuncType(list(params), list(results))],
        func_type_indices=[0],
        bodies=[body],
        function_names={0: "f"},
    )
    return decompile_function(module, 0, body)


class ReturnStackTests(unittest.TestCase):
    def test_void_return_keeps_carried_value(self):
        # local.get 0; block; local.get 0; br_if 0; return; end; drop
        # The value under the block is carried across it for the drop;
        # a void return must not eat it (Dart/CanvasKit underflow).
        lines = run("2000024020000d000f0b1a0b", results=())
        self.assertIn("  return;", lines)
        self.assertEqual(lines[-1], "a;")

    def test_multi_value_return(self):
        lines = run("200020010f0b", params=("i32", "i32"),
                    results=("i32", "i32"))
        self.assertEqual(lines, ["return (a, b);"])

    def test_code_after_nested_if_return_is_live(self):
        # block { block { if (a) return 1; } 99; } return 2;
        lines = run("024002402000044041010f0b41e3001a0b0b41020b")
        self.assertIn("    99;", lines)
        self.assertEqual(lines[-1], "return 2;")

    def test_v128_andnot(self):
        lines = run("20002001fd4f0b", params=("v128", "v128"),
                    results=("v128",))
        self.assertEqual(lines, ["return v128.andnot(a, b);"])

    def test_branch_to_outer_block_skips_inner_tail(self):
        # block { block { br 1; } 99; } return 2;
        lines = run("024002400c010b41e3001a0b41020b")
        self.assertNotIn("  99;", lines)
        self.assertEqual(lines[-1], "return 2;")


if __name__ == "__main__":
    unittest.main()
