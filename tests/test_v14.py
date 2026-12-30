import base64
import unittest

from wasm_decompiler.decompile import decompile_function
from wasm_decompiler.parser import parse_module

# clang --target=wasm32 -O2 -msimd128 output using extract_lane_s/_u
LANE_B64 = (
    "AGFzbQEAAAABDgNgAABgAXsBf2ABfwF/AwQDAAECBQMBAAEGWQ5/AUGAgAQLfwBBAAt/AEEBC38A"
    "QYCABAt/AEGAgAQLfwBBgIAEC38AQQALfwBBAAt/AEEAC38AQYCABAt/AEGAgAQLfwBBgIAEC38A"
    "QYCABAt/AEGAgAQLB4wCEgZtZW1vcnkCABFfX3dhc21fY2FsbF9jdG9ycwAAD19fc3RhY2tfcG9p"
    "bnRlcgMACGxhbmVfc3VtAAEGbmVzdGVkAAIMX19kc29faGFuZGxlAwQKX19kYXRhX2VuZAMFDl9f"
    "cm9kYXRhX3N0YXJ0AwYMX19yb2RhdGFfZW5kAwcLX19zdGFja19sb3cDCAxfX3N0YWNrX2hpZ2gD"
    "CQ1fX2dsb2JhbF9iYXNlAwoLX19oZWFwX2Jhc2UDCwpfX2hlYXBfZW5kAwwNX19tZW1vcnlfYmFz"
    "ZQMBDF9fdGFibGVfYmFzZQMCFV9fd2FzbV9maXJzdF9wYWdlX2VuZAMNCl9fdGxzX2Jhc2UDAwon"
    "AwIACw0AIAD9GAAgAP0ZAWoLFAAgAEEJIABBCUkbQX8gAEEKSRsLAHYEbmFtZQAKCWxhbmUud2Fz"
    "bQEmAwARX193YXNtX2NhbGxfY3RvcnMBCGxhbmVfc3VtAgZuZXN0ZWQHOwQAD19fc3RhY2tfcG9p"
    "bnRlcgENX19tZW1vcnlfYmFzZQIMX190YWJsZV9iYXNlAwpfX3Rsc19iYXNlAGcJcHJvZHVjZXJz"
    "AQxwcm9jZXNzZWQtYnkBDFVidW50dSBjbGFuZ0AyMy4xLjggKCsrMjAyNjEyMDEwNzQwMjUrMDdk"
    "MWVlZDc4M2YzLTF+ZXhwMX4yMDI2MTIwMTE5NDAzNi4xMDQpAJ0BD3RhcmdldF9mZWF0dXJlcwkr"
    "C2J1bGstbWVtb3J5Kw9idWxrLW1lbW9yeS1vcHQrFmNhbGwtaW5kaXJlY3Qtb3ZlcmxvbmcrCm11"
    "bHRpdmFsdWUrD211dGFibGUtZ2xvYmFscysTbm9udHJhcHBpbmctZnB0b2ludCsPcmVmZXJlbmNl"
    "LXR5cGVzKwhzaWduLWV4dCsHc2ltZDEyOA=="
)


class LaneTests(unittest.TestCase):
    def test_extract_lane_variants(self):
        module = parse_module(base64.b64decode(LANE_B64))
        joined = "\n".join(
            line for index, body in enumerate(module.bodies)
            for line in decompile_function(module, index, body))
        self.assertIn("i16x8.extract_lane_u(a, 1)", joined)
        self.assertNotIn("unsupported", joined)


if __name__ == "__main__":
    unittest.main()
