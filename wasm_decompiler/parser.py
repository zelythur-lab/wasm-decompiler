from __future__ import annotations

import struct
from dataclasses import dataclass, field
from typing import Dict, List


class WasmError(Exception):
    """Raised when a WebAssembly binary is malformed."""

class Reader:
    def __init__(self, data: bytes, pos: int = 0) -> None:
        self._data = data
        self.pos = pos

    @property
    def eof(self) -> bool:
        return self.pos >= len(self._data)

    def _require(self, n: int) -> None:
        remaining = len(self._data) - self.pos
        if remaining < n:
            raise WasmError(
                f"unexpected end of data: need {n} byte(s) at offset {self.pos}, "
                f"only {remaining} remain"
            )

    def read_byte(self) -> int:
        self._require(1)
        value = self._data[self.pos]
        self.pos += 1
        return value

    def read_bytes(self, n: int) -> bytes:
        self._require(n)
        chunk = self._data[self.pos:self.pos + n]
        self.pos += n
        return chunk

    def _read_leb(self, unsigned: bool, bits: int) -> int:
        result = 0
        shift = 0
        while True:
            self._require(1)
            byte = self._data[self.pos]
            self.pos += 1
            result |= (byte & 0x7F) << shift
            if not (byte & 0x80):
                break
            shift += 7
            if shift >= bits:
                raise WasmError(
                    f"LEB128 value exceeds {bits} bits at offset {self.pos - 1}"
                )
        if unsigned:
            return result
        if byte & 0x40:
            result -= 1 << (shift + 7)
        return result

    def read_u32_leb(self) -> int:
        return self._read_leb(True, 32)

    def read_i32_leb(self) -> int:
        return self._read_leb(False, 32)

    def read_i64_leb(self) -> int:
        return self._read_leb(False, 64)

    def read_u64_leb(self) -> int:
        return self._read_leb(True, 64)

    def read_f32(self) -> float:
        try:
            return struct.unpack("<f", self.read_bytes(4))[0]
        except struct.error as exc:
            raise WasmError(f"cannot read f32 at offset {self.pos - 4}: {exc}") from exc

    def read_f64(self) -> float:
        try:
            return struct.unpack("<d", self.read_bytes(8))[0]
        except struct.error as exc:
            raise WasmError(f"cannot read f64 at offset {self.pos - 8}: {exc}") from exc

    def read_name(self) -> str:
        length = self.read_u32_leb()
        raw = self.read_bytes(length)
        try:
            return raw.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise WasmError(
                f"invalid UTF-8 in name at offset {self.pos - length}: {exc}"
            ) from exc


VALTYPES = {
    0x7F: "i32",
    0x7E: "i64",
    0x7D: "f32",
    0x7C: "f64",
    0x7B: "v128",
    0x70: "funcref",
    0x6F: "externref",
}

@dataclass
class FuncType:
    params: List[str]
    results: List[str]
@dataclass
class Import:
    module: str
    name: str
    kind: int
    type_index: int
@dataclass
class Export:
    name: str
    kind: int
    index: int
@dataclass
class FunctionBody:
    locals: List[str]
    code: bytes
@dataclass
class Module:
    types: List[FuncType] = field(default_factory=list)
    imports: List[Import] = field(default_factory=list)
    func_type_indices: List[int] = field(default_factory=list)
    exports: List[Export] = field(default_factory=list)
    bodies: List[FunctionBody] = field(default_factory=list)
    function_names: Dict[int, str] = field(default_factory=dict)
    memory_min: int | None = None
    globals_count: int = 0
    data_segments: List[tuple] = field(default_factory=list)
    struct_fields: Dict[int, int] = field(default_factory=dict)
    tags: List[int] = field(default_factory=list)


_HEAP_TYPES = {
    -16: "func", -17: "extern", -18: "any", -19: "eq", -20: "i31",
    -21: "struct", -22: "array", -15: "none", -13: "nofunc",
    -14: "noextern", -23: "exn", -12: "noexn", -24: "string",
}


def _read_heap_type(reader: Reader) -> str:
    value = reader.read_i64_leb()
    if value >= 0:
        return str(value)
    return _HEAP_TYPES.get(value, f"heap{value}")


def _read_valtype(reader: Reader) -> str:
    code = reader.read_byte()
    if code in (0x64, 0x63):  # ref / ref null
        heap = _read_heap_type(reader)
        return f"(ref {heap})" if code == 0x64 else f"(ref null {heap})"
    if code == 0x78:
        return "i8"
    if code == 0x77:
        return "i16"
    # Abstract heap type shorthand: structref 0x6B, arrayref 0x6A, etc.
    heap_name = _HEAP_TYPES.get(code - 128)
    if heap_name is not None:
        return f"{heap_name}ref"
    if code not in VALTYPES:
        raise WasmError(f"unknown valtype 0x{code:02x}")
    return VALTYPES[code]


