import struct
from typing import Dict, List

from .ssa_optimizer import SSAInstr

OPCODES: Dict[str, int] = {
    "NOP": 0x00,
    "LOAD_IMM": 0x01,
    "ADD": 0x02,
    "SUB": 0x03,
    "MUL": 0x04,
    "DIV": 0x05,
    "FMA": 0x06,
    "VEC_ALLOC": 0x10,
    "VEC_DOT": 0x11,
    "VEC_RELU": 0x12,
    "JMP_IF": 0x20,
    "HALT": 0xFF,
}

INSTR_STRUCT = struct.Struct("<BBBBQ")


class RegisterAllocatorAndEmitter:
    """Linear-scan virtual->physical register allocator + 12-byte ChronosISA binary emitter."""

    def emit(self, ir: List[SSAInstr]) -> bytes:
        reg_map: Dict[str, int] = {}
        next_reg = 0

        def alloc_reg(ssa_id: str) -> int:
            nonlocal next_reg
            if ssa_id not in reg_map:
                reg_map[ssa_id] = next_reg & 63
                next_reg += 1
            return reg_map[ssa_id]

        chunks: List[bytes] = []
        consts: Dict[str, float] = {}

        for ins in ir:
            if ins.op == "CONST":
                val = float(ins.args[0])
                consts[ins.ssa_id] = val
                dst = alloc_reg(ins.ssa_id)
                imm_u64 = struct.unpack("<Q", struct.pack("<d", val))[0]
                chunks.append(INSTR_STRUCT.pack(OPCODES["LOAD_IMM"], dst, 0, 0, imm_u64))
            elif ins.op in {"ADD", "SUB", "MUL", "DIV"}:
                dst = alloc_reg(ins.ssa_id)
                s1 = alloc_reg(str(ins.args[0]))
                s2 = alloc_reg(str(ins.args[1]))
                chunks.append(INSTR_STRUCT.pack(OPCODES[ins.op], dst, s1, s2, 0))
            elif ins.op == "CALL_VEC_ALLOC":
                dst = alloc_reg(ins.ssa_id)
                arg_id = str(ins.args[0])
                vec_len = int(consts.get(arg_id, 16))
                chunks.append(INSTR_STRUCT.pack(OPCODES["VEC_ALLOC"], dst, 0, 0, vec_len))
            elif ins.op == "CALL_VEC_DOT":
                dst = alloc_reg(ins.ssa_id)
                s1 = alloc_reg(str(ins.args[0]))
                s2 = alloc_reg(str(ins.args[1]))
                chunks.append(INSTR_STRUCT.pack(OPCODES["VEC_DOT"], dst, s1, s2, 0))
            elif ins.op == "CALL_VEC_RELU":
                src = alloc_reg(str(ins.args[0]))
                reg_map[ins.ssa_id] = src
                chunks.append(INSTR_STRUCT.pack(OPCODES["VEC_RELU"], src, 0, 0, 0))
            elif ins.op == "RET":
                ret_reg = alloc_reg(str(ins.args[0]))
                chunks.append(INSTR_STRUCT.pack(OPCODES["HALT"], ret_reg, 0, 0, 0))
            else:
                raise ValueError(f"Unsupported SSA op: {ins.op}")

        return b"".join(chunks)
                            
