import unittest

from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.parser import FuncType, FunctionBody, Module, parse_module


def run(code, params=("i32",), results=("i32",), types=None, tags=()):
    body = FunctionBody(locals=[], code=bytes.fromhex(code))
    module = Module(
        types=types or [FuncType(list(params), list(results))],
        func_type_indices=[0],
        bodies=[body],
        function_names={0: "f"},
        tags=list(tags),
    )
    return decompile_function(module, 0, body)


class SpecCorpusTests(unittest.TestCase):
    def test_branch_to_function_label_is_return(self):
        # i32.const 7; br 0; i32.const 9
        self.assertEqual(run("41070c0041090b"), ["return 7;"])

    def test_branch_if_to_function_label(self):
        # i32.const 7; local.get 0; br_if 0; drop; i32.const 9
        lines = run("410720000d001a41090b")
        self.assertEqual(lines, ["if (a) return 7;", "7;", "return 9;"])

    def test_if_param_reaches_else_branch(self):
        # local.get 0; local.get 0; if (param i32) (result i32)
        #   i32.const 1; i32.add; else; i32.const 2; i32.add; end
        types = [FuncType(["i32"], ["i32"]), FuncType(["i32"], ["i32"])]
        lines = run("20002000040141016a0541026a0b0b", types=types)
        self.assertIn("  r0 = a + 1;", lines)
        self.assertIn("  r0 = a + 2;", lines)

    def test_try_table_catch_label_targets_enclosing_block(self):
        # block (result exnref); try_table (result exnref)
        #   (catch_all_ref 0); throw 0; end; end; throw_ref
        lines = run("02691f6901030008000b0b0a0b",
                    params=(), results=(), tags=[0])
        self.assertTrue(any("throw_ref" in line or "throw " in line
                            for line in lines))
        self.assertEqual(lines[-1], "throw r0;")

    def test_relaxed_trunc_is_unary(self):
        lines = run("2000fd81020b", params=("v128",), results=("v128",))
        self.assertEqual(
            lines, ["return i32x4.relaxed_trunc_f32x4_s(a);"])

    def test_ref_typed_global_and_table_imports_parse(self):
        global_import = bytes.fromhex(
            "0061736d01000000010401600000020901014d016703630000")
        parse_module(global_import)
        table_import = bytes.fromhex(
            "0061736d01000000010401600000020a01014d01740163000001")
        parse_module(table_import)


if __name__ == "__main__":
    unittest.main()
