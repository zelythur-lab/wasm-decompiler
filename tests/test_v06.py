import base64
import unittest

from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.parser import parse_module

# clang --target=wasm32 -O2 -msimd128 output of samples/simd.c
SAMPLE_B64 = (
    "AGFzbQEAAAABIgdgAXwBfGAAAGACe3sBe2ABewF/YAF/AXtgAn97AGAAAXsDCgkBAgIDBAQFBgAE"
    "BQFwAQEBBQMBAAIGYA9/AUGAgAQLfwBBAAt/AEEBC38AQYCABAt/AEGAgAQLfwBBgIAEC38AQYSA"
    "BAt/AEEAC38AQQALfwBBAAt/AEGAgAQLfwBBgIAEC38AQZCABAt/AEGAgAgLfwBBgIAECwfeAhoG"
    "bWVtb3J5AgARX193YXNtX2NhbGxfY3RvcnMAAA9fX3N0YWNrX3BvaW50ZXIDAARhZGQ0AAEEbXVs"
    "ZgACB2V4dHJhY3QAAwVzcGxhdAAEBmxvYWRpdAAFB3N0b3JlaXQABgVrb25zdAAHB2NhbGxfZnAA"
    "CAJmcAMEGV9faW5kaXJlY3RfZnVuY3Rpb25fdGFibGUBAAxfX2Rzb19oYW5kbGUDBQpfX2RhdGFf"
    "ZW5kAwYOX19yb2RhdGFfc3RhcnQDBwxfX3JvZGF0YV9lbmQDCAtfX3N0YWNrX2xvdwMJDF9fc3Rh"
    "Y2tfaGlnaAMKDV9fZ2xvYmFsX2Jhc2UDCwtfX2hlYXBfYmFzZQMMCl9faGVhcF9lbmQDDQ1fX21l"
    "bW9yeV9iYXNlAwEMX190YWJsZV9iYXNlAwIVX193YXNtX2ZpcnN0X3BhZ2VfZW5kAw4KX190bHNf"
    "YmFzZQMDCnMJAgALCQAgASAA/a4BCwkAIAAgAf3mAQsHACAA/RsCCwYAIAD9EQsIACAA/QAAAAsK"
    "ACAAIAH9CwAACxQA/QwBAAAAAgAAAAMAAAAEAAAACyIAIABBACgCgICEgAARgICAgACAgICAAEQA"
    "AAAAAAD4P6ALAKEBBG5hbWUACglzaW1kLndhc20BUQkAEV9fd2FzbV9jYWxsX2N0b3JzAQRhZGQ0"
    "AgRtdWxmAwdleHRyYWN0BAVzcGxhdAUGbG9hZGl0BgdzdG9yZWl0BwVrb25zdAgHY2FsbF9mcAc7"
    "BAAPX19zdGFja19wb2ludGVyAQ1fX21lbW9yeV9iYXNlAgxfX3RhYmxlX2Jhc2UDCl9fdGxzX2Jh"
    "c2UAZwlwcm9kdWNlcnMBDHByb2Nlc3NlZC1ieQEMVWJ1bnR1IGNsYW5nQDIzLjEuOCAoKysyMDI2"
    "MTIwMTA3NDAyNSswN2QxZWVkNzgzZjMtMX5leHAxfjIwMjYxMjAxMTk0MDM2LjEwNCkAnQEPdGFy"
    "Z2V0X2ZlYXR1cmVzCSsLYnVsay1tZW1vcnkrD2J1bGstbWVtb3J5LW9wdCsWY2FsbC1pbmRpcmVj"
    "dC1vdmVybG9uZysKbXVsdGl2YWx1ZSsPbXV0YWJsZS1nbG9iYWxzKxNub250cmFwcGluZy1mcHRv"
    "aW50Kw9yZWZlcmVuY2UtdHlwZXMrCHNpZ24tZXh0KwdzaW1kMTI4"
)


class SimdTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.module = parse_module(base64.b64decode(SAMPLE_B64))
        cls.all_lines = []
        for index, body in enumerate(cls.module.bodies):
            cls.all_lines.extend(decompile_function(cls.module, index, body))

    def test_no_unsupported(self):
        bad = [line for line in self.all_lines if "unsupported" in line]
        self.assertEqual(bad, [])

    def test_simd_rendering(self):
        self.assertIn("return i32x4.extract_lane(a, 2);", self.all_lines)
        self.assertIn("return i32x4.splat(a);", self.all_lines)
        self.assertIn("return *(v128*)(a);", self.all_lines)

    def test_call_indirect_index_first(self):
        self.assertTrue(
            any("call_indirect(*(i32*)(0 + 65536), a)" in line
                for line in self.all_lines)
        )


if __name__ == "__main__":
    unittest.main()
