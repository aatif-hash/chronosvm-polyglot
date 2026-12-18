# ChronosVM

[[https://github.com/aatif-hash/chronosvm-polyglot/actions/workflows/ci.yml/badge.svg]](https://github.com/aatif-hash/chronosvm-polyglot/actions)

**Turing-Complete 4-Layer Polyglot Bytecode Compiler, Generation-Tagged Memory Arena & C++20 Register Virtual Machine**

ChronosVM is a multi-language systems engineering project combining:

1. **Layer 1 — C11 Cache-Line Aligned Memory Arena (`core_alloc/`):** 64-byte aligned bump/slot allocator with **64-bit generation-tagged fat handles** (`[32-bit generation | 32-bit slot]`) to prevent ABA and use-after-free bugs.
2. **Layer 2 — C++20 Register VM (`vm_cpp20/`):** 64-register `ChronosISA` virtual machine using C++20 `concepts`, `std::bit_cast`, `std::span`, fused multiply-add (`std::fma`), comparison/branch opcodes, and zero-overhead C-ABI FFI.
3. **Layer 3 — Python 3.11 Optimizing Compiler (`compiler_py/`):**
   - **Pratt Top-Down Operator Precedence Parser** (supporting `let`, `if/else`, `while`, comparisons)
   - **SSA Intermediate Representation** with **Constant Folding** & **Dead Code Elimination (DCE)**
   - **2-Pass Linear-Scan Register Allocator**, jump patching & 12-byte packed binary `.chrb` emitter
4. **Layer 4 — Node.js ES2022 Binary Disassembler (`inspector_node/`):** Decodes `.chrb` binary bytecode frames and serves an inspection endpoint.

## Build & Run

```bash
make test
```

## Examples & Benchmark Output

```bash
make
PYTHONPATH=. python3 examples/run_examples.py
```

```text
Example                  Result    Steps   Arena(B)   Time(us)  Bytecode(B)
--------------------------------------------------------------------------
factorial.chrs           820.00       58          0       1.67          264
vector_math.chrs        1262.50       13       2176       2.19          156
```

## Author

Built by **Aatif Khan** ([@aatif-hash](https://github.com/aatif-hash)) · [aatif-hash.github.io](https://aatif-hash.github.io)

## License

MIT
