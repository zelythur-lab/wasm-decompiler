from __future__ import annotations

import re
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
    # Readability: `x - 48 & 255` is correct C but easy to misread;
    # parenthesize arithmetic/comparison children of bitwise operators.
    if 8 <= parent_prec <= 10 and 4 <= prec < parent_prec:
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


_BLOCKTYPE_RESULTS = {
    -1: "i32", -2: "i64", -3: "f32", -4: "f64", -5: "v128",
    -12: "nullexnref", -13: "nullfuncref", -14: "nullexternref",
    -15: "nullref", -16: "funcref", -17: "externref", -18: "anyref",
    -19: "eqref", -20: "i31ref", -21: "structref", -22: "arrayref",
    -23: "exnref", -24: "stringref",
}


class _Frame:
    def __init__(self, kind, label, result_type, base, result_count=1):
        self.kind = kind
        self.label = label
        self.result_type = result_type
        self.result_count = result_count if result_type else 0
        self.result_var = f"r{label[1:]}" if result_type else None
        self.base = base
        self.dead = False
        self.dead_depth = 0
        self.dead_levels = 0
        # True when control can reach just past this frame's `end`
        # without falling through its body: a branch targeting the
        # frame, an `if` condition being false, a try body completing
        # before its catch, and so on. A terminator (return/throw/...)
        # inside the frame only makes the code after `end` dead when
        # no such alternate exit exists.
        self.exit_reachable = kind == "if"
        self.dead_cleared = False
        # Values carried into an `if` as block params: the else
        # branch receives the same values the then branch did.
        self.param_texts = []


