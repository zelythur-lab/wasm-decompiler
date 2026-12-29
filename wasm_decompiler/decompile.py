from __future__ import annotations

from typing import List

from wasm_decompiler.disasm import decode
from wasm_decompiler.parser import FuncType, Import, Module, WasmError


_PARAM_NAMES = ["a", "b", "c", "d", "e", "f"]

# operator -> (symbol, precedence)
_BINARY: dict[str, tuple[str, int]] = {
    "add": ("+", 4),
    "sub": ("-", 4),
    "mul": ("*", 3),
    "div_s": ("/", 3),
    "div_u": ("/", 3),
    "div": ("/", 3),
    "rem_s": ("%", 3),
    "rem_u": ("%", 3),
    "and": ("&", 8),
    "or": ("|", 10),
    "xor": ("^", 9),
    "shl": ("<<", 5),
    "shr_s": (">>", 5),
    "shr_u": (">>", 5),
    "eq": ("==", 7),
    "ne": ("!=", 7),
    "lt_s": ("<", 6),
    "lt_u": ("<", 6),
    "lt": ("<", 6),
    "gt_s": (">", 6),
    "gt_u": (">", 6),
    "gt": (">", 6),
    "le_s": ("<=", 6),
    "le_u": ("<=", 6),
    "le": ("<=", 6),
    "ge_s": (">=", 6),
    "ge_u": (">=", 6),
    "ge": (">=", 6),
}

_FUNC_BINARY = {"rotl", "rotr", "min", "max", "copysign"}

_UNARY_BASES = {
    "eqz",
    "neg",
    "abs",
    "clz",
    "ctz",
    "popcnt",
    "ceil",
    "floor",
    "trunc",
    "nearest",
    "sqrt",
    "wrap_i64",
    "trunc_f32_s",
    "trunc_f32_u",
    "trunc_f64_s",
    "trunc_f64_u",
    "extend_i32_s",
    "extend_i32_u",
    "convert_i32_s",
    "convert_i32_u",
    "convert_i64_s",
    "convert_i64_u",
    "demote_f64",
    "promote_f32",
    "reinterpret_f32",
    "reinterpret_f64",
    "reinterpret_i32",
    "reinterpret_i64",
    "extend8_s",
    "extend16_s",
    "extend32_s",
}


def _func_types(module: Module) -> List[int]:
    types: List[int] = [imp.type_index for imp in module.imports if imp.kind == 0]
    types.extend(module.func_type_indices)
    return types


def _param_count(module: Module, type_index: int) -> int:
    return len(module.types[type_index].params)


def _num_results(module: Module, type_index: int) -> int:
    return len(module.types[type_index].results)


def _var_name(local_index: int, param_count: int) -> str:
    if local_index < param_count:
        if local_index < len(_PARAM_NAMES):
            return _PARAM_NAMES[local_index]
        return f"arg{local_index}"
    return f"v{local_index - param_count}"


def _paren(text: str, prec: int, parent_prec: int) -> str:
    if prec > parent_prec:
        return f"({text})"
    return text


def _load_type(name: str) -> str:
    body = name.split(".", 1)[1]
    rest = body[4:]  # strip "load"
    if not rest:
        return name.split(".")[0]
    if rest.startswith("8"):
        return "u8" if rest.endswith("_u") else "i8"
    if rest.startswith("16"):
        return "u16" if rest.endswith("_u") else "i16"
    if rest.startswith("32"):
        return "u32" if rest.endswith("_u") else "i32"
    return name.split(".")[0]


def _fmt_ops(ops: tuple) -> str:
    return " ".join(str(operand) for operand in ops)


class _Stack:
    def __init__(self) -> None:
        self.items: List[tuple[str, int]] = []

    def push(self, text: str, prec: int) -> None:
        self.items.append((text, prec))

    def pop(self, ins_name: str) -> tuple[str, int]:
        if not self.items:
            raise WasmError(f"stack underflow at {ins_name}")
        return self.items.pop()

    def clear(self) -> None:
        self.items.clear()

    @property
    def top_text(self) -> str:
        return self.items[-1][0]


