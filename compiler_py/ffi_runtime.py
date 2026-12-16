import ctypes
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .bytecode_emitter import RegisterAllocatorAndEmitter
from .pratt_parser import PrattParser, tokenize
from .ssa_optimizer import SSAOptimizer


class _CExecReport(ctypes.Structure):
    _fields_ = [
        ("result", ctypes.c_double),
        ("instructions_executed", ctypes.c_uint64),
        ("arena_bytes_used", ctypes.c_uint64),
        ("elapsed_us", ctypes.c_double),
        ("status", ctypes.c_int),
    ]


@dataclass(frozen=True)
class ExecutionReport:
    result: float
    instructions_executed: int
    arena_bytes_used: int
    elapsed_us: float
    status: int
    ssa_ir_count: int
    bytecode_bytes: int


class ChronosRuntime:
    """End-to-end Polyglot Compiler + C++20 RegisterVM FFI Runtime."""

    def __init__(self, lib_path: Optional[str] = None, arena_bytes: int = 1 << 20):
        resolved = (
            Path(lib_path)
            if lib_path
            else Path(__file__).resolve().parents[1] / "build" / "libchronos_vm.so"
        )
        if not resolved.exists():
            raise FileNotFoundError(f"Missing C++20 VM library: {resolved}. Run `make` first.")
        self._lib = ctypes.CDLL(str(resolved))
        self._lib.chronos_vm_create.argtypes = [ctypes.c_size_t]
        self._lib.chronos_vm_create.restype = ctypes.c_void_p
        self._lib.chronos_vm_destroy.argtypes = [ctypes.c_void_p]
        self._lib.chronos_vm_destroy.restype = None
        self._lib.chronos_vm_execute.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_uint8),
            ctypes.c_size_t,
        ]
        self._lib.chronos_vm_execute.restype = _CExecReport
        self._vm = self._lib.chronos_vm_create(arena_bytes)

    def compile_and_run(self, source: str, dump_path: Optional[str] = None) -> ExecutionReport:
        ast = PrattParser(tokenize(source)).parse_program()
        ssa_ir = SSAOptimizer().optimize(ast)
        bytecode = RegisterAllocatorAndEmitter().emit(ssa_ir)

        if dump_path:
            Path(dump_path).write_bytes(bytecode)

        buf = (ctypes.c_uint8 * len(bytecode)).from_buffer_copy(bytecode)
        raw = self._lib.chronos_vm_execute(self._vm, buf, len(bytecode))
        return ExecutionReport(
            result=float(raw.result),
            instructions_executed=int(raw.instructions_executed),
            arena_bytes_used=int(raw.arena_bytes_used),
            elapsed_us=float(raw.elapsed_us),
            status=int(raw.status),
            ssa_ir_count=len(ssa_ir),
            bytecode_bytes=len(bytecode),
        )

    def close(self) -> None:
        if getattr(self, "_vm", None):
            self._lib.chronos_vm_destroy(self._vm)
            self._vm = None

    def __del__(self) -> None:
        self.close()
      
