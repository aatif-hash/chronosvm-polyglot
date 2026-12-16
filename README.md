# ChronosVM

**4-Layer Polyglot Bytecode Compiler, Generation-Tagged Memory Arena & C++20 Register Virtual Machine**

ChronosVM is a multi-language systems engineering project combining:

1. **Layer 1 — C11 Cache-Line Aligned Memory Arena (`core_alloc/`)**: 64-byte aligned bump/slot allocator with **64-bit generation-tagged fat handles** (`[32-bit generation | 32-bit slot]`) to prevent ABA and use-after-free bugs.
2. **Layer 2 — C++20 Register VM (`vm_cpp20/`)**: 64-register `ChronosISA` virtual machine using C++20 `concepts`, `std::bit_cast`, `std::span`, fused multiply-add (`std::fma`), and zero-overhead C-ABI FFI.
3. **Layer 3 — Python 3.11 Optimizing Compiler (`compiler_py/`)**:
   - **Pratt Top-Down Operator Precedence Parser**
   - **SSA Intermediate Representation** with **Constant Folding** & **Dead Code Elimination (DCE)**
   - **Linear-Scan Register Allocator** & 12-byte packed binary `.chrb` bytecode emitter
4. **Layer 4 — Node.js ES2022 Binary Disassembler (`inspector_node/`)**: Decodes `.chrb` binary bytecode frames and serves an inspection endpoint.

## Build & Run

```bash
make test