def _read_limits(reader: Reader) -> int:
    flags = reader.read_byte()
    # Flag 0x04 marks 64-bit limits (memory64 / table64).
    read = reader.read_u64_leb if flags & 0x04 else reader.read_u32_leb
    minimum = read()
    if flags & 0x01:
        read()
    return minimum


def _parse_type_section(reader: Reader, module: Module) -> None:
    count = reader.read_u32_leb()
    for _ in range(count):
        _parse_type_entry(reader, module)


def _parse_type_entry(reader: Reader, module: Module) -> None:
    form = reader.read_byte()
    if form == 0x4E:  # rec group
        for _ in range(reader.read_u32_leb()):
            _parse_type_entry(reader, module)
        return
    if form in (0x50, 0x4F):  # sub / sub final
        for _ in range(reader.read_u32_leb()):
            reader.read_u32_leb()  # supertype index
        form = reader.read_byte()
    index = len(module.types)
    if form == 0x60:  # func
        params = [_read_valtype(reader) for _ in range(reader.read_u32_leb())]
        results = [_read_valtype(reader) for _ in range(reader.read_u32_leb())]
        module.types.append(FuncType(params, results))
    elif form == 0x5F:  # struct
        fields = reader.read_u32_leb()
        for _ in range(fields):
            _read_valtype(reader)
            reader.read_byte()  # mutability
        module.struct_fields[index] = fields
        module.types.append(FuncType([], []))
    elif form == 0x5E:  # array
        _read_valtype(reader)
        reader.read_byte()
        module.types.append(FuncType([], []))
    else:
        raise WasmError(f"unknown type form 0x{form:02x}")


def _parse_import_section(reader: Reader, module: Module) -> None:
    count = reader.read_u32_leb()
    for _ in range(count):
        mod = reader.read_name()
        name = reader.read_name()
        kind = reader.read_u32_leb()
        if kind == 0:
            type_index = reader.read_u32_leb()
            module.imports.append(Import(mod, name, kind, type_index))
        elif kind == 1:  # table: element ref type, then limits
            _read_valtype(reader)
            _read_limits(reader)
        elif kind == 2:
            minimum = _read_limits(reader)
            if module.memory_min is None:
                module.memory_min = minimum
        elif kind == 3:  # global: value type, then mutability
            _read_valtype(reader)
            reader.read_byte()
        elif kind == 4:  # tag (exceptions proposal)
            reader.read_byte()  # attribute
            type_index = reader.read_u32_leb()
            module.imports.append(Import(mod, name, kind, type_index))
            module.tags.append(type_index)
        else:
            raise WasmError(f"unknown import kind {kind}")
def _parse_function_section(reader: Reader, module: Module) -> None:
    count = reader.read_u32_leb()
    for _ in range(count):
        module.func_type_indices.append(reader.read_u32_leb())


def _parse_memory_section(reader: Reader, module: Module) -> None:
    count = reader.read_u32_leb()
    for _ in range(count):
        minimum = _read_limits(reader)
        if module.memory_min is None:
            module.memory_min = minimum


def _parse_global_section(reader: Reader, module: Module) -> None:
    count = reader.read_u32_leb()
    module.globals_count += count
    for _ in range(count):
        _read_valtype(reader)
        reader.read_byte()  # mutability
        _skip_init_expr(reader)


def _skip_init_expr(reader: Reader) -> None:
    while True:
        opcode = reader.read_byte()
        if opcode == 0x0B:  # end
            return
        if opcode == 0x41:  # i32.const
            reader.read_i32_leb()
        elif opcode == 0x42:  # i64.const
            reader.read_i64_leb()
        elif opcode == 0x43:  # f32.const
            reader.read_bytes(4)
        elif opcode == 0x44:  # f64.const
            reader.read_bytes(8)
        elif opcode in (0x23, 0xD2):  # global.get / ref.func
            reader.read_u32_leb()
        elif opcode == 0xD0:  # ref.null
            _read_heap_type(reader)
        elif opcode == 0xFD:  # v128.const
            if reader.read_u32_leb() == 12:
                reader.read_bytes(16)
            else:
                raise WasmError("unsupported SIMD init expr")
        elif opcode == 0xFB:  # GC init exprs
            sub = reader.read_u32_leb()
            if sub in (0, 1, 6, 7):  # struct/array new(_default)
                reader.read_u32_leb()
            elif sub == 8:  # array.new_fixed
                reader.read_u32_leb()
                reader.read_u32_leb()
            elif sub in (26, 27, 28):  # convert / ref.i31
                pass
            else:
                raise WasmError(f"unsupported GC init expr opcode {sub}")
        else:
            raise WasmError(f"unsupported init expr opcode 0x{opcode:02x}")


