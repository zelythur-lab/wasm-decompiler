import base64
import unittest

from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.parser import parse_module

# clang --target=wasm32 -O2 output of samples/sample.c, base64-embedded
SAMPLE_B64 = (
    "AGFzbQEAAAABEwRgAABgAX8Bf2ACf38Bf2AAAX8DBwYAAQIBAwIFAwEAAgZdDn8BQYCABAt/AEEA"
    "C38AQQELfwBBgIAEC38AQYCABAt/AEGLgAQLfwBBgIAEC38AQYuABAt/AEEAC38AQYCABAt/AEGA"
    "gAQLfwBBkIAEC38AQYCACAt/AEGAgAQLB6YCFQZtZW1vcnkCABFfX3dhc21fY2FsbF9jdG9ycwAA"
    "D19fc3RhY2tfcG9pbnRlcgMAA2ZpYgABA2djZAACCGNsYXNzaWZ5AAMIZ3JlZXRpbmcABAlzdW1f"
    "YXJyYXkABQxfX2Rzb19oYW5kbGUDBApfX2RhdGFfZW5kAwUOX19yb2RhdGFfc3RhcnQDBgxfX3Jv"
    "ZGF0YV9lbmQDBwtfX3N0YWNrX2xvdwMIDF9fc3RhY2tfaGlnaAMJDV9fZ2xvYmFsX2Jhc2UDCgtf"
    "X2hlYXBfYmFzZQMLCl9faGVhcF9lbmQDDA1fX21lbW9yeV9iYXNlAwEMX190YWJsZV9iYXNlAwIV"
    "X193YXNtX2ZpcnN0X3BhZ2VfZW5kAw0KX190bHNfYmFzZQMDCoMDBgIAC5IBAQN/QQEhAQJAIABB"
    "AU4NAEEADwsgAEEHcSECQQAhAwJAAkAgAEEISQ0AIABB+P///wdxIQBBACEDQQEhAQNAIAEgA2oi"
    "AyABaiIBIANqIgMgAWoiASADaiIDIAFqIgEgA2oiAyABaiEBIABBeGoiAA0ACyACRQ0BCwNAIAMg"
    "ASIDaiEBIAJBf2oiAg0ACwsgAwskAQF/AkAgAQ0AIAAPCwNAIAAgASICbyEBIAIhACABDQALIAIL"
    "DQAgAEEASiAAQQBIawsIAEGAgISAAAutAQEEfwJAIAFBAU4NAEEADwsgAUEDcSECQQAhA0EAIQQC"
    "QAJAIAFBBEkNACABQfz///8HcSEFQQAhAyAAIQFBACEEA0AgAUEMaigCACABQQhqKAIAIAFBBGoo"
    "AgAgASgCACAEampqaiEEIAFBEGohASAFIANBBGoiA0cNAAsgAkUNAQsgACADQQJ0aiEBA0AgASgC"
    "ACAEaiEEIAFBBGohASACQX9qIgINAAsLIAQLCxMBAEGAgAQLC2hlbGxvIHdhc20AAJsBBG5hbWUA"
    "DAtzYW1wbGUud2FzbQE9BgARX193YXNtX2NhbGxfY3RvcnMBA2ZpYgIDZ2NkAwhjbGFzc2lmeQQI"
    "Z3JlZXRpbmcFCXN1bV9hcnJheQc7BAAPX19zdGFja19wb2ludGVyAQ1fX21lbW9yeV9iYXNlAgxf"
    "X3RhYmxlX2Jhc2UDCl9fdGxzX2Jhc2UJCgEABy5yb2RhdGEAZwlwcm9kdWNlcnMBDHByb2Nlc3Nl"
    "ZC1ieQEMVWJ1bnR1IGNsYW5nQDIzLjEuOCAoKysyMDI2MTIwMTA3NDAyNSswN2QxZWVkNzgzZjMt"
    "MX5leHAxfjIwMjYxMjAxMTk0MDM2LjEwNCkAlAEPdGFyZ2V0X2ZlYXR1cmVzCCsLYnVsay1tZW1v"
    "cnkrD2J1bGstbWVtb3J5LW9wdCsWY2FsbC1pbmRpcmVjdC1vdmVybG9uZysKbXVsdGl2YWx1ZSsP"
    "bXV0YWJsZS1nbG9iYWxzKxNub250cmFwcGluZy1mcHRvaW50Kw9yZWZlcmVuY2UtdHlwZXMrCHNp"
    "Z24tZXh0"
)


class RealCompilerOutputTests(unittest.TestCase):
    """sample.wasm is real clang --target=wasm32 -O2 output of sample.c."""

    @classmethod
    def setUpClass(cls):
        cls.module = parse_module(base64.b64decode(SAMPLE_B64))
        cls.all_lines = []
        for index, body in enumerate(cls.module.bodies):
            cls.all_lines.extend(decompile_function(cls.module, index, body))

    def test_function_names_from_name_section(self):
        names = set(self.module.function_names.values())
        self.assertTrue({"fib", "gcd", "classify", "greeting", "sum_array"} <= names)

    def test_no_unsupported_instructions(self):
        bad = [line for line in self.all_lines if "unsupported" in line]
        self.assertEqual(bad, [])

    def test_string_annotation(self):
        self.assertIn('return 65536 /* "hello wasm" */;', self.all_lines)

    def test_loops_present(self):
        self.assertTrue(any("while" in line for line in self.all_lines))


if __name__ == "__main__":
    unittest.main()
