#include "bytecode.hpp"
#include "../core_alloc/arena.h"

#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <cmath>
#include <concepts>
#include <cstring>
#include <span>
#include <vector>

namespace chronos {

template <typename T>
concept NumericRegister = std::floating_point<T> || std::integral<T>;

struct alignas(64) VectorHeader {
    uint64_t length;
    double data[1];
};

class RegisterVM {
public:
    explicit RegisterVM(size_t arena_bytes)
        : arena_(chronos_arena_create(arena_bytes > 0 ? arena_bytes : (1 << 20), 4096)) {
        regs_.fill(0.0);
    }

    ~RegisterVM() {
        chronos_arena_destroy(arena_);
    }

    RegisterVM(const RegisterVM&) = delete;
    RegisterVM& operator=(const RegisterVM&) = delete;

    ChronosExecReport execute(std::span<const uint8_t> raw_bytecode) {
        ChronosExecReport report{};
        if (!arena_ || raw_bytecode.size() % sizeof(Instruction) != 0) {
            report.status = -1;
            return report;
        }

        const size_t count = raw_bytecode.size() / sizeof(Instruction);
        std::vector<Instruction> prog(count);
        std::memcpy(prog.data(), raw_bytecode.data(), raw_bytecode.size());

        regs_.fill(0.0);
        chronos_arena_reset(arena_);

        const auto t0 = std::chrono::steady_clock::now();
        size_t pc = 0;
        uint64_t steps = 0;
        constexpr uint64_t kMaxSteps = 10'000'000;

        while (pc < count && steps < kMaxSteps) {
            const Instruction& ins = prog[pc];
            ++steps;

            switch (static_cast<OpCode>(ins.opcode)) {
                case OpCode::NOP:
                    ++pc;
                    break;
                case OpCode::LOAD_IMM:
                    regs_[ins.dst & 63] = std::bit_cast<double>(ins.imm);
                    ++pc;
                    break;
                case OpCode::ADD:
                    regs_[ins.dst & 63] = regs_[ins.src1 & 63] + regs_[ins.src2 & 63];
                    ++pc;
                    break;
                case OpCode::SUB:
                    regs_[ins.dst & 63] = regs_[ins.src1 & 63] - regs_[ins.src2 & 63];
                    ++pc;
                    break;
                case OpCode::MUL:
                    regs_[ins.dst & 63] = regs_[ins.src1 & 63] * regs_[ins.src2 & 63];
                    ++pc;
                    break;
                case OpCode::DIV: {
                    const double denom = regs_[ins.src2 & 63];
                    regs_[ins.dst & 63] = (denom != 0.0) ? (regs_[ins.src1 & 63] / denom) : 0.0;
                    ++pc;
                    break;
                }
                case OpCode::FMA:
                    regs_[ins.dst & 63] = std::fma(
                        regs_[ins.src1 & 63], regs_[ins.src2 & 63], regs_[ins.dst & 63]);
                    ++pc;
                    break;
                case OpCode::CMP_LT:
                    regs_[ins.dst & 63] = (regs_[ins.src1 & 63] < regs_[ins.src2 & 63]) ? 1.0 : 0.0;
                    ++pc;
                    break;
                case OpCode::CMP_GT:
                    regs_[ins.dst & 63] = (regs_[ins.src1 & 63] > regs_[ins.src2 & 63]) ? 1.0 : 0.0;
                    ++pc;
                    break;
                case OpCode::CMP_EQ:
                    regs_[ins.dst & 63] = (regs_[ins.src1 & 63] == regs_[ins.src2 & 63]) ? 1.0 : 0.0;
                    ++pc;
                    break;
                case OpCode::VEC_ALLOC: {
                    const size_t len = static_cast<size_t>(ins.imm);
                    const size_t bytes = sizeof(VectorHeader) + len * sizeof(double);
                    ChronosHandle h = chronos_arena_alloc(arena_, bytes);
                    auto* hdr = static_cast<VectorHeader*>(chronos_arena_resolve(arena_, h));
                    if (!hdr) {
                        report.status = -1;
                        return report;
                    }
                    hdr->length = len;
                    for (size_t i = 0; i < len; ++i) {
                        hdr->data[i] = static_cast<double>((i % 7) + 1) * 0.5;
                    }
                    regs_[ins.dst & 63] = std::bit_cast<double>(h);
                    ++pc;
                    break;
                }
                case OpCode::VEC_DOT: {
                    const auto h1 = std::bit_cast<ChronosHandle>(regs_[ins.src1 & 63]);
                    const auto h2 = std::bit_cast<ChronosHandle>(regs_[ins.src2 & 63]);
                    const auto* v1 = static_cast<const VectorHeader*>(chronos_arena_resolve(arena_, h1));
                    const auto* v2 = static_cast<const VectorHeader*>(chronos_arena_resolve(arena_, h2));
                    if (!v1 || !v2) {
                        report.status = -1;
                        return report;
                    }
                    const size_t n = std::min(v1->length, v2->length);
                    double acc = 0.0;
                    for (size_t i = 0; i < n; ++i) {
                        acc = std::fma(v1->data[i], v2->data[i], acc);
                    }
                    regs_[ins.dst & 63] = acc;
                    ++pc;
                    break;
                }
                case OpCode::VEC_RELU: {
                    const auto h = std::bit_cast<ChronosHandle>(regs_[ins.dst & 63]);
                    auto* v = static_cast<VectorHeader*>(chronos_arena_resolve(arena_, h));
                    if (!v) {
                        report.status = -1;
                        return report;
                    }
                    for (size_t i = 0; i < v->length; ++i) {
                        if (v->data[i] < 0.0) v->data[i] = 0.0;
                    }
                    ++pc;
                    break;
                }
                case OpCode::JMP:
                    pc = static_cast<size_t>(ins.imm);
                    break;
                case OpCode::JMP_IF:
                    if (regs_[ins.src1 & 63] > 0.0) {
                        pc = static_cast<size_t>(ins.imm);
                    } else {
                        ++pc;
                    }
                    break;
                case OpCode::JMP_IF_FALSE:
                    if (regs_[ins.src1 & 63] == 0.0) {
                        pc = static_cast<size_t>(ins.imm);
                    } else {
                        ++pc;
                    }
                    break;
                case OpCode::HALT:
                    report.result = regs_[ins.dst & 63];
                    pc = count;
                    break;
                default:
                    report.status = -1;
                    return report;
            }
        }

        const auto t1 = std::chrono::steady_clock::now();
        report.instructions_executed = steps;
        report.arena_bytes_used = arena_->offset_bytes;
        report.elapsed_us = std::chrono::duration<double, std::micro>(t1 - t0).count();
        report.status = 0;
        return report;
    }

private:
    ChronosArena* arena_;
    alignas(64) std::array<double, 64> regs_{};
};

} // namespace chronos

extern "C" {

void* chronos_vm_create(size_t arena_bytes) {
    return new chronos::RegisterVM(arena_bytes);
}

void chronos_vm_destroy(void* vm) {
    delete static_cast<chronos::RegisterVM*>(vm);
}

ChronosExecReport chronos_vm_execute(void* vm, const uint8_t* bytecode, size_t byte_len) {
    if (!vm || !bytecode) {
        return ChronosExecReport{0.0, 0, 0, 0.0, -1};
    }
    return static_cast<chronos::RegisterVM*>(vm)->execute(
        std::span<const uint8_t>(bytecode, byte_len));
}

}
