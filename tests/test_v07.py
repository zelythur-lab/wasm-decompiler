import base64
import unittest

from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.parser import parse_module

# clang --target=wasm32 -O2 -fno-builtin output of samples/big.c
BIG_B64 = (
    "AGFzbQEAAAABIgZgAABgAn9/AX9gAn9/AGADf39/AX9gAX8Bf2AEf39/fwADCgkAAQIDBAEFBAQF"
    "AwEAAQZZDn8BQYCABAt/AEEAC38AQQELfwBBgIAEC38AQYCABAt/AEGAgAQLfwBBAAt/AEEAC38A"
    "QQALfwBBgIAEC38AQYCABAt/AEGAgAQLfwBBgIAEC38AQYCABAsH2AIYBm1lbW9yeQIAEV9fd2Fz"
    "bV9jYWxsX2N0b3JzAAAPX19zdGFja19wb2ludGVyAwAIaGFzaF9taXgAAQtidWJibGVfc29ydAAC"
    "DWJpbmFyeV9zZWFyY2gAAwdzdHJfbGVuAAQHc3RyX2NtcAAFB21hdF9tdWwABgxjb3VudF9wcmlt"
    "ZXMABwdjb2xsYXR6AAgMX19kc29faGFuZGxlAwQKX19kYXRhX2VuZAMFDl9fcm9kYXRhX3N0YXJ0"
    "AwYMX19yb2RhdGFfZW5kAwcLX19zdGFja19sb3cDCAxfX3N0YWNrX2hpZ2gDCQ1fX2dsb2JhbF9i"
    "YXNlAwoLX19oZWFwX2Jhc2UDCwpfX2hlYXBfZW5kAwwNX19tZW1vcnlfYmFzZQMBDF9fdGFibGVf"
    "YmFzZQMCFV9fd2FzbV9maXJzdF9wYWdlX2VuZAMNCl9fdGxzX2Jhc2UDAwqKCQkCAAunAQEEfwJA"
    "IAFBAU4NAEHFu/KIeA8LAkACQAJAIAFBAUcNAEHFu/KIeCECQQAhAQwBCyABQQFxIQMgAUH+////"
    "B3EhBEHFu/KIeCECQQAhAQNAIAIgACABaiIFLQAAc0GTg4AIbEEbdyAFQQFqLQAAc0GTg4AIbEEb"
    "dyECIAQgAUECaiIBRw0ACyADRQ0BCyACIAAgAWotAABzQZODgAhsQRt3IQILIAILmAIBC38CQCAB"
    "QQFIDQAgAUF/aiECIAFBfmohA0EAIQQDQAJAIAEgBGtBAkgNAEEBIQUgACgCACEGQQAhBwJAIAMg"
    "BEYNACACQX5xIQggASAEQX9zakEBcSEJQQAhByAAIQUDQAJAAkAgBiAFQQRqIgooAgAiC0oNACAL"
    "IQYMAQsgBSALNgIAIAogBjYCAAsCQAJAIAYgBUEIaiILKAIAIgxKDQAgDCEGDAELIAVBCGogBjYC"
    "ACAKIAw2AgALIAshBSAIIAdBAmoiB0cNAAsgCUUNASAHQQFqIQULIAYgACAFQQJ0aiIFKAIAIgpM"
    "DQAgBSAGNgIAIAAgB0ECdGogCjYCAAsgAkF/aiECIARBAWoiBCABRw0ACwsLYQEDfwJAIAFBAU4N"
    "AEF/DwsgAUF/aiEBQQAhAwNAAkAgACABIANqQQF2IgRBAnRqKAIAIgUgAkcNACAEDwsgBEEBaiAD"
    "IAUgAkgiBRsiAyABIARBf2ogBRsiAUwNAAtBfwsnAQN/QQAhAQNAIAAgAWohAiABQQFqIgMhASAC"
    "LQAADQALIANBf2oLYQEBfwJAAkAgAC0AACICDQBBACECDAELIABBAWohAAJAA0AgAkH/AXEgAS0A"
    "AEcNASABQQFqIQEgAC0AACECIABBAWohACACDQALQQAhAgsgAkH/AXEhAgsgAiABLQAAawufAgMM"
    "fwF8An8CQCADQQFIDQAgA0EEdCEEIANBA3QhBSADQf7///8HcSEGIANBAXEhB0EAIQggACEJA0Ag"
    "AiAIIANsQQN0IgpqIQsgACAKaiEMIAEhDUEAIQ4DQCAOQQN0IQ9EAAAAAAAAAAAhEEEAIRECQAJA"
    "IANBAUYNACANIQogCSESA0AgEkEIaisDACAKIAVqKwMAoiASKwMAIAorAwCiIBCgoCEQIAogBGoh"
    "CiASQRBqIRIgBiARQQJqIhFHDQALIAdFDQELIAwgEUEDdGorAwAgASAPaiARIANsQQN0aisDAKIg"
    "EKAhEAsgCyAPaiAQOQMAIA1BCGohDSAOQQFqIg4gA0cNAAsgCSAFaiEJIAhBAWoiCCADRw0ACwsL"
    "eAEFf0ECIQFBACECAkAgAEECSA0AQQAhAgNAQQEhAwJAIAEiBEEESQ0AQQMhAQJAA0AgBCABQX9q"
    "cEUNAUEBIQMgASABbCEFIAFBAWohASAFIARLDQIMAAsLQQAhAwsgBEEBaiEBIAMgAmohAiAEIABH"
    "DQALCyACCzwBAX9BACEBAkAgAEECSA0AQQAhAQNAIAFBAWohASAAQQNsQQFqIABBAXYgAEEBcRsi"
    "AEEBSw0ACwsgAQsAuwEEbmFtZQAJCGJpZy53YXNtAWwJABFfX3dhc21fY2FsbF9jdG9ycwEIaGFz"
    "aF9taXgCC2J1YmJsZV9zb3J0Aw1iaW5hcnlfc2VhcmNoBAdzdHJfbGVuBQdzdHJfY21wBgdtYXRf"
    "bXVsBwxjb3VudF9wcmltZXMIB2NvbGxhdHoHOwQAD19fc3RhY2tfcG9pbnRlcgENX19tZW1vcnlf"
    "YmFzZQIMX190YWJsZV9iYXNlAwpfX3Rsc19iYXNlAGcJcHJvZHVjZXJzAQxwcm9jZXNzZWQtYnkB"
    "DFVidW50dSBjbGFuZ0AyMy4xLjggKCsrMjAyNjEyMDEwNzQwMjUrMDdkMWVlZDc4M2YzLTF+ZXhw"
    "MX4yMDI2MTIwMTE5NDAzNi4xMDQpAJQBD3RhcmdldF9mZWF0dXJlcwgrC2J1bGstbWVtb3J5Kw9i"
    "dWxrLW1lbW9yeS1vcHQrFmNhbGwtaW5kaXJlY3Qtb3ZlcmxvbmcrCm11bHRpdmFsdWUrD211dGFi"
    "bGUtZ2xvYmFscysTbm9udHJhcHBpbmctZnB0b2ludCsPcmVmZXJlbmNlLXR5cGVzKwhzaWduLWV4"
    "dA=="
)


