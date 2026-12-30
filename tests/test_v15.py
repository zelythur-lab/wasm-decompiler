import unittest

from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.parser import parse_module

# Hand-built GC module: (func (param structref) (result structref)
# local.get 0), as emitted by Dart's WasmGC backend.
GC_VALTYPE_MODULE = bytes([
    0x00, 0x61, 0x73, 0x6D, 0x01, 0x00, 0x00, 0x00,
    0x01, 0x06, 0x01, 0x60, 0x01, 0x6B, 0x01, 0x6B,  # type section
    0x03, 0x02, 0x01, 0x00,                          # function section
    0x0A, 0x06, 0x01, 0x04, 0x00, 0x20, 0x00, 0x0B,  # code section
])


class GcValtypeTests(unittest.TestCase):
    def test_abstract_heap_valtype(self):
        module = parse_module(GC_VALTYPE_MODULE)
        self.assertEqual(module.types[0].params, ["structref"])
        self.assertEqual(module.types[0].results, ["structref"])
        self.assertEqual(
            decompile_function(module, 0, module.bodies[0]),
            ["return a;"],
        )


if __name__ == "__main__":
    unittest.main()
