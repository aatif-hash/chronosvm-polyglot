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
class AssignStmt:
    name: str
    expr: "Expr"


@dataclass(frozen=True)
class IfStmt:
    cond: "Expr"
    then_body: Tuple["Stmt", ...]
    else_body: Tuple["Stmt", ...]


@dataclass(frozen=True)
class WhileStmt:
    cond: "Expr"
    body: Tuple["Stmt", ...]


@dataclass(frozen=True)
class ReturnStmt:
    expr: "Expr"


Expr = Union[NumberLit, VarRef, BinaryOp, CallExpr]
Stmt = Union[LetStmt, AssignStmt, IfStmt, WhileStmt, ReturnStmt]

PRECEDENCE: Dict[str, int] = {
    "==": 5,
    "<": 5,
    ">": 5,
    "+": 10,
    "-": 10,
    "*": 20,
    "/": 20,
}

KEYWORDS = {"let", "return", "if", "else", "while"}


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
        elif source.startswith("==", i):
            tokens.append(Token("==", "=="))
            i += 2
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
            kind = word.upper() if word in KEYWORDS else "IDENT"
            tokens.append(Token(kind, word))
            i = j
        elif ch in "+-*/=<>(),;{}":
            tokens.append(Token(ch, ch))
            i += 1
        else:
            raise SyntaxError(f"Unexpected character: {ch!r}")
    tokens.append(Token("EOF", ""))
    return tokens


class PrattParser:
    """Top-down operator-precedence (Pratt) parser supporting control flow for ChronosDSL."""

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0

    def peek(self, offset: int = 0) -> Token:
        idx = min(self.pos + offset, len(self.tokens) - 1)
        return self.tokens[idx]

    def consume(self, expected: str = "") -> Token:
        tok = self.tokens[self.pos]
        if expected and tok.kind != expected:
            raise SyntaxError(f"Expected {expected}, got {tok.kind} ({tok.value!r})")
        self.pos += 1
        return tok

    def parse_block(self) -> Tuple[Stmt, ...]:
        self.consume("{")
        stmts: List[Stmt] = []
        while self.peek().kind != "}":
            stmts.append(self.parse_stmt())
        self.consume("}")
        return tuple(stmts)

    def parse_stmt(self) -> Stmt:
        tok = self.peek()
        if tok.kind == "LET":
            self.consume("LET")
            ident = self.consume("IDENT").value
            self.consume("=")
            expr = self.parse_expr(0)
            if self.peek().kind == ";":
                self.consume(";")
            return LetStmt(ident, expr)
        if tok.kind == "IDENT" and self.peek(1).kind == "=":
            ident = self.consume("IDENT").value
            self.consume("=")
            expr = self.parse_expr(0)
            if self.peek().kind == ";":
                self.consume(";")
            return AssignStmt(ident, expr)
        if tok.kind == "IF":
            self.consume("IF")
            cond = self.parse_expr(0)
            then_body = self.parse_block()
            else_body: Tuple[Stmt, ...] = ()
            if self.peek().kind == "ELSE":
                self.consume("ELSE")
                else_body = self.parse_block()
            return IfStmt(cond, then_body, else_body)
        if tok.kind == "WHILE":
            self.consume("WHILE")
            cond = self.parse_expr(0)
            body = self.parse_block()
            return WhileStmt(cond, body)
        if tok.kind == "RETURN":
            self.consume("RETURN")
            expr = self.parse_expr(0)
            if self.peek().kind == ";":
                self.consume(";")
            return ReturnStmt(expr)
        raise SyntaxError(f"Unexpected statement token: {tok}")

    def parse_program(self) -> List[Stmt]:
        stmts: List[Stmt] = []
        while self.peek().kind != "EOF":
            stmts.append(self.parse_stmt())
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
    
