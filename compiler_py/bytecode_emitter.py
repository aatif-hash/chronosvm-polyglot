import struct
from typing import Dict, List, Tuple

from .ssa_optimizer import SSAInstr

OPCODES: Dict[str, int] = {
    "NOP": 0x00,
    "LOAD_IMM": 0x01,
    "ADD": 0x02,
    "SUB": 0x03,
    "MUL": 0x04,
    "DIV": 0x05,
    "FMA": 0x06,
    "CMP_LT": 0x07,
    "CMP_GT": 0x08,
    "CMP_EQ": 0x09,
    "VEC_ALLOC": 0x10,
    "VEC_DOT": 0x11,
    "VEC_RELU": 0x12,
    "JMP": 0x1F,
    "JMP_IF": 0x20,
    "JMP_IF_FALSE": 0x21,
    "HALT": 0xFF,
}

INSTR_STRUCT = struct.Struct("<BBBBQ")
ZERO_REG = 63


class RegisterAllocatorAndEmitter:
    """2-pass linear-scan register allocator + jump-patching ChronosISA binary emitter."""

    def emit(self, ir: List[SSAInstr]) -> bytes:
        reg_map: Dict[str, int] = {}
        next_reg = 0

        def alloc_reg(ssa_id: str) -> int:
            nonlocal next_reg
            if ssa_id not in reg_map:
                reg_map[ssa_id] = next_reg % 63
                next_reg += 1
            return reg_map[ssa_id]

        raw_ops: List[Tuple[int, int, int, int, int, str]] = []
        labels: Dict[str, int] = {}
        consts: Dict[str, float] = {}

        for ins in ir:
            if ins.op == "LABEL":
                labels[str(ins.args[0])] = len(raw_ops)
            elif ins.op == "CONST":
                val = float(ins.args[0])
                consts[ins.ssa_id] = val
                dst = alloc_reg(ins.ssa_id)
                imm_u64 = struct.unpack("<Q", struct.pack("<d", val))[0]
                raw_ops.append((OPCODES["LOAD_IMM"], dst, 0, 0, imm_u64, ""))
            elif ins.op == "MOV":
                dst = alloc_reg(ins.ssa_id)
                src = alloc_reg(str(ins.args[0]))
                raw_ops.append((OPCODES["ADD"], dst, src, ZERO_REG, 0, ""))
            elif ins.op in {"ADD", "SUB", "MUL", "DIV", "CMP_LT", "CMP_GT", "CMP_EQ"}:
                dst = alloc_reg(ins.ssa_id)
                s1 = alloc_reg(str(ins.args[0]))
                s2 = alloc_reg(str(ins.args[1]))
                raw_ops.append((OPCODES[ins.op], dst, s1, s2, 0, ""))
            elif ins.op == "CALL_VEC_ALLOC":
                dst = alloc_reg(ins.ssa_id)
                arg_id = str(ins.args[0])
                vec_len = int(consts.get(arg_id, 16))
                raw_ops.append((OPCODES["VEC_ALLOC"], dst, 0, 0, vec_len, ""))
            elif ins.op == "CALL_VEC_DOT":
                dst = alloc_reg(ins.ssa_id)
                s1 = alloc_reg(str(ins.args[0]))
                s2 = alloc_reg(str(ins.args[1]))
                raw_ops.append((OPCODES["VEC_DOT"], dst, s1, s2, 0, ""))
            elif ins.op == "CALL_VEC_RELU":
                src = alloc_reg(str(ins.args[0]))
                reg_map[ins.ssa_id] = src
                raw_ops.append((OPCODES["VEC_RELU"], src, 0, 0, 0, ""))
            elif ins.op == "JMP":
                raw_ops.append((OPCODES["JMP"], 0, 0, 0, 0, str(ins.args[0])))
            elif ins.op == "BR_FALSE":
                cond_reg = alloc_reg(str(ins.args[0]))
                raw_ops.append((OPCODES["JMP_IF_FALSE"], 0, cond_reg, 0, 0, str(ins.args[1])))
            elif ins.op == "RET":
                ret_reg = alloc_reg(str(ins.args[0]))
                raw_ops.append((OPCODES["HALT"], ret_reg, 0, 0, 0, ""))
            else:
                raise ValueError(f"Unsupported SSA op: {ins.op}")

        chunks: List[bytes] = []
        for op, dst, src1, src2, imm, target_label in raw_ops:
            if target_label:
                imm = labels[target_label]
            chunks.append(INSTR_STRUCT.pack(op, dst, src1, src2, imm))
        return b"".join(chunks)
                    