def decompile_function(module: Module, func_index: int, body) -> List[str]:
    func_types = _func_types(module)
    type_index = func_types[func_index]
    param_count = _param_count(module, type_index)
    num_results = _num_results(module, type_index)

    code = body.code if hasattr(body, "code") else body
    instructions = decode(code)
    stack = _Stack()
    lines: List[str] = []
    # The function body is an implicit outermost block: a branch to
    # its depth is a return. It sits at the bottom of the frame
    # stack and is never emitted as braces.
    result_types = module.types[type_index].results
    frames: List[_Frame] = [_Frame(
        "func", "Lfunc", result_types[0] if result_types else None,
        0, num_results)]
    counter = 0

    def emit(text: str, dedent: int = 0) -> None:
        lines.append("  " * max(0, len(frames) - 1 - dedent) + text)

    def return_text(vals) -> str:
        if not vals:
            return "return;"
        if len(vals) == 1:
            return f"return {_paren(vals[0][0], vals[0][1], 11)};"
        return ("return ("
                + ", ".join(_paren(t, p, 11) for t, p in vals) + ");")

    def peek_results():
        if not num_results:
            return []
        return list(stack.items[-num_results:])

    def result_type_of(blocktype):
        if isinstance(blocktype, str):
            return blocktype
        if blocktype == -64:
            return None
        if blocktype in _BLOCKTYPE_RESULTS:
            return _BLOCKTYPE_RESULTS[blocktype]
        if blocktype >= 0:
            results = module.types[blocktype].results
            return results[0] if results else None
        return None

    def branch_target(depth: int, name: str) -> _Frame:
        if depth >= len(frames):
            raise WasmError(f"branch depth {depth} out of range at {name}")
        return frames[-1 - depth]

    def mark_exit(target: _Frame) -> None:
        # Branching to a loop is `continue`, not an exit; branching
        # to any other frame lands just past its `end`.
        if target.kind != "loop":
            target.exit_reachable = True

    def terminate() -> bool:
        """Mark the rest of the current frame dead (return/throw/...)."""
        frames[-1].dead = True
        frames[-1].dead_depth = 0
        frames[-1].dead_levels = 999
        return True

    for i, ins in enumerate(instructions):
        name = ins.name
        ops = ins.operands
        parts = name.split(".")
        base = parts[-1] if parts else name

        # Dead code after br/return: skip until matching else/end.
        if frames and frames[-1].dead:
            if name in ("block", "loop", "if", "try", "try_table"):
                frames[-1].dead_depth += 1
                continue
            if name == "else" and frames[-1].dead_depth == 0:
                frames[-1].dead = False
                frames[-1].dead_levels = 0
                # The then-branch terminated, so reaching past `end`
                # now depends on the else-branch falling through.
                frames[-1].exit_reachable = False
                del stack.items[frames[-1].base:]
                stack.items.extend(frames[-1].param_texts)
                emit("} else {", dedent=1)
                continue
            if name in ("catch", "catch_all") and frames[-1].dead_depth == 0:
                frames[-1].dead = False
                frames[-1].dead_levels = 0
                frames[-1].dead_cleared = True
                del stack.items[frames[-1].base:]
                # fall through to normal catch handling
            elif name == "end":
                if frames[-1].dead_depth > 0:
                    frames[-1].dead_depth -= 1
                    continue
                if frames[-1].kind == "func":
                    break  # function end while dead
                frames[-1].dead = False
                frames[-1].dead_cleared = True
                # fall through to normal end handling
            else:
                continue

        if name in ("block", "loop", "if", "try", "try_table"):
            cond = None
            if name == "if":
                ctext, cprec = stack.pop(name)
                cond = _paren(ctext, cprec, 11)
            rtype = result_type_of(ops[0])
            rcount = 1
            bparams = 0
            if isinstance(ops[0], int) and ops[0] >= 0:
                rcount = len(module.types[ops[0]].results)
                bparams = len(module.types[ops[0]].params)
            frame = _Frame(name, f"L{counter}", rtype,
                           max(0, len(stack.items) - bparams), rcount)
            frame.param_texts = list(
                stack.items[frame.base:frame.base + bparams])
            counter += 1
            if rtype:
                emit(f"{rtype} {frame.result_var};")
            frames.append(frame)
            if name == "try_table" and len(ops) > 1 and ops[1]:
                # Catch clause labels count enclosing frames only;
                # the try_table itself is not depth 0 for its clauses.
                for _kind, _tag, label in ops[1]:
                    if label + 1 < len(frames):
                        mark_exit(frames[-2 - label])
            if name in ("try", "try_table"):
                extra = ""
                if name == "try_table" and len(ops) > 1 and ops[1]:
                    def clause_text(clause):
                        _kind, tag, label = clause
                        target = frames[-2 - label].label \
                            if label + 1 < len(frames) else f"L{label}"
                        return f"tag{tag}->{target}" if tag is not None \
                            else f"all->{target}"
                    extra = " /* catch: " + ", ".join(
                        clause_text(c) for c in ops[1]) + " */"
                emit(f"{frame.label}: try {{{extra}", dedent=1)
            elif name == "block":
                emit(f"{frame.label}: {{", dedent=1)
            elif name == "loop":
                emit(f"{frame.label}: while (true) {{", dedent=1)
            else:
                emit(f"if ({cond}) {{", dedent=1)
            continue

        if name in ("catch", "catch_all"):
            if not frames or frames[-1].kind != "try":
                raise WasmError(f"{name} without try")
            frame = frames[-1]
            if not frame.dead_cleared:
                # Reaching catch alive means the try body (or previous
                # catch) can fall through to past `end`.
                frame.exit_reachable = True
            frame.dead_cleared = False
            if frame.result_var and len(stack.items) > frame.base:
                text, _ = stack.pop(name)
                emit(f"{frame.result_var} = {text};")
            del stack.items[frame.base:]
            label = f"tag{ops[0]}" if name == "catch" else "all"
            emit(f"}} catch ({label}) {{", dedent=1)
            if name == "catch" and ops[0] < len(module.tags):
                count = len(module.types[module.tags[ops[0]]].params)
            else:
                count = 1
            for _ in range(max(count, 1)):
                stack.push("exn", 1)
            continue

        if name == "rethrow":
            emit(f"rethrow {ops[0]};")
            if not terminate():
                break
            continue

        if name == "else":
            if not frames or frames[-1].kind != "if":
                raise WasmError("else without if")
            frame = frames[-1]
            # The then-branch fell through, so past `end` is reachable
            # even if the else-branch terminates.
            frame.exit_reachable = True
            if frame.result_var and len(stack.items) > frame.base:
                text, _ = stack.pop(name)
                emit(f"{frame.result_var} = {text};")
            del stack.items[frame.base:]
            stack.items.extend(frame.param_texts)
            emit("} else {", dedent=1)
            continue

        if name == "end":
            if len(frames) == 1:
                break  # function end
            frame = frames[-1]
            was_dead = frame.dead or frame.dead_cleared
            if not was_dead and frame.result_var \
                    and len(stack.items) > frame.base:
                vals = [stack.pop(name) for _ in
                        range(min(frame.result_count,
                                  len(stack.items) - frame.base))]
                vals.reverse()
                if len(vals) == 1:
                    emit(f"{frame.result_var} = {vals[0][0]};")
                else:
                    emit(f"{frame.result_var} = "
                         f"({', '.join(v[0] for v in vals)});")
            del stack.items[frame.base:]
            frames.pop()
            emit("}")
            if frame.result_var:
                if frame.result_count == 1:
                    stack.push(frame.result_var, 1)
                else:
                    for r in range(frame.result_count):
                        stack.push(f"{frame.result_var}[{r}]", 1)
            if was_dead and not frame.exit_reachable \
                    and frame.dead_levels > 0 and frames:
                # No alternate exit from this frame, so the dead
                # region continues into the parent frame. dead_levels
                # counts how many more frame ends it spans: a branch
                # to depth d sets it to d, terminators set it huge
                # and only an exit_reachable frame stops it.
                frames[-1].dead = True
                frames[-1].dead_depth = 0
                frames[-1].dead_levels = frame.dead_levels - 1
            continue

        if name == "br":
            target = branch_target(ops[0], name)
            mark_exit(target)
            if target.kind == "loop":
                emit(f"continue {target.label};")
            elif target.kind == "func":
                vals = [stack.pop(name) for _ in range(num_results)]
                vals.reverse()
                emit(return_text(vals))
            else:
                if target.result_var and stack.items:
                    vals = [stack.pop(name) for _ in
                            range(min(target.result_count, len(stack.items)))]
                    vals.reverse()
                    if len(vals) == 1:
                        emit(f"{target.result_var} = {vals[0][0]};")
                    else:
                        emit(f"{target.result_var} = "
                             f"({', '.join(v[0] for v in vals)});")
                emit(f"break {target.label};")
            if frames:
                frames[-1].dead = True
                frames[-1].dead_depth = 0
                frames[-1].dead_levels = ops[0]
            continue

        if name == "br_if":
            target = branch_target(ops[0], name)
            mark_exit(target)
            ctext, cprec = stack.pop(name)
            cond = _paren(ctext, cprec, 11)
            if target.kind == "func":
                emit(f"if ({cond}) {return_text(peek_results())}")
                continue
            if target.kind != "loop" and target.result_var and stack.items:
                vals = [stack.pop(name) for _ in
                        range(min(target.result_count, len(stack.items)))]
                vals.reverse()
                if len(vals) == 1:
                    emit(f"{target.result_var} = {vals[0][0]};")
                    stack.push(target.result_var, 1)
                else:
                    emit(f"{target.result_var} = "
                         f"({', '.join(v[0] for v in vals)});")
                    for r in range(len(vals)):
                        stack.push(f"{target.result_var}[{r}]", 1)
            verb = "continue" if target.kind == "loop" else "break"
            emit(f"if ({cond}) {verb} {target.label};")
            continue

        if name == "br_table":
            targets, default = ops
            text, prec = stack.pop(name)
            emit(f"switch ({_paren(text, prec, 11)}) {{")
            for case, depth in enumerate(targets):
                target = branch_target(depth, name)
                mark_exit(target)
                if target.kind == "func":
                    emit(f"  case {case}: {return_text(peek_results())}")
                else:
                    verb = "continue" if target.kind == "loop" else "break"
                    emit(f"  case {case}: {verb} {target.label};")
            target = branch_target(default, name)
            mark_exit(target)
            if target.kind == "func":
                emit(f"  default: {return_text(peek_results())}")
            else:
                verb = "continue" if target.kind == "loop" else "break"
                emit(f"  default: {verb} {target.label};")
            emit("}")
            if frames:
                frames[-1].dead = True
                frames[-1].dead_depth = 0
                frames[-1].dead_levels = min((*targets, default))
            continue

        if name == "nop":
            continue

        if name == "unreachable":
            emit("unreachable();")
            if not terminate():
                break
            continue

        if name == "local.get":
            stack.push(_var_name(ops[0], param_count), 1)
            continue

        if name == "local.set":
            text, _ = stack.pop(name)
            emit(f"{_var_name(ops[0], param_count)} = {text};")
            continue

        if name == "local.tee":
            text, prec = stack.pop(name)
            var = _var_name(ops[0], param_count)
            stack.push(f"{var} = {text}", 12)
            continue

        if name == "global.get":
            stack.push(f"g{ops[0]}", 1)
            continue

        if name == "global.set":
            text, _ = stack.pop(name)
            emit(f"g{ops[0]} = {text};")
            continue

        if name in ("i32.const", "i64.const"):
            text = str(ops[0])
            if name == "i32.const":
                found = _string_at(module, ops[0])
                if found:
                    text = f'{ops[0]} /* "{found}" */'
            stack.push(text, 1)
            continue

        if name in ("f32.const", "f64.const"):
            stack.push(repr(ops[0]), 1)
            continue

        if name.startswith("simd.op"):
            # Unknown SIMD opcode: most are binary; keep the stack balanced
            # instead of clearing it and cascading into underflow.
            rtext, rprec = stack.pop(name)
            ltext, lprec = stack.pop(name)
            stack.push(
                f"{name}({_paren(ltext, lprec, 1)}, {_paren(rtext, rprec, 1)})",
                1,
            )
            continue

        if "relaxed" in base:
            if base.startswith("relaxed_trunc"):
                arity = 1
            elif base.startswith(("relaxed_madd", "relaxed_nmadd",
                                  "relaxed_laneselect")) or \
                    base.endswith("_add_s"):
                arity = 3
            else:
                arity = 2
            args = [stack.pop(name) for _ in range(arity)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            stack.push(f"{name}({', '.join(atexts)})", 1)
            continue

        if name == "v128.bitselect":
            args = [stack.pop(name) for _ in range(3)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            stack.push(f"v128.bitselect({', '.join(atexts)})", 1)
            continue

        if (base in ("not", "any_true", "all_true", "bitmask", "popcnt",
                     "sqrt", "ceil", "floor", "trunc", "nearest")
                or base.startswith(("extend_", "extadd_", "trunc_sat_",
                                    "convert_"))) and (
                "x" in name.split(".")[0] or name.startswith("v128.")):
            text, prec = stack.pop(name)
            stack.push(f"{name}({_paren(text, prec, 1)})", 1)
            continue

        if (base in ("andnot", "pmin", "pmax", "min_s", "min_u", "max_s",
                     "max_u") or base.startswith("narrow_")) and (
                "x" in name.split(".")[0] or name.startswith("v128.")):
            rtext, rprec = stack.pop(name)
            ltext, lprec = stack.pop(name)
            stack.push(
                f"{name}({_paren(ltext, lprec, 1)}, {_paren(rtext, rprec, 1)})",
                1,
            )
            continue

        if base in _BINARY and ".atomic." not in name:
            op, prec = _BINARY[base]
            rtext, rprec = stack.pop(name)
            ltext, lprec = stack.pop(name)
            left = _paren(ltext, lprec, prec)
            if op == "+" and rtext.lstrip("-").isdigit() and rtext.startswith("-"):
                stack.push(f"{left} - {rtext[1:]}", prec)
                continue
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
            results = _num_results(module, ti)
            if results == 0:
                emit(f"{fname}({', '.join(atexts)});")
            elif results == 1:
                stack.push(f"{fname}({', '.join(atexts)})", 1)
            else:
                for r in range(results):
                    stack.push(f"{fname}({', '.join(atexts)})[{r}]", 1)
            continue

        if name == "call_indirect":
            ti = ops[0]
            count = _param_count(module, ti)
            itext, iprec = stack.pop(name)
            args = [stack.pop(name) for _ in range(count)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            call_text = (
                f"call_indirect({_paren(itext, iprec, 1)}"
                + (f", {', '.join(atexts)}" if atexts else "")
                + ")"
            )
            results = _num_results(module, ti)
            if results == 0:
                emit(f"{call_text};")
            elif results == 1:
                stack.push(call_text, 1)
            else:
                for r in range(results):
                    stack.push(f"{call_text}[{r}]", 1)
            continue

        if base.startswith("load") and base.endswith("_lane"):
            vtext, vprec = stack.pop(name)
            atext, aprec = stack.pop(name)
            stack.push(
                f"{name}({_paren(atext, aprec, 1)}, "
                f"{_paren(vtext, vprec, 1)}, {ops[2]})",
                1,
            )
            continue

        if base.startswith("store") and base.endswith("_lane"):
            vtext, vprec = stack.pop(name)
            atext, aprec = stack.pop(name)
            emit(
                f"{name}({_paren(atext, aprec, 1)}, "
                f"{_paren(vtext, vprec, 1)}, {ops[2]});"
            )
            continue

        if base in ("promote_low_f32x4", "demote_f64x2_zero"):
            text, prec = stack.pop(name)
            stack.push(f"{name}({_paren(text, prec, 1)})", 1)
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
                emit(f"*({ltype}*)({addr} + {offset}) = {val};")
            else:
                emit(f"*({ltype}*)({addr}) = {val};")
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
            emit(f"{text};")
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

        if name in ("call_ref", "return_call_ref"):
            ti = ops[0]
            count = _param_count(module, ti)
            ftext, fprec = stack.pop(name)
            args = [stack.pop(name) for _ in range(count)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            call_text = f"{_paren(ftext, fprec, 1)}({', '.join(atexts)})"
            if name == "return_call_ref":
                emit(f"return {call_text};")
                if not terminate():
                    break
            elif _num_results(module, ti) == 0:
                emit(f"{call_text};")
            elif _num_results(module, ti) == 1:
                stack.push(call_text, 1)
            else:
                for r in range(_num_results(module, ti)):
                    stack.push(f"{call_text}[{r}]", 1)
            continue

        if name in ("array.new_data", "array.new_elem"):
            ltext, lprec = stack.pop(name)
            otext, oprec = stack.pop(name)
            stack.push(
                f"{name}({_paren(otext, oprec, 1)}, {_paren(ltext, lprec, 1)})",
                1,
            )
            continue

        if name in ("return_call", "return_call_indirect"):
            if name == "return_call":
                fi = ops[0]
                ti = func_types[fi]
                count = _param_count(module, ti)
                fname = module.function_names.get(fi, f"func{fi}")
                args = [stack.pop(name) for _ in range(count)]
                args.reverse()
                atexts = [_paren(t, p, 1) for t, p in args]
                emit(f"return {fname}({', '.join(atexts)});")
            else:
                ti = ops[0]
                count = _param_count(module, ti)
                itext, iprec = stack.pop(name)
                args = [stack.pop(name) for _ in range(count)]
                args.reverse()
                atexts = [_paren(t, p, 1) for t, p in args]
                emit(f"return call_indirect({_paren(itext, iprec, 1)}"
                     + (f", {', '.join(atexts)}" if atexts else "") + ");")
            if not terminate():
                break
            continue

        if name == "return":
            # Pop exactly the function's result count. Values below
            # them are carried across enclosing blocks for later use
            # (e.g. a void function holding an argument under a block
            # it returns from); eating one here underflows later.
            vals = [stack.pop(name) for _ in range(num_results)]
            vals.reverse()
            if not vals:
                emit("return;")
            elif len(vals) == 1:
                emit(f"return {_paren(vals[0][0], vals[0][1], 11)};")
            else:
                emit("return ("
                     + ", ".join(_paren(t, p, 11) for t, p in vals) + ");")
            if not terminate():
                break
            continue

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

        if name == "v128.const":
            stack.push("v128_const(" + ", ".join(str(b) for b in ops[0]) + ")", 1)
            continue

        if base == "splat" or base.startswith("extract_lane") or name.endswith("_splat"):
            text, prec = stack.pop(name)
            suffix = f", {ops[0]}" if ops else ""
            stack.push(f"{name}({_paren(text, prec, 1)}{suffix})", 1)
            continue

        if base in ("replace_lane", "swizzle", "shuffle"):
            rtext, rprec = stack.pop(name)
            ltext, lprec = stack.pop(name)
            suffix = f", {ops[0]}" if ops else ""
            stack.push(
                f"{name}({_paren(ltext, lprec, 1)}, {_paren(rtext, rprec, 1)}{suffix})",
                1,
            )
            continue

        if name == "struct.new":
            count = module.struct_fields.get(ops[0], 0)
            args = [stack.pop(name) for _ in range(count)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            stack.push(f"struct{ops[0]}({', '.join(atexts)})", 1)
            continue

        if name in ("struct.get", "struct.get_s", "struct.get_u"):
            text, prec = stack.pop(name)
            stack.push(f"{_paren(text, prec, 1)}.field{ops[1]}", 1)
            continue

        if name == "struct.set":
            vtext, vprec = stack.pop(name)
            otext, oprec = stack.pop(name)
            emit(f"{_paren(otext, oprec, 1)}.field{ops[1]} = {_paren(vtext, vprec, 12)};")
            continue

        if name in ("array.new", "array.new_default", "array.get",
                    "array.get_s", "array.get_u", "array.len",
                    "ref.test", "ref.cast", "ref.i31",
                    "i31.get_s", "i31.get_u"):
            arity = 2 if name in ("array.new", "array.get", "array.get_s",
                                   "array.get_u") else 1
            args = [stack.pop(name) for _ in range(arity)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            stack.push(f"{name}({', '.join(atexts)})", 1)
            continue

        if name == "ref.null":
            stack.push("null", 1)
            continue

        if name == "ref.func":
            stack.push(f"func{ops[0]}", 1)
            continue

        if name in ("any.convert_extern", "extern.convert_any",
                    "ref.as_non_null", "struct.new_default",
                    "array.new_default"):
            if name in ("struct.new_default", "array.new_default"):
                stack.push(f"{name}({ops[0]})", 1)
            else:
                text, prec = stack.pop(name)
                stack.push(f"{name}({_paren(text, prec, 1)})", 1)
            continue

        if name == "array.set":
            vtext, vprec = stack.pop(name)
            itext, iprec = stack.pop(name)
            atext, aprec = stack.pop(name)
            emit(f"{_paren(atext, aprec, 1)}[{_paren(itext, iprec, 11)}] = "
                 f"{_paren(vtext, vprec, 12)};")
            continue

        if name == "array.new_fixed":
            count = ops[1]
            args = [stack.pop(name) for _ in range(count)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            stack.push(f"array{ops[0]}({', '.join(atexts)})", 1)
            continue

        if name in ("array.copy", "array.fill", "array.init_data",
                    "array.init_elem"):
            arity = 5 if name == "array.copy" else 4
            args = [stack.pop(name) for _ in range(arity)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            emit(f"{name}({', '.join(atexts)});")
            continue

        if name in ("br_on_cast", "br_on_cast_fail"):
            # ops: flags, label, src heap type, dst heap type; the ref
            # stays on the stack on fallthrough either way.
            target = branch_target(ops[1], name)
            mark_exit(target)
            text = stack.top_text if stack.items else "?"
            cond = f"ref.test({text}, {ops[3]})"
            if name == "br_on_cast_fail":
                cond = f"!{cond}"
            if target.kind == "func":
                emit(f"if ({cond}) {return_text(peek_results())}")
            else:
                verb = "continue" if target.kind == "loop" else "break"
                emit(f"if ({cond}) {verb} {target.label};")
            continue

        if name == "ref.is_null":
            text, prec = stack.pop(name)
            stack.push(f"!{_paren(text, prec, 2)}", 2)
            continue

        if name == "ref.eq":
            rtext, rprec = stack.pop(name)
            ltext, lprec = stack.pop(name)
            stack.push(
                f"{_paren(ltext, lprec, 7)} == {_paren(rtext, rprec, 7)}", 7)
            continue

        if name in ("br_on_null", "br_on_non_null"):
            target = branch_target(ops[0], name)
            mark_exit(target)
            text = stack.top_text if stack.items else "?"
            if target.kind == "func":
                action = return_text(peek_results())
            else:
                verb = "continue" if target.kind == "loop" else "break"
                action = f"{verb} {target.label};"
            if name == "br_on_null":
                emit(f"if (!{text}) {action}")
            else:
                emit(f"if ({text}) {action}")
                if stack.items:
                    stack.pop(name)
            continue

        if name == "throw":
            count = 0
            if ops[0] < len(module.tags):
                count = len(module.types[module.tags[ops[0]]].params)
            args = [stack.pop(name) for _ in range(count)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            emit(f"throw tag{ops[0]}({', '.join(atexts)});")
            if not terminate():
                break
            continue

        if name == "throw_ref":
            text, prec = stack.pop(name)
            emit(f"throw {_paren(text, prec, 11)};")
            if not terminate():
                break
            continue

        if ".atomic.rmw" in name or name in (
            "memory.atomic.notify", "memory.atomic.wait32",
            "memory.atomic.wait64",
        ):
            arity = 3 if ("cmpxchg" in name or "wait" in name) else 2
            args = [stack.pop(name) for _ in range(arity)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            stack.push(f"{name}({', '.join(atexts)})", 1)
            continue

        if name == "atomic.fence":
            emit("atomic_fence();")
            continue

        if name in ("memory.fill", "memory.copy", "memory.init",
                    "table.fill", "table.copy", "table.init",
                    "data.drop", "elem.drop"):
            arity = 0 if name in ("data.drop", "elem.drop") else 3
            args = [stack.pop(name) for _ in range(arity)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            emit(f"{name}({', '.join(atexts)});")
            continue

        if name in ("table.get", "table.size"):
            if name == "table.get":
                text, prec = stack.pop(name)
                stack.push(f"table_get({_paren(text, prec, 1)})", 1)
            else:
                stack.push("table_size()", 1)
            continue

        if name in ("table.set", "table.grow"):
            arity = 2
            args = [stack.pop(name) for _ in range(arity)]
            args.reverse()
            atexts = [_paren(t, p, 1) for t, p in args]
            if name == "table.grow":
                stack.push(f"table_grow({', '.join(atexts)})", 1)
            else:
                emit(f"table_set({', '.join(atexts)});")
            continue

        emit(f"// unsupported: {name} {_fmt_ops(ops)}")
        del stack.items[frames[-1].base if frames else 0:]

    if stack.items and num_results > 0 and len(frames) == 1 \
            and not frames[0].dead:
        lines.append(return_text(peek_results()))

    return _eliminate_result_vars(_sugar_while(lines))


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


def _string_at(module: Module, addr: int):
    for offset, data in getattr(module, "data_segments", []):
        if offset <= addr < offset + len(data):
            chunk = data[addr - offset:]
            run = []
            for byte in chunk:
                if 32 <= byte <= 126:
                    run.append(chr(byte))
                else:
                    break
            if len(run) >= 3:
                return "".join(run).replace("\\", "\\\\").replace('"', '\\"')
            return None
    return None


_NEGATE = {">": "<=", "<": ">=", ">=": "<", "<=": ">", "==": "!=", "!=": "=="}


def _negate(cond: str) -> str:
    depth = 0
    i = 0
    while i < len(cond):
        ch = cond[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif depth == 0:
            for op in (">=", "<=", "==", "!=", ">", "<"):
                if cond.startswith(f" {op} ", i):
                    left = cond[:i]
                    right = cond[i + len(op) + 2:]
                    return f"{left} {_NEGATE[op]} {right}"
        i += 1
    if cond.startswith("!"):
        return cond[1:]
    return f"!({cond})"


_ASSIGN_RE = re.compile(r"^(\s*)(r\d+) = (.+);$")
_DECL_RE = re.compile(
    r"^\s*(?:i32|i64|f32|f64|v128|\w+ref|\(ref[^)]*\)) (r\d+);$")
_ATOM_RE = re.compile(
    r"^(?:[A-Za-z_][\w.]*(?:\(.*\))?(?:\[\d+\])?|-?\d[\w.]*|null)$")


def _eliminate_result_vars(lines: List[str]) -> List[str]:
    """Inline r<N> block-result variables that are assigned once,
    used once, and whose use follows the assignment with only
    closing braces in between (so evaluation order cannot change).
    Multi-exit and multi-value results keep their variable."""
    changed = True
    while changed:
        changed = False
        # Drop declarations of result vars nothing references.
        for index, line in enumerate(lines):
            match = _DECL_RE.match(line)
            if match and not any(
                    re.search(rf"\b{match.group(1)}\b", other)
                    for i, other in enumerate(lines) if i != index):
                del lines[index]
                changed = True
                break
        if changed:
            continue
        assigns = {}
        for index, line in enumerate(lines):
            match = _ASSIGN_RE.match(line)
            if match:
                assigns.setdefault(match.group(2), []).append(
                    (index, match.group(3)))
        for var, sites in assigns.items():
            if len(sites) != 1:
                continue
            assign_index, expr = sites[0]
            if expr.startswith("(") and ", " in expr:
                continue  # multi-value tuple result
            use_re = re.compile(rf"\b{var}\b")
            uses = [(i, len(use_re.findall(line)))
                    for i, line in enumerate(lines)
                    if i != assign_index and use_re.search(line)
                    and not _DECL_RE.match(line)]
            if sum(count for _i, count in uses) != 1:
                continue
            use_index = uses[0][0]
            if use_index < assign_index:
                continue
            between = lines[assign_index + 1:use_index]
            if any(line.strip() != "}"
                   and not re.match(r"^(?:break|continue) L\d+;$",
                                    line.strip())
                   for line in between):
                # A plain value (number, null, or a variable that is
                # not reassigned in between) can move across other
                # statements; anything with possible side effects
                # cannot.
                if not re.match(r"^(?:-?\d[\w.]*|null|[A-Za-z_]\w*)$",
                                expr):
                    continue
                if re.match(r"^[A-Za-z_]\w*$", expr) and any(
                        re.match(rf"^\s*{expr} = ", line)
                        for line in between):
                    continue
            replacement = expr if _ATOM_RE.match(expr) else f"({expr})"
            lines[use_index] = use_re.sub(replacement, lines[use_index],
                                          count=1)
            del lines[assign_index]
            lines = [line for line in lines
                     if not (_DECL_RE.match(line)
                             and _DECL_RE.match(line).group(1) == var)]
            changed = True
            break
    return lines


def _sugar_while(lines: List[str]) -> List[str]:
    import re

    changed = True
    while changed:
        changed = False
        for i in range(len(lines) - 3):
            m0 = re.match(r"^( *)(L\d+): \{$", lines[i])
            if not m0:
                continue
            indent, block_label = m0.group(1), m0.group(2)
            m1 = re.match(rf"^{indent}  (L\d+): while \(true\) \{{$", lines[i + 1])
            if not m1:
                continue
            loop_label = m1.group(1)
            m2 = re.match(
                rf"^{indent}    if \((.*)\) break {block_label};$", lines[i + 2]
            )
            if not m2:
                continue
            cond = m2.group(1)
            # find matching close: continue (optional), loop }, block }
            j = i + 3
            body = []
            ok = False
            while j < len(lines):
                if lines[j] == f"{indent}  }}":
                    ok = j + 1 < len(lines) and lines[j + 1] == f"{indent}}}"
                    break
                body.append(lines[j])
                j += 1
            if not ok:
                continue
            if body and body[-1] == f"{indent}    continue {loop_label};":
                body = body[:-1]
            if any(
                f"break {block_label}" in b or f"continue {loop_label}" in b
                for b in body
            ):
                continue
            dedented = [
                b[4:] if b.startswith(indent + "    ") else b for b in body
            ]
            new = [f"{indent}while ({_negate(cond)}) {{"] + [
                indent + "  " + b.lstrip() if b.strip() else b
                for b in dedented
            ] + [f"{indent}}}"]
            # fix nested indentation: body lines already relative
            new = [f"{indent}while ({_negate(cond)}) {{"]
            for b in body:
                new.append(b[2:] if b.startswith("  ") else b)
            new.append(f"{indent}}}")
            lines = lines[:i] + new + lines[j + 2:]
            changed = True
            break
    return lines
