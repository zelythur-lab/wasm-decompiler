import unittest

from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.parser import parse_module


def build_wasm():
    header = bytes.fromhex("0061736d01000000")
    type_sec = bytes([1, 5, 1, 0x60, 0, 1, 0x7F])
    func_sec = bytes([3, 2, 1, 0])
    mem_sec = bytes([5, 3, 1, 0, 1])
    code_sec = bytes([10, 7, 1, 5, 0, 0x41, 0x80, 0x08, 0x0B])
    data_sec = bytes([11, 12, 1, 0, 0x41, 0x80, 0x08, 0x0B, 5]) + b"hello"
    return header + type_sec + func_sec + mem_sec + code_sec + data_sec


class SugarAndStringTests(unittest.TestCase):
    def test_data_segment_string_annotation(self):
        module = parse_module(build_wasm())
        self.assertEqual(module.data_segments, [(1024, b"hello")])
        lines = decompile_function(module, 0, module.bodies[0])
        self.assertEqual(lines, ['return 1024 /* "hello" */;'])

    def test_unknown_section_skipped(self):
        wasm = build_wasm() + bytes([9, 2, 1, 0])  # element section, skipped
        module = parse_module(wasm)
        self.assertEqual(len(module.bodies), 1)


if __name__ == "__main__":
    unittest.main()
