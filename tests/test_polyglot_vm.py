import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from compiler_py import ChronosRuntime, PrattParser, SSAOptimizer, tokenize


class TestChronosPolyglotVM(unittest.TestCase):
    def setUp(self) -> None:
        self.runtime = ChronosRuntime(arena_bytes=2 * 1024 * 1024)

    def tearDown(self) -> None:
        self.runtime.close()

    def test_ssa_constant_folding_and_dce(self) -> None:
        src = """
        let dead_var = 999 * 123;
        let folded = (10 + 20) * 3;
        return folded + 5;
        """
        ast = PrattParser(tokenize(src)).parse_program()
        ir = SSAOptimizer().optimize(ast)
        self.assertEqual(len(ir), 2)
        self.assertEqual(ir[0].op, "CONST")
        self.assertEqual(ir[0].args[0], 95.0)

        report = self.runtime.compile_and_run(src)
        self.assertEqual(report.status, 0)
        self.assertAlmostEqual(report.result, 95.0)

    def test_turing_complete_while_loop_and_if_else(self) -> None:
        src = """
        let n = 6;
        let acc = 1;
        while n > 1 {
            acc = acc * n;
            n = n - 1;
        }
        if acc == 720 {
            return acc + 100;
        } else {
            return 0;
        }
        """
        report = self.runtime.compile_and_run(src)
        self.assertEqual(report.status, 0)
        self.assertAlmostEqual(report.result, 820.0)
        self.assertGreater(report.instructions_executed, 20)

    def test_c11_arena_vector_dot_product_and_node_disassembly(self) -> None:
        src = """
        let v1 = vec_alloc(64);
        let v2 = vec_alloc(64);
        let unused = vec_relu(v1);
        let dot = vec_dot(v1, v2);
        return dot * 2.0;
        """
        with tempfile.TemporaryDirectory() as tmp:
            dump = Path(tmp) / "program.chrb"
            report = self.runtime.compile_and_run(src, dump_path=str(dump))
            self.assertEqual(report.status, 0)
            self.assertGreater(report.result, 0.0)
            self.assertGreater(report.arena_bytes_used, 0)

            out = subprocess.check_output(
                ["node", "inspector_node/inspector.mjs", "--disasm", str(dump)],
                text=True,
            )
            disasm = json.loads(out)
            ops = [ins["op"] for ins in disasm]
            self.assertIn("VEC_ALLOC", ops)
            self.assertIn("VEC_DOT", ops)
            self.assertEqual(ops[-1], "HALT")


if __name__ == "__main__":
    unittest.main()
    
