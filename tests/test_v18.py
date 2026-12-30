import unittest

from wasm_decompiler.decompile import _eliminate_result_vars


class ResultVarEliminationTests(unittest.TestCase):
    def test_single_assign_single_use_inlined(self):
        lines = _eliminate_result_vars([
            "i32 r0;", "L0: {", "  r0 = a + 1;", "}", "return r0;",
        ])
        self.assertEqual(lines, ["L0: {", "}", "return (a + 1);"])

    def test_chain_collapses(self):
        lines = _eliminate_result_vars([
            "i32 r0;", "L0: {", "  i32 r1;", "  L1: {",
            "    r1 = 9;", "  }", "  r0 = r1;", "}", "return r0;",
        ])
        self.assertNotIn("i32 r0;", lines)
        self.assertEqual(lines[-1], "return 9;")

    def test_multi_exit_kept(self):
        lines = _eliminate_result_vars([
            "i32 r0;", "if (a) {", "  r0 = 1;", "} else {",
            "  r0 = 2;", "}", "return r0;",
        ])
        self.assertIn("i32 r0;", lines)
        self.assertEqual(lines[-1], "return r0;")

    def test_side_effect_not_moved_across_statements(self):
        lines = _eliminate_result_vars([
            "i32 r0;", "r0 = f();", "g();", "return r0;",
        ])
        self.assertEqual(lines[-1], "return r0;")

    def test_unused_declaration_dropped(self):
        lines = _eliminate_result_vars(["i32 r0;", "return a;"])
        self.assertEqual(lines, ["return a;"])


if __name__ == "__main__":
    unittest.main()