def _sec(section_id, payload):
    return bytes([section_id, len(payload)]) + payload


def gc_module():
    types = _sec(1, bytes([
        3,
        0x5F, 2, 0x7F, 1, 0x7F, 1,          # struct { i32, i32 }
        0x60, 2, 0x7F, 0x7F, 1, 0x63, 0,    # (i32, i32) -> (ref null 0)
        0x60, 1, 0x63, 0, 1, 0x7F,          # ((ref null 0)) -> i32
    ]))
    funcs = _sec(3, bytes([2, 1, 2]))
    body1 = bytes([0, 0x20, 0, 0x20, 1, 0xFB, 0, 0, 0x0B])
    body2 = bytes([0, 0x20, 0, 0xFB, 2, 0, 1, 0x0B])
    code = _sec(10, bytes([2, len(body1)]) + body1 + bytes([len(body2)]) + body2)
    return b"\x00asm\x01\x00\x00\x00" + types + funcs + code


class GcTests(unittest.TestCase):
    def test_struct_new_and_get(self):
        module = parse_module(gc_module())
        self.assertEqual(module.struct_fields, {0: 2})
        self.assertEqual(
            decompile_function(module, 0, module.bodies[0]),
            ["return struct0(a, b);"],
        )
        self.assertEqual(
            decompile_function(module, 1, module.bodies[1]),
            ["return a.field1;"],
        )


class BigBinaryTests(unittest.TestCase):
    def test_big_sample_no_unsupported(self):
        module = parse_module(base64.b64decode(BIG_B64))
        self.assertGreaterEqual(len(module.bodies), 9)
        bad = []
        for index, body in enumerate(module.bodies):
            bad += [line for line in decompile_function(module, index, body)
                    if "unsupported" in line]
        self.assertEqual(bad, [])


if __name__ == "__main__":
    unittest.main()
