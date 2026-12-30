from __future__ import annotations

from dataclasses import dataclass

from wasm_decompiler.parser import Reader, VALTYPES, WasmError, _read_valtype


@dataclass
class Instruction:
    offset: int
    opcode: int
    name: str
    operands: tuple


OPCODES = {
    0x00: "unreachable",
    0x01: "nop",
    0x02: "block",
    0x03: "loop",
    0x04: "if",
    0x05: "else",
    0x06: "try",
    0x07: "catch",
    0x08: "throw",
    0x09: "rethrow",
    0x0A: "throw_ref",
    0x0B: "end",
    0x0C: "br",
    0x0D: "br_if",
    0x0E: "br_table",
    0x0F: "return",
    0x10: "call",
    0x11: "call_indirect",
    0x12: "return_call",
    0x14: "call_ref",
    0x15: "return_call_ref",
    0x13: "return_call_indirect",
    0x18: "delegate",
    0x19: "catch_all",
    0x1F: "try_table",
    0x1A: "drop",
    0x1B: "select",
    0x1C: "select_t",
    0x20: "local.get",
    0x21: "local.set",
    0x22: "local.tee",
    0x23: "global.get",
    0x24: "global.set",
    0x25: "table.get",
    0x26: "table.set",
    0x28: "i32.load",
    0x29: "i64.load",
    0x2A: "f32.load",
    0x2B: "f64.load",
    0x2C: "i32.load8_s",
    0x2D: "i32.load8_u",
    0x2E: "i32.load16_s",
    0x2F: "i32.load16_u",
    0x30: "i64.load8_s",
    0x31: "i64.load8_u",
    0x32: "i64.load16_s",
    0x33: "i64.load16_u",
    0x34: "i64.load32_s",
    0x35: "i64.load32_u",
    0x36: "i32.store",
    0x37: "i64.store",
    0x38: "f32.store",
    0x39: "f64.store",
    0x3A: "i32.store8",
    0x3B: "i32.store16",
    0x3C: "i64.store8",
    0x3D: "i64.store16",
    0x3E: "i64.store32",
    0x3F: "memory.size",
    0x40: "memory.grow",
    0x41: "i32.const",
    0x42: "i64.const",
    0x43: "f32.const",
    0x44: "f64.const",
    0x45: "i32.eqz",
    0x46: "i32.eq",
    0x47: "i32.ne",
    0x48: "i32.lt_s",
    0x49: "i32.lt_u",
    0x4A: "i32.gt_s",
    0x4B: "i32.gt_u",
    0x4C: "i32.le_s",
    0x4D: "i32.le_u",
    0x4E: "i32.ge_s",
    0x4F: "i32.ge_u",
    0x50: "i64.eqz",
    0x51: "i64.eq",
    0x52: "i64.ne",
    0x53: "i64.lt_s",
    0x54: "i64.lt_u",
    0x55: "i64.gt_s",
    0x56: "i64.gt_u",
    0x57: "i64.le_s",
    0x58: "i64.le_u",
    0x59: "i64.ge_s",
    0x5A: "i64.ge_u",
    0x5B: "f32.eq",
    0x5C: "f32.ne",
    0x5D: "f32.lt",
    0x5E: "f32.gt",
    0x5F: "f32.le",
    0x60: "f32.ge",
    0x61: "f64.eq",
    0x62: "f64.ne",
    0x63: "f64.lt",
    0x64: "f64.gt",
    0x65: "f64.le",
    0x66: "f64.ge",
    0x67: "i32.clz",
    0x68: "i32.ctz",
    0x69: "i32.popcnt",
    0x6A: "i32.add",
    0x6B: "i32.sub",
    0x6C: "i32.mul",
    0x6D: "i32.div_s",
    0x6E: "i32.div_u",
    0x6F: "i32.rem_s",
    0x70: "i32.rem_u",
    0x71: "i32.and",
    0x72: "i32.or",
    0x73: "i32.xor",
    0x74: "i32.shl",
    0x75: "i32.shr_s",
    0x76: "i32.shr_u",
    0x77: "i32.rotl",
    0x78: "i32.rotr",
    0x79: "i64.clz",
    0x7A: "i64.ctz",
    0x7B: "i64.popcnt",
    0x7C: "i64.add",
    0x7D: "i64.sub",
    0x7E: "i64.mul",
    0x7F: "i64.div_s",
    0x80: "i64.div_u",
    0x81: "i64.rem_s",
    0x82: "i64.rem_u",
    0x83: "i64.and",
    0x84: "i64.or",
    0x85: "i64.xor",
    0x86: "i64.shl",
    0x87: "i64.shr_s",
    0x88: "i64.shr_u",
    0x89: "i64.rotl",
    0x8A: "i64.rotr",
    0x8B: "f32.abs",
    0x8C: "f32.neg",
    0x8D: "f32.ceil",
    0x8E: "f32.floor",
    0x8F: "f32.trunc",
    0x90: "f32.nearest",
    0x91: "f32.sqrt",
    0x92: "f32.add",
    0x93: "f32.sub",
    0x94: "f32.mul",
    0x95: "f32.div",
    0x96: "f32.min",
    0x97: "f32.max",
    0x98: "f32.copysign",
    0x99: "f64.abs",
    0x9A: "f64.neg",
    0x9B: "f64.ceil",
    0x9C: "f64.floor",
    0x9D: "f64.trunc",
    0x9E: "f64.nearest",
    0x9F: "f64.sqrt",
    0xA0: "f64.add",
    0xA1: "f64.sub",
    0xA2: "f64.mul",
    0xA3: "f64.div",
    0xA4: "f64.min",
    0xA5: "f64.max",
    0xA6: "f64.copysign",
    0xA7: "i32.wrap_i64",
    0xA8: "i32.trunc_f32_s",
    0xA9: "i32.trunc_f32_u",
    0xAA: "i32.trunc_f64_s",
    0xAB: "i32.trunc_f64_u",
    0xAC: "i64.extend_i32_s",
    0xAD: "i64.extend_i32_u",
    0xAE: "i64.trunc_f32_s",
    0xAF: "i64.trunc_f32_u",
    0xB0: "i64.trunc_f64_s",
    0xB1: "i64.trunc_f64_u",
    0xB2: "f32.convert_i32_s",
    0xB3: "f32.convert_i32_u",
    0xB4: "f32.convert_i64_s",
    0xB5: "f32.convert_i64_u",
    0xB6: "f32.demote_f64",
    0xB7: "f64.convert_i32_s",
    0xB8: "f64.convert_i32_u",
    0xB9: "f64.convert_i64_s",
    0xBA: "f64.convert_i64_u",
    0xBB: "f64.promote_f32",
    0xBC: "i32.reinterpret_f32",
    0xBD: "i64.reinterpret_f64",
    0xBE: "f32.reinterpret_i32",
    0xBF: "f64.reinterpret_i64",
    0xC0: "i32.extend8_s",
    0xC1: "i32.extend16_s",
    0xC2: "i64.extend8_s",
    0xC3: "i64.extend16_s",
    0xC4: "i64.extend32_s",
    0xD0: "ref.null",
    0xD1: "ref.is_null",
    0xD2: "ref.func",
    0xD3: "ref.eq",
    0xD4: "ref.as_non_null",
    0xD5: "br_on_null",
    0xD6: "br_on_non_null",
}

