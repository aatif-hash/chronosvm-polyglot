from dataclasses import dataclass
from typing import Dict, List, Set, Tuple

from .pratt_parser import (
    AssignStmt,
    BinaryOp,
    CallExpr,
    Expr,
    IfStmt,
    LetStmt,
    NumberLit,
    ReturnStmt,
    Stmt,
    VarRef,
    WhileStmt,
)


@dataclass(frozen=True)
class SSAInstr:
    ssa_id: str
    op: str
    args: Tuple[object, ...]


class SSAOptimizer:
    """Lowers AST (including CFG branches/loops) -> IR, with Constant Folding & DCE."""

    def __init__(self) -> None:
        self._counter = 0
        self._label_counter = 0

    def _fresh(self) -> str:
        name = f"%v{self._counter}"
        self._counter += 1
        return name

    def _fresh_label(self, prefix: str) -> str:
        name = f"L_{prefix}_{self._label_counter}"
        self._label_counter += 1
        return name

    def lower(self, stmts: List[Stmt]) -> List[SSAInstr]:
        env: Dict[str, str] = {}
        ir: List[SSAInstr] = []

        def lower_expr(expr: Expr) -> str:
            if isinstance(expr, NumberLit):
                v = self._fresh()
                ir.append(SSAInstr(v, "CONST", (expr.value,)))
                return v
            if isinstance(expr, VarRef):
                if expr.name not in env:
                    raise NameError(f"Undefined variable: {expr.name}")
                return env[expr.name]
            if isinstance(expr, BinaryOp):
                l = lower_expr(expr.left)
                r = lower_expr(expr.right)
                v = self._fresh()
                op_map = {
                    "+": "ADD",
                    "-": "SUB",
                    "*": "MUL",
                    "/": "DIV",
                    "<": "CMP_LT",
                    ">": "CMP_GT",
                    "==": "CMP_EQ",
                }
                ir.append(SSAInstr(v, op_map[expr.op], (l, r)))
                return v
            if isinstance(expr, CallExpr):
                arg_ids = tuple(lower_expr(a) for a in expr.args)
                v = self._fresh()
                ir.append(SSAInstr(v, f"CALL_{expr.callee.upper()}", arg_ids))
                return v
            raise TypeError(f"Unsupported expr: {expr}")

        def lower_stmt(s: Stmt) -> None:
            if isinstance(s, LetStmt):
                slot = f"%var_{s.name}"
                env[s.name] = slot
                val = lower_expr(s.expr)
                ir.append(SSAInstr(slot, "MOV", (val,)))
            elif isinstance(s, AssignStmt):
                if s.name not in env:
                    raise NameError(f"Undefined variable in assignment: {s.name}")
                val = lower_expr(s.expr)
                ir.append(SSAInstr(env[s.name], "MOV", (val,)))
            elif isinstance(s, IfStmt):
                l_else = self._fresh_label("else")
                l_end = self._fresh_label("endif")
                cond_id = lower_expr(s.cond)
                ir.append(SSAInstr("", "BR_FALSE", (cond_id, l_else)))
                for sub in s.then_body:
                    lower_stmt(sub)
                ir.append(SSAInstr("", "JMP", (l_end,)))
                ir.append(SSAInstr("", "LABEL", (l_else,)))
                for sub in s.else_body:
                    lower_stmt(sub)
                ir.append(SSAInstr("", "LABEL", (l_end,)))
            elif isinstance(s, WhileStmt):
                l_head = self._fresh_label("while_head")
                l_exit = self._fresh_label("while_exit")
                ir.append(SSAInstr("", "LABEL", (l_head,)))
                cond_id = lower_expr(s.cond)
                ir.append(SSAInstr("", "BR_FALSE", (cond_id, l_exit)))
                for sub in s.body:
                    lower_stmt(sub)
                ir.append(SSAInstr("", "JMP", (l_head,)))
                ir.append(SSAInstr("", "LABEL", (l_exit,)))
            elif isinstance(s, ReturnStmt):
                ret_id = lower_expr(s.expr)
                ir.append(SSAInstr("%ret", "RET", (ret_id,)))

        for st in stmts:
            lower_stmt(st)
        return ir

    def constant_fold(self, ir: List[SSAInstr]) -> List[SSAInstr]:
        has_cfg = any(ins.op in {"LABEL", "JMP", "BR_FALSE"} for ins in ir)
        if has_cfg:
            return ir

        consts: Dict[str, float] = {}
        folded: List[SSAInstr] = []

        for ins in ir:
            if ins.op == "CONST":
                val = float(ins.args[0])
                consts[ins.ssa_id] = val
                folded.append(ins)
            elif ins.op == "MOV" and str(ins.args[0]) in consts:
                val = consts[str(ins.args[0])]
                consts[ins.ssa_id] = val
                folded.append(SSAInstr(ins.ssa_id, "CONST", (val,)))
            elif ins.op in {"ADD", "SUB", "MUL", "DIV"}:
                a, b = str(ins.args[0]), str(ins.args[1])
                if a in consts and b in consts:
                    x, y = consts[a], consts[b]
                    res = (
                        x + y if ins.op == "ADD"
                        else x - y if ins.op == "SUB"
                        else x * y if ins.op == "MUL"
                        else (x / y if y != 0.0 else 0.0)
                    )
                    consts[ins.ssa_id] = res
                    folded.append(SSAInstr(ins.ssa_id, "CONST", (res,)))
                else:
                    folded.append(ins)
            else:
                folded.append(ins)
        return folded

    def dead_code_eliminate(self, ir: List[SSAInstr]) -> List[SSAInstr]:
        if any(ins.op in {"LABEL", "JMP", "BR_FALSE"} for ins in ir):
            return ir
        live: Set[str] = set()
        for ins in reversed(ir):
            if ins.op == "RET":
                live.add(str(ins.args[0]))
            elif ins.ssa_id in live:
                for arg in ins.args:
                    if isinstance(arg, str) and arg.startswith("%"):
                        live.add(arg)
        return [ins for ins in ir if ins.op == "RET" or ins.ssa_id in live]

    def optimize(self, stmts: List[Stmt]) -> List[SSAInstr]:
        ir = self.lower(stmts)
        ir = self.constant_fold(ir)
        ir = self.dead_code_eliminate(ir)
        return ir
    
