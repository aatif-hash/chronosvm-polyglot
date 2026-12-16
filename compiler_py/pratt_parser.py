from dataclasses import dataclass
from typing import Dict, List, Tuple, Union


@dataclass(frozen=True)
class Token:
    kind: str
    value: str


@dataclass(frozen=True)
class NumberLit:
    value: float


@dataclass(frozen=True)
class VarRef:
    name: str


@dataclass(frozen=True)
class BinaryOp:
    op: str
    left: "Expr"
    right: "Expr"


@dataclass(frozen=True)
class CallExpr:
    callee: str
    args: Tuple["Expr", ...]


@dataclass(frozen=True)
class LetStmt:
    name: str
    expr: "Expr"


@dataclass(frozen=True)
class ReturnStmt:
    expr: "Expr"


Expr = Union[NumberLit, VarRef, BinaryOp, CallExpr]
Stmt = Union[LetStmt, ReturnStmt]

PRECEDENCE: Dict[str, int] = {
    "+": 10,
    "-": 10,
    "*": 20,
    "/": 20,
}


def tokenize(source: str) -> List[Token]:
    tokens: List[Token] = []
    i = 0
    n = len(source)
    while i < n:
        ch = source[i]
        if ch.isspace():
            i += 1
        elif ch == "#":
            while i < n and source[i] != "\n":
                i += 1
        elif ch.isdigit() or (ch == "." and i + 1 < n and source[i + 1].isdigit()):
            j = i
            while j < n and (source[j].isdigit() or source[j] == "."):
                j += 1
            tokens.append(Token("NUM", source[i:j]))
            i = j
        elif ch.isalpha() or ch == "_":
            j = i
            while j < n and (source[j].isalnum() or source[j] == "_"):
                j += 1
            word = source[i:j]
            kind = word.upper() if word in {"let", "return"} else "IDENT"
            tokens.append(Token(kind, word))
            i = j
        elif ch in "+-*/=(),;":
            tokens.append(Token(ch, ch))
            i += 1
        else:
            raise SyntaxError(f"Unexpected character: {ch!r}")
    tokens.append(Token("EOF", ""))
    return tokens


class PrattParser:
    """Top-down operator-precedence (Pratt) parser for ChronosDSL."""

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    def peek(self) -> Token:
        return self.tokens[self.pos]

    def consume(self, expected: str = "") -> Token:
        tok = self.tokens[self.pos]
        if expected and tok.kind != expected:
            raise SyntaxError(f"Expected {expected}, got {tok.kind} ({tok.value!r})")
        self.pos += 1
        return tok

    def parse_program(self) -> List[Stmt]:
        stmts: List[Stmt] = []
        while self.peek().kind != "EOF":
            if self.peek().kind == "LET":
                self.consume("LET")
                ident = self.consume("IDENT").value
                self.consume("=")
                expr = self.parse_expr(0)
                if self.peek().kind == ";":
                    self.consume(";")
                stmts.append(LetStmt(ident, expr))
            elif self.peek().kind == "RETURN":
                self.consume("RETURN")
                expr = self.parse_expr(0)
                if self.peek().kind == ";":
                    self.consume(";")
                stmts.append(ReturnStmt(expr))
            else:
                raise SyntaxError(f"Unexpected statement token: {self.peek()}")
        return stmts

    def parse_expr(self, min_bp: int) -> Expr:
        tok = self.consume()
        if tok.kind == "NUM":
            left: Expr = NumberLit(float(tok.value))
        elif tok.kind == "IDENT":
            if self.peek().kind == "(":
                self.consume("(")
                args: List[Expr] = []
                if self.peek().kind != ")":
                    args.append(self.parse_expr(0))
                    while self.peek().kind == ",":
                        self.consume(",")
                        args.append(self.parse_expr(0))
                self.consume(")")
                left = CallExpr(tok.value, tuple(args))
            else:
                left = VarRef(tok.value)
        elif tok.kind == "(":
            left = self.parse_expr(0)
            self.consume(")")
        elif tok.kind == "-":
            rhs = self.parse_expr(30)
            left = BinaryOp("-", NumberLit(0.0), rhs)
        else:
            raise SyntaxError(f"Unexpected expression token: {tok}")

        while True:
            op_tok = self.peek()
            bp = PRECEDENCE.get(op_tok.kind, -1)
            if bp <= min_bp:
                break
            self.consume()
            right = self.parse_expr(bp)
            left = BinaryOp(op_tok.kind, left, right)
        return left
          