_PREFIX = {
    0x00: "i32.trunc_sat_f32_s",
    0x01: "i32.trunc_sat_f32_u",
    0x02: "i32.trunc_sat_f64_s",
    0x03: "i32.trunc_sat_f64_u",
    0x04: "i64.trunc_sat_f32_s",
    0x05: "i64.trunc_sat_f32_u",
    0x06: "i64.trunc_sat_f64_s",
    0x07: "i64.trunc_sat_f64_u",
    0x08: "memory.init",
    0x09: "data.drop",
    0x0A: "memory.copy",
    0x0B: "memory.fill",
    0x0C: "table.init",
    0x0D: "elem.drop",
    0x0E: "table.copy",
    0x0F: "table.grow",
    0x10: "table.size",
    0x11: "table.fill",
}

_SIMD = {
    0: "v128.load", 1: "v128.load8x8_s", 2: "v128.load8x8_u",
    3: "v128.load16x4_s", 4: "v128.load16x4_u", 5: "v128.load32x2_s",
    6: "v128.load32x2_u", 7: "v128.load8_splat", 8: "v128.load16_splat",
    9: "v128.load32_splat", 10: "v128.load64_splat", 11: "v128.store",
    12: "v128.const", 13: "i8x16.shuffle", 14: "i8x16.swizzle",
    15: "i8x16.splat", 16: "i16x8.splat", 17: "i32x4.splat",
    18: "i64x2.splat", 19: "f32x4.splat", 20: "f64x2.splat",
    21: "i8x16.extract_lane_s", 22: "i8x16.extract_lane_u",
    23: "i8x16.replace_lane", 24: "i16x8.extract_lane_s",
    25: "i16x8.extract_lane_u", 26: "i16x8.replace_lane",
    27: "i32x4.extract_lane", 28: "i32x4.replace_lane",
    29: "i64x2.extract_lane", 30: "i64x2.replace_lane",
    31: "f32x4.extract_lane", 32: "f32x4.replace_lane",
    33: "f64x2.extract_lane", 34: "f64x2.replace_lane",
    84: "v128.load8_lane", 85: "v128.load16_lane", 86: "v128.load32_lane",
    87: "v128.load64_lane", 88: "v128.store8_lane", 89: "v128.store16_lane",
    90: "v128.store32_lane", 91: "v128.store64_lane",
    92: "v128.load32_zero", 93: "v128.load64_zero",
    94: "f32x4.demote_f64x2_zero", 95: "f64x2.promote_low_f32x4",
    174: "i32x4.add", 230: "f32x4.mul",
    35: "i8x16.eq", 36: "i8x16.ne", 37: "i8x16.lt_s", 38: "i8x16.lt_u",
    39: "i8x16.gt_s", 40: "i8x16.gt_u", 41: "i8x16.le_s", 42: "i8x16.le_u",
    43: "i8x16.ge_s", 44: "i8x16.ge_u", 45: "i16x8.eq", 46: "i16x8.ne",
    47: "i16x8.lt_s", 48: "i16x8.lt_u", 49: "i16x8.gt_s", 50: "i16x8.gt_u",
    51: "i16x8.le_s", 52: "i16x8.le_u", 53: "i16x8.ge_s", 54: "i16x8.ge_u",
    55: "i32x4.eq", 56: "i32x4.ne", 57: "i32x4.lt_s", 58: "i32x4.lt_u",
    59: "i32x4.gt_s", 60: "i32x4.gt_u", 61: "i32x4.le_s", 62: "i32x4.le_u",
    63: "i32x4.ge_s", 64: "i32x4.ge_u", 65: "f32x4.eq", 66: "f32x4.ne",
    67: "f32x4.lt", 68: "f32x4.gt", 69: "f32x4.le", 70: "f32x4.ge",
    71: "f64x2.eq", 72: "f64x2.ne", 73: "f64x2.lt", 74: "f64x2.gt",
    75: "f64x2.le", 76: "f64x2.ge", 77: "v128.not", 78: "v128.and",
    79: "v128.andnot", 80: "v128.or", 81: "v128.xor", 82: "v128.bitselect",
    83: "v128.any_true", 96: "i8x16.abs", 97: "i8x16.neg", 98: "i8x16.popcnt",
    99: "i8x16.all_true", 100: "i8x16.bitmask", 110: "i8x16.add", 113: "i8x16.sub",
    118: "i8x16.min_s", 119: "i8x16.min_u", 120: "i8x16.max_s", 121: "i8x16.max_u",
    128: "i16x8.abs", 129: "i16x8.neg", 131: "i16x8.all_true", 132: "i16x8.bitmask",
    142: "i16x8.add", 145: "i16x8.sub", 150: "i16x8.min_s", 151: "i16x8.min_u",
    152: "i16x8.max_s", 153: "i16x8.max_u", 160: "i32x4.abs", 161: "i32x4.neg",
    163: "i32x4.all_true", 164: "i32x4.bitmask", 174: "i32x4.add", 177: "i32x4.sub",
    181: "i32x4.mul", 182: "i32x4.min_s", 183: "i32x4.min_u", 184: "i32x4.max_s",
    185: "i32x4.max_u", 192: "i64x2.abs", 193: "i64x2.neg", 195: "i64x2.all_true",
    196: "i64x2.bitmask", 206: "i64x2.add", 209: "i64x2.sub", 213: "i64x2.mul",
    214: "i64x2.eq", 215: "i64x2.ne", 216: "i64x2.lt_s", 217: "i64x2.gt_s",
    218: "i64x2.le_s", 219: "i64x2.ge_s", 224: "f32x4.abs", 225: "f32x4.neg",
    227: "f32x4.sqrt", 228: "f32x4.add", 229: "f32x4.sub", 230: "f32x4.mul",
    231: "f32x4.div", 232: "f32x4.min", 233: "f32x4.max", 234: "f32x4.pmin",
    235: "f32x4.pmax", 236: "f64x2.abs", 237: "f64x2.neg", 239: "f64x2.sqrt",
    240: "f64x2.add", 241: "f64x2.sub", 242: "f64x2.mul", 243: "f64x2.div",
    244: "f64x2.min", 245: "f64x2.max", 246: "f64x2.pmin", 247: "f64x2.pmax",
    101: "i8x16.narrow_i16x8_s", 102: "i8x16.narrow_i16x8_u", 103: "f32x4.ceil",
    104: "f32x4.floor", 105: "f32x4.trunc", 106: "f32x4.nearest",
    107: "i8x16.shl", 108: "i8x16.shr_s", 109: "i8x16.shr_u",
    116: "f64x2.ceil", 117: "f64x2.floor", 122: "f64x2.trunc",
    124: "i16x8.extadd_pairwise_i8x16_s", 125: "i16x8.extadd_pairwise_i8x16_u", 126: "i32x4.extadd_pairwise_i16x8_s",
    127: "i32x4.extadd_pairwise_i16x8_u", 133: "i16x8.narrow_i32x4_s", 134: "i16x8.narrow_i32x4_u",
    135: "i16x8.extend_low_i8x16_s", 136: "i16x8.extend_high_i8x16_s", 137: "i16x8.extend_low_i8x16_u",
    138: "i16x8.extend_high_i8x16_u", 139: "i16x8.shl", 140: "i16x8.shr_s",
    141: "i16x8.shr_u", 148: "f64x2.nearest", 165: "i32x4.narrow_i64x2_s",
    166: "i32x4.narrow_i64x2_u", 167: "i32x4.extend_low_i16x8_s", 168: "i32x4.extend_high_i16x8_s",
    169: "i32x4.extend_low_i16x8_u", 170: "i32x4.extend_high_i16x8_u", 171: "i32x4.shl",
    172: "i32x4.shr_s", 173: "i32x4.shr_u", 199: "i64x2.extend_low_i32x4_s",
    200: "i64x2.extend_high_i32x4_s", 201: "i64x2.extend_low_i32x4_u", 202: "i64x2.extend_high_i32x4_u",
    203: "i64x2.shl", 204: "i64x2.shr_s", 205: "i64x2.shr_u",
    248: "i32x4.trunc_sat_f32x4_s", 249: "i32x4.trunc_sat_f32x4_u", 250: "f32x4.convert_i32x4_s",
    251: "f32x4.convert_i32x4_u", 252: "i32x4.trunc_sat_f64x2_s_zero", 253: "i32x4.trunc_sat_f64x2_u_zero",
    254: "f64x2.convert_low_i32x4_s", 255: "f64x2.convert_low_i32x4_u",
    256: "i8x16.relaxed_swizzle",
    257: "i32x4.relaxed_trunc_f32x4_s", 258: "i32x4.relaxed_trunc_f32x4_u",
    259: "i32x4.relaxed_trunc_f64x2_s_zero",
    260: "i32x4.relaxed_trunc_f64x2_u_zero",
    261: "f32x4.relaxed_madd", 262: "f32x4.relaxed_nmadd",
    263: "f64x2.relaxed_madd", 264: "f64x2.relaxed_nmadd",
    265: "i8x16.relaxed_laneselect", 266: "i16x8.relaxed_laneselect",
    267: "i32x4.relaxed_laneselect", 268: "i64x2.relaxed_laneselect",
    269: "f32x4.relaxed_min", 270: "f32x4.relaxed_max",
    271: "f64x2.relaxed_min", 272: "f64x2.relaxed_max",
    273: "i16x8.relaxed_q15mulr_s",
    274: "i16x8.relaxed_dot_i8x16_i7x16_s",
    275: "i32x4.relaxed_dot_i8x16_i7x16_add_s",
}

