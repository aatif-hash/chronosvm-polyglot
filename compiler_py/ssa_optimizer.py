from dataclasses import dataclass
from typing import Dict, List, Set, Tuple

from .pratt_parser import BinaryOp, CallExpr, Expr, LetStmt, NumberLit, ReturnStmt, Stmt, VarRef


@dataclass(frozen=True)
class SSAInstr:
    ssa_id: str
    op: str
    args: Tuple[object, ...]


class SSAOptimizer:
    """Lowers AST -> SSA IR, then runs Constant Folding + Dead Code Elimination."""

    def __init__(self) -> None:
        self._counter = 0

    def _fresh(self) -> str:
        name = f"%v{self._counter}"
        self._counter += 1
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
                op_map = {"+": "ADD", "-": "SUB", "*": "MUL", "/": "DIV"}
                ir.append(SSAInstr(v, op_map[expr.op], (l, r)))
                return v
            if isinstance(expr, CallExpr):
                arg_ids = tuple(lower_expr(a) for a in expr.args)
                v = self._fresh()
                ir.append(SSAInstr(v, f"CALL_{expr.callee.upper()}", arg_ids))
                return v
            raise TypeError(f"Unsupported expr: {expr}")

        for s in stmts:
            if isinstance(s, LetStmt):
                env[s.name] = lower_expr(s.expr)
            elif isinstance(s, ReturnStmt):
                ret_id = lower_expr(s.expr)
                ir.append(SSAInstr("%ret", "RET", (ret_id,)))
        return ir

    def constant_fold(self, ir: List[SSAInstr]) -> List[SSAInstr]:
        consts: Dict[str, float] = {}
        folded: List[SSAInstr] = []

        for ins in ir:
            if ins.op == "CONST":
                val = float(ins.args[0])
                consts[ins.ssa_id] = val
                folded.append(ins)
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
          
