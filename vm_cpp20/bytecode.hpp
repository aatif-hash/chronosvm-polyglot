#ifndef CHRONOS_BYTECODE_HPP
#define CHRONOS_BYTECODE_HPP

#include <cstddef>
#include <cstdint>

namespace chronos {

enum class OpCode : uint8_t {
    NOP          = 0x00,
    LOAD_IMM     = 0x01,
    ADD          = 0x02,
    SUB          = 0x03,
    MUL          = 0x04,
    DIV          = 0x05,
    FMA          = 0x06,
    CMP_LT       = 0x07,
    CMP_GT       = 0x08,
    CMP_EQ       = 0x09,
    VEC_ALLOC    = 0x10,
    VEC_DOT      = 0x11,
    VEC_RELU     = 0x12,
    JMP          = 0x1F,
    JMP_IF       = 0x20,
    JMP_IF_FALSE = 0x21,
    HALT         = 0xFF
};

#pragma pack(push, 1)
struct Instruction {
    uint8_t opcode;
    uint8_t dst;
    uint8_t src1;
    uint8_t src2;
    uint64_t imm;
};
#pragma pack(pop)

static_assert(sizeof(Instruction) == 12, "ChronosISA instruction must be 12 bytes packed");

} // namespace chronos

#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
    double result;
    uint64_t instructions_executed;
    uint64_t arena_bytes_used;
    double elapsed_us;
    int status;
} ChronosExecReport;

void* chronos_vm_create(size_t arena_bytes);
void chronos_vm_destroy(void* vm);
ChronosExecReport chronos_vm_execute(void* vm, const uint8_t* bytecode, size_t byte_len);

#ifdef __cplusplus
}
#endif

#endif // CHRONOS_BYTECODE_HPP