_GC = {
    0: "struct.new", 1: "struct.new_default", 2: "struct.get",
    3: "struct.get_s", 4: "struct.get_u", 5: "struct.set",
    6: "array.new", 7: "array.new_default", 8: "array.new_fixed",
    9: "array.new_data", 10: "array.new_elem", 11: "array.get",
    12: "array.get_s", 13: "array.get_u", 14: "array.set",
    15: "array.len", 16: "array.fill", 17: "array.copy",
    18: "array.init_data", 19: "array.init_elem", 20: "ref.test",
    21: "ref.cast", 22: "ref.cast", 23: "ref.cast", 24: "br_on_cast",
    25: "br_on_cast_fail",
    26: "any.convert_extern", 27: "extern.convert_any",
    28: "ref.i31", 29: "i31.get_s", 30: "i31.get_u",
}


_ATOMIC = {0: 'memory.atomic.notify', 1: 'memory.atomic.wait32', 2: 'memory.atomic.wait64', 3: 'atomic.fence', 16: 'i32.atomic.load', 17: 'i64.atomic.load', 18: 'i32.atomic.load8_u', 19: 'i32.atomic.load16_u', 20: 'i64.atomic.load8_u', 21: 'i64.atomic.load16_u', 22: 'i64.atomic.load32_u', 23: 'i32.atomic.store', 24: 'i64.atomic.store', 25: 'i32.atomic.store8', 26: 'i32.atomic.store16', 27: 'i64.atomic.store8', 28: 'i64.atomic.store16', 29: 'i64.atomic.store32', 30: 'i32.atomic.rmw.add', 31: 'i64.atomic.rmw.add', 32: 'i32.atomic.rmw8_u.add', 33: 'i32.atomic.rmw16_u.add', 34: 'i64.atomic.rmw8_u.add', 35: 'i64.atomic.rmw16_u.add', 36: 'i64.atomic.rmw32_u.add', 37: 'i32.atomic.rmw.sub', 38: 'i64.atomic.rmw.sub', 39: 'i32.atomic.rmw8_u.sub', 40: 'i32.atomic.rmw16_u.sub', 41: 'i64.atomic.rmw8_u.sub', 42: 'i64.atomic.rmw16_u.sub', 43: 'i64.atomic.rmw32_u.sub', 44: 'i32.atomic.rmw.and', 45: 'i64.atomic.rmw.and', 46: 'i32.atomic.rmw8_u.and', 47: 'i32.atomic.rmw16_u.and', 48: 'i64.atomic.rmw8_u.and', 49: 'i64.atomic.rmw16_u.and', 50: 'i64.atomic.rmw32_u.and', 51: 'i32.atomic.rmw.or', 52: 'i64.atomic.rmw.or', 53: 'i32.atomic.rmw8_u.or', 54: 'i32.atomic.rmw16_u.or', 55: 'i64.atomic.rmw8_u.or', 56: 'i64.atomic.rmw16_u.or', 57: 'i64.atomic.rmw32_u.or', 58: 'i32.atomic.rmw.xor', 59: 'i64.atomic.rmw.xor', 60: 'i32.atomic.rmw8_u.xor', 61: 'i32.atomic.rmw16_u.xor', 62: 'i64.atomic.rmw8_u.xor', 63: 'i64.atomic.rmw16_u.xor', 64: 'i64.atomic.rmw32_u.xor', 65: 'i32.atomic.rmw.xchg', 66: 'i64.atomic.rmw.xchg', 67: 'i32.atomic.rmw8_u.xchg', 68: 'i32.atomic.rmw16_u.xchg', 69: 'i64.atomic.rmw8_u.xchg', 70: 'i64.atomic.rmw16_u.xchg', 71: 'i64.atomic.rmw32_u.xchg', 72: 'i32.atomic.rmw.cmpxchg', 73: 'i64.atomic.rmw.cmpxchg', 74: 'i32.atomic.rmw8_u.cmpxchg', 75: 'i32.atomic.rmw16_u.cmpxchg', 76: 'i64.atomic.rmw8_u.cmpxchg', 77: 'i64.atomic.rmw16_u.cmpxchg', 78: 'i64.atomic.rmw32_u.cmpxchg'}