def _parse_export_section(reader: Reader, module: Module) -> None:
    count = reader.read_u32_leb()
    for _ in range(count):
        name = reader.read_name()
        kind = reader.read_u32_leb()
        index = reader.read_u32_leb()
        module.exports.append(Export(name, kind, index))
def _parse_code_section(reader: Reader, module: Module) -> None:
    count = reader.read_u32_leb()
    for _ in range(count):
        body_size = reader.read_u32_leb()
        body_start = reader.pos
        body_end = body_start + body_size
        body_reader = Reader(reader._data, body_start)
        local_count = body_reader.read_u32_leb()
        locals: List[str] = []
        for _ in range(local_count):
            repeat = body_reader.read_u32_leb()
            value_type = _read_valtype(body_reader)
            locals.extend([value_type] * repeat)
        code = body_reader.read_bytes(body_end - body_reader.pos)
        module.bodies.append(FunctionBody(locals, code))
        reader.pos = body_end


def _parse_name_section(reader: Reader, module: Module) -> None:
    section_name = reader.read_name()
    if section_name != "name":
        reader.pos = len(reader._data)
        return
    while not reader.eof:
        sub_id = reader.read_byte()
        size = reader.read_u32_leb()
        sub = reader.read_bytes(size)
        sub_reader = Reader(sub)
        if sub_id == 1:
            count = sub_reader.read_u32_leb()
            for _ in range(count):
                index = sub_reader.read_u32_leb()
                nm = sub_reader.read_name()
                module.function_names[index] = nm
        # unknown subsections (module name, locals, ...) are skipped


def parse_module(data: bytes) -> Module:
    reader = Reader(data)
    magic = reader.read_bytes(4)
    if magic != b"\x00asm":
        raise WasmError(f"bad magic: {magic!r}")
    version = int.from_bytes(reader.read_bytes(4), "little")
    if version != 1:
        raise WasmError(f"unsupported wasm version: {version}")
    module = Module()
    while not reader.eof:
        section_id = reader.read_byte()
        size = reader.read_u32_leb()
        section_bytes = reader.read_bytes(size)
        section_reader = Reader(section_bytes)
        if section_id == 0:
            _parse_name_section(section_reader, module)
        elif section_id == 1:
            _parse_type_section(section_reader, module)
        elif section_id == 2:
            _parse_import_section(section_reader, module)
        elif section_id == 3:
            _parse_function_section(section_reader, module)
        elif section_id == 5:
            _parse_memory_section(section_reader, module)
        elif section_id == 6:
            _parse_global_section(section_reader, module)
        elif section_id == 7:
            _parse_export_section(section_reader, module)
        elif section_id == 10:
            _parse_code_section(section_reader, module)
        elif section_id == 11:
            _parse_data_section(section_reader, module)
        elif section_id == 13:
            for _ in range(section_reader.read_u32_leb()):
                section_reader.read_byte()  # attribute
                module.tags.append(section_reader.read_u32_leb())
        else:
            continue  # unknown section: skip
        if not section_reader.eof:
            raise WasmError(
                f"section {section_id} not fully consumed: "
                f"{len(section_bytes) - section_reader.pos} byte(s) remain"
            )
    return module


def _parse_data_section(reader: Reader, module: Module) -> None:
    count = reader.read_u32_leb()
    for _ in range(count):
        flag = reader.read_u32_leb()
        offset = None
        if flag == 0:
            offset = _read_offset_expr(reader)
        elif flag == 1:
            pass  # passive segment
        elif flag == 2:
            reader.read_u32_leb()  # memory index
            offset = _read_offset_expr(reader)
        else:
            raise WasmError(f"unknown data segment flag {flag}")
        size = reader.read_u32_leb()
        data = reader.read_bytes(size)
        if offset is not None:
            module.data_segments.append((offset, data))


def _read_offset_expr(reader: Reader):
    offset = None
    while True:
        opcode = reader.read_byte()
        if opcode == 0x0B:  # end
            return offset
        if opcode == 0x41:  # i32.const
            offset = reader.read_i32_leb()
        elif opcode == 0x42:  # i64.const (memory64)
            offset = reader.read_i64_leb()
        elif opcode == 0x23:  # global.get
            reader.read_u32_leb()
            offset = None
        else:
            raise WasmError(f"unsupported offset expr opcode 0x{opcode:02x}")