def decompile_function(module: Module, func_index: int, body) -> List[str]:
    func_types = _func_types(module)
    type_index = func_types[func_index]
    param_count = _param_count(module, type_index)
    num_results = _num_results(module, type_index)

    code = body.code if hasattr(body, "code") else body
    instructions = decode(code)
    stack = _Stack()
    lines: List[str] = []

    for i, ins in enumerate(instructions):
        name = ins.name
        ops = ins.operands
        parts = name.split(".")
        base = parts[-1] if parts else name

        if name == "end":
            if i == len(instructions) - 1:
                break
            lines.append(f"// unsupported: {name} {_fmt_ops(ops)}")
            stack.clear()
            continue

        if name == "nop":
            continue

        if name == "unreachable":
            lines.append("unreachable();")
            continue

        if name == "local.get":
            stack.push(_var_name(ops[0], param_count), 1)
            continue

        if name == "local.set":
            text, _ = stack.pop(name)
            lines.append(f"{_var_name(ops[0], param_count)} = {text};")
            continue

        if name == "local.tee":
            text, prec = stack.pop(name)
            var = _var_name(ops[0], param_count)
            stack.push(f"({var} = {text})", 12)
            continue

        if name == "global.get":
            stack.push(f"g{ops[0]}", 1)
            continue

        if name == "global.set":
            text, _ = stack.pop(name)
            lines.append(f"g{ops[0]} = {text};")
            continue

        if name in ("i32.const", "i64.const"):
            stack.push(str(ops[0]), 1)
            continue

        if name in ("f32.const", "f64.const"):
            stack.push(repr(ops[0]), 1)
            continue

        if base in _BINARY:
            op, prec = _BINARY[base]
            rtext, rprec = stack.pop(name)
            ltext, lprec = stack.pop(name)
            left = _paren(ltext, lprec, prec)
            right = _paren(rtext, rprec, prec)
            stack.push(f"{left} {op} {right}", prec)
            continue

        if base in _FUNC_BINARY:
            rtext, rprec = stack.pop(name)
            ltext, lprec = stack.pop(name)
            stack.push(
                f"{base}({_paren(ltext, lprec, 1)}, {_paren(rtext, rprec, 1)})",
                1,
            )
            continue

        if name == "call":
            fi = ops[0]
            ti = func_types[fi]
            count = _param_count(module, ti)
            fname = module.function_names.get(fi, f"func{fi}")
            args: List[tuple[str, int]] = [stack.pop(name) for _ in range(count)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            stack.push(f"{fname}({', '.join(atexts)})", 1)
            continue

        if name == "call_indirect":
            ti = ops[0]
            count = _param_count(module, ti)
            args = [stack.pop(name) for _ in range(count)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            stack.push(f"call_indirect({', '.join(atexts)})", 1)
            continue

        if base == "load" or base.startswith("load"):
            offset = ops[1]
            addr_text, addr_prec = stack.pop(name)
            ltype = _load_type(name)
            addr = _paren(addr_text, addr_prec, 1)
            if offset:
                expr = f"*({ltype}*)({addr} + {offset})"
            else:
                expr = f"*({ltype}*)({addr})"
            stack.push(expr, 1)
            continue

        if base == "store" or base.startswith("store"):
            offset = ops[1]
            vtext, vprec = stack.pop(name)
            atext, aprec = stack.pop(name)
            ltype = _load_type(name)
            addr = _paren(atext, aprec, 1)
            val = _paren(vtext, vprec, 12)
            if offset:
                lines.append(f"*({ltype}*)({addr} + {offset}) = {val};")
            else:
                lines.append(f"*({ltype}*)({addr}) = {val};")
            continue

        if name == "memory.size":
            stack.push("memory_size()", 1)
            continue

        if name == "memory.grow":
            text, prec = stack.pop(name)
            stack.push(f"memory_grow({_paren(text, prec, 1)})", 1)
            continue

        if name == "drop":
            text, _ = stack.pop(name)
            lines.append(f"{text};")
            continue

        if name in ("select", "select_t"):
            ctext, cprec = stack.pop(name)
            v2text, v2prec = stack.pop(name)
            v1text, v1prec = stack.pop(name)
            cond = _paren(ctext, cprec, 11)
            v1 = _paren(v1text, v1prec, 11)
            v2 = _paren(v2text, v2prec, 11)
            stack.push(f"{cond} ? {v1} : {v2}", 11)
            continue

        if name == "return":
            if stack.items:
                text, _ = stack.pop(name)
                lines.append(f"return {text};")
            else:
                lines.append("return;")
            break

        if base == "eqz":
            text, prec = stack.pop(name)
            stack.push(f"!{_paren(text, prec, 2)}", 2)
            continue

        if base == "neg":
            text, prec = stack.pop(name)
            stack.push(f"-{_paren(text, prec, 2)}", 2)
            continue

        if base in _UNARY_BASES or base.startswith("trunc_sat"):
            text, prec = stack.pop(name)
            stack.push(f"{name}({_paren(text, prec, 1)})", 1)
            continue

        lines.append(f"// unsupported: {name} {_fmt_ops(ops)}")
        stack.clear()

    if stack.items and num_results > 0:
        lines.append(f"return {stack.top_text};")

    return lines


if __name__ == "__main__":
    from wasm_decompiler.parser import FunctionBody

    body = FunctionBody(
        locals=[],
        code=bytes([0x20, 0, 0x20, 1, 0x6A, 0x0B]),
    )
    module = Module(
        types=[FuncType(params=["i32", "i32"], results=["i32"])],
        func_type_indices=[0],
        bodies=[body],
        function_names={0: "add"},
    )
    for line in decompile_function(module, 0, body):
        print(line)
