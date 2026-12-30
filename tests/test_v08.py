import base64
import os
import tempfile
import unittest

from wasm_decompiler.cli import main
from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.parser import parse_module

# clang --target=wasm32 -O2 -matomics output of samples/atomics.c
ATOMICS_B64 = (
    "AGFzbQEAAAABFwVgAABgAX8AYAABf2ABfwF/YAJ/fwF/AwgHAAEAAgMEAgUEAQMCEAZvEn8BQYCA"
    "BAt/AUEAC38AQQALfwBBAAt/AEEAC38AQQELfwBBgIAEC38AQYCABAt/AEGIgAQLfwBBAAt/AEEA"
    "C38AQQALfwBBgIAEC38AQYCABAt/AEGQgAQLfwBBgIAIC38AQYCABAt/AEGEgAQLB4EDGgZtZW1v"
    "cnkCABFfX3dhc21fY2FsbF9jdG9ycwAAD19fc3RhY2tfcG9pbnRlcgMACl9fdGxzX2Jhc2UDAQpf"
    "X3Rsc19zaXplAwILX190bHNfYWxpZ24DAw9fX3dhc21faW5pdF90bHMAAQRidW1wAAMHY291bnRl"
    "cgMGBHN3YXAABANjYXMABQxsb2FkX2NvdW50ZXIABgxfX2Rzb19oYW5kbGUDBwpfX2RhdGFfZW5k"
    "AwgOX19yb2RhdGFfc3RhcnQDCQxfX3JvZGF0YV9lbmQDCgtfX3N0YWNrX2xvdwMLDF9fc3RhY2tf"
    "aGlnaAMMDV9fZ2xvYmFsX2Jhc2UDDQtfX2hlYXBfYmFzZQMOCl9faGVhcF9lbmQDDw1fX21lbW9y"
    "eV9iYXNlAwQMX190YWJsZV9iYXNlAwUVX193YXNtX2ZpcnN0X3BhZ2VfZW5kAxAXX193YXNtX2lu"
    "aXRfbWVtb3J5X2ZsYWcDERJfX3dhc21faW5pdF9tZW1vcnkAAggBAgqSAQcCAAsCAAtLAAJAAkAC"
    "QEGEgARBAEEB/kgCAA4CAAECC0GAgARBAEEE/AsAQYSABEEC/hcCAEGEgARBf/4AAgAaDAELQYSA"
    "BEEBQn/+AQIAGgsLEQBBAEEB/h4CgICEgABBAWoLDgBBACAA/kECgICEgAALEABBACAAIAH+SAKA"
    "gISAAAsMAEEA/hACgICEgAALAMQBBG5hbWUADQxhdG9taWNzLndhc20BWAcAEV9fd2FzbV9jYWxs"
    "X2N0b3JzAQ9fX3dhc21faW5pdF90bHMCEl9fd2FzbV9pbml0X21lbW9yeQMEYnVtcAQEc3dhcAUD"
    "Y2FzBgxsb2FkX2NvdW50ZXIHVAYAD19fc3RhY2tfcG9pbnRlcgEKX190bHNfYmFzZQIKX190bHNf"
    "c2l6ZQMLX190bHNfYWxpZ24EDV9fbWVtb3J5X2Jhc2UFDF9fdGFibGVfYmFzZQBnCXByb2R1Y2Vy"
    "cwEMcHJvY2Vzc2VkLWJ5AQxVYnVudHUgY2xhbmdAMjMuMS44ICgrKzIwMjYxMjAxMDc0MDI1KzA3"
    "ZDFlZWQ3ODNmMy0xfmV4cDF+MjAyNjEyMDExOTQwMzYuMTA0KQCdAQ90YXJnZXRfZmVhdHVyZXMJ"
    "KwdhdG9taWNzKwtidWxrLW1lbW9yeSsPYnVsay1tZW1vcnktb3B0KxZjYWxsLWluZGlyZWN0LW92"
    "ZXJsb25nKwptdWx0aXZhbHVlKw9tdXRhYmxlLWdsb2JhbHMrE25vbnRyYXBwaW5nLWZwdG9pbnQr"
    "D3JlZmVyZW5jZS10eXBlcysIc2lnbi1leHQ="
)


def _sec(section_id, payload):
    return bytes([section_id, len(payload)]) + payload


class AtomicsTests(unittest.TestCase):
    def test_atomics_no_unsupported(self):
        module = parse_module(base64.b64decode(ATOMICS_B64))
        bad = []
        for index, body in enumerate(module.bodies):
            bad += [line for line in decompile_function(module, index, body)
                    if "unsupported" in line]
        self.assertEqual(bad, [])


class ExceptionTests(unittest.TestCase):
    def test_try_table_throw(self):
        types = _sec(1, bytes([2, 0x60, 0, 0, 0x60, 1, 0x7F, 0]))
        tags = _sec(13, bytes([1, 0, 1]))
        funcs = _sec(3, bytes([1, 0]))
        body = bytes([0, 0x02, 0x40, 0x1F, 0x40, 1, 0x00, 0, 0,
                      0x41, 42, 0x08, 0, 0x0B, 0x0B, 0x0B])
        code = _sec(10, bytes([1, len(body)]) + body)
        module = parse_module(b"\x00asm\x01\x00\x00\x00" + types + funcs + tags + code)
        self.assertEqual(module.tags, [1])
        lines = decompile_function(module, 0, module.bodies[0])
        self.assertTrue(any("try" in line and "tag0" in line for line in lines))
        self.assertIn("    throw tag0(42);", lines)


class CliTests(unittest.TestCase):
    def test_func_filter_and_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            wasm_path = os.path.join(tmp, "a.wasm")
            out_path = os.path.join(tmp, "out.txt")
            with open(wasm_path, "wb") as fh:
                fh.write(base64.b64decode(ATOMICS_B64))
            rc = main(["-d", "--func", "bump", "-o", out_path, wasm_path])
            self.assertEqual(rc, 0)
            with open(out_path, encoding="utf-8") as fh:
                text = fh.read()
            self.assertIn("bump", text)
            self.assertNotIn("load_counter", text)


if __name__ == "__main__":
    unittest.main()