def decode(code: bytes) -> list[Instruction]:
    reader = Reader(code)
    instructions: list[Instruction] = []
    while not reader.eof:
        offset = reader.pos
        opcode = reader.read_byte()
        name = OPCODES.get(opcode)
        operands: tuple = ()
        if opcode == 0xFE:
            sub = reader.read_u32_leb()
            opcode = 0xFE00 + sub
            name = _ATOMIC.get(sub)
            if name is None:
                raise WasmError(f"unknown atomic opcode {sub} at offset {offset}")
            if sub == 3:
                operands = (reader.read_byte(),)
            else:
                operands = (reader.read_u32_leb(), reader.read_u64_leb())
        elif opcode == 0xFB:
            sub = reader.read_u32_leb()
            opcode = 0xFB00 + sub
            name = _GC.get(sub)
            if name is None:
                raise WasmError(f"unknown GC opcode {sub} at offset {offset}")
            if sub in (0, 1, 6, 7, 11, 12, 13, 14, 16):
                operands = (reader.read_u32_leb(),)
            elif sub in (2, 3, 4, 5, 8, 9, 10, 17, 18, 19):
                operands = (reader.read_u32_leb(), reader.read_u32_leb())
            elif sub in (20, 21, 22, 23):
                operands = (reader.read_i64_leb(),)
            elif sub in (24, 25):
                operands = (
                    reader.read_byte(),
                    reader.read_u32_leb(),
                    reader.read_i64_leb(),
                    reader.read_i64_leb(),
                )
        elif opcode == 0xFD:
            sub = reader.read_u32_leb()
            opcode = 0xFD00 + sub
            name = _SIMD.get(sub, f"simd.op{sub}")
            if sub <= 11 or sub in (92, 93):
                operands = (reader.read_u32_leb(), reader.read_u64_leb())
            elif sub in (12, 13):
                operands = (tuple(reader.read_bytes(16)),)
            elif 21 <= sub <= 34:
                operands = (reader.read_byte(),)
            elif 84 <= sub <= 91:
                operands = (reader.read_u32_leb(), reader.read_u64_leb(), reader.read_byte())
        elif opcode == 0xFC:
            sub = reader.read_u32_leb()
            opcode = 0xFC00 + sub
            name = _PREFIX.get(sub)
            if name is None:
                raise WasmError(
                    f"unknown prefix opcode 0x{sub:02x} at offset {offset}"
                )
            if sub <= 0x07:
                operands = ()
            elif sub == 0x08:
                operands = (reader.read_u32_leb(), reader.read_byte())
            elif sub == 0x09:
                operands = (reader.read_u32_leb(),)
            elif sub == 0x0A:
                operands = (reader.read_byte(), reader.read_byte())
            elif sub == 0x0B:
                operands = (reader.read_byte(),)
            elif sub == 0x0C:
                operands = (reader.read_u32_leb(), reader.read_u32_leb())
            elif sub == 0x0D:
                operands = (reader.read_u32_leb(),)
            elif sub == 0x0E:
                operands = (reader.read_u32_leb(), reader.read_u32_leb())
            elif sub in (0x0F, 0x10, 0x11):
                operands = (reader.read_u32_leb(),)
        elif name is None:
            raise WasmError(f"unknown opcode 0x{opcode:02x} at offset {offset}")
        elif opcode in (0x02, 0x03, 0x04, 0x06):
            peek = reader._data[reader.pos]
            if peek in VALTYPES or peek in (0x64, 0x63, 0x6A, 0x6B, 0x6C,
                                            0x6D, 0x6E, 0x71, 0x72, 0x73):
                operands = (_read_valtype(reader),)
            else:
                operands = (reader.read_i64_leb(),)
        elif opcode in (0x07, 0x08, 0x09, 0x0C, 0x0D, 0x10, 0x12, 0x18, 0xD2, 0xD5, 0xD6, 0x14, 0x15) or 0x20 <= opcode <= 0x26:
            operands = (reader.read_u32_leb(),)
        elif opcode == 0x0E:
            count = reader.read_u32_leb()
            targets = tuple(reader.read_u32_leb() for _ in range(count))
            operands = (targets, reader.read_u32_leb())
        elif opcode in (0x11, 0x13):
            operands = (reader.read_u32_leb(), reader.read_u32_leb())
        elif opcode == 0x1F:
            peek = reader._data[reader.pos]
            if peek in VALTYPES or peek in (0x64, 0x63, 0x6A, 0x6B, 0x6C,
                                            0x6D, 0x6E, 0x71, 0x72, 0x73):
                blocktype = _read_valtype(reader)
            else:
                blocktype = reader.read_i64_leb()
            clauses = []
            for _ in range(reader.read_u32_leb()):
                kind = reader.read_byte()
                tag = reader.read_u32_leb() if kind in (0, 1) else None
                label = reader.read_u32_leb()
                clauses.append((kind, tag, label))
            operands = (blocktype, tuple(clauses))
        elif opcode == 0x1C:
            count = reader.read_u32_leb()
            names: list[str] = []
            for _ in range(count):
                names.append(_read_valtype(reader))
            operands = (tuple(names),)
        elif opcode == 0xD0:
            operands = (reader.read_i64_leb(),)
        elif 0x28 <= opcode <= 0x3E:
            operands = (reader.read_u32_leb(), reader.read_u64_leb())
        elif opcode in (0x3F, 0x40):
            operands = (reader.read_byte(),)
        elif opcode == 0x41:
            operands = (reader.read_i32_leb(),)
        elif opcode == 0x42:
            operands = (reader.read_i64_leb(),)
        elif opcode == 0x43:
            operands = (reader.read_f32(),)
        elif opcode == 0x44:
            operands = (reader.read_f64(),)
        instructions.append(Instruction(offset, opcode, name, operands))
    return instructions


def format_instruction(ins: Instruction) -> str:
    parts = [ins.name]
    for operand in ins.operands:
        parts.append(str(operand))
    return " ".join(parts)
