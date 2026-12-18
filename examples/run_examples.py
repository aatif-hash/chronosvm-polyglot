from pathlib import Path
from compiler_py import ChronosRuntime

EXAMPLES_DIR = Path(__file__).resolve().parent


def main() -> None:
    runtime = ChronosRuntime(arena_bytes=2 * 1024 * 1024)
    try:
        files = sorted(EXAMPLES_DIR.glob("*.chrs"))
        if not files:
            print("No .chrs examples found.")
            return

        print(f"{'Example':<20} {'Result':>10} {'Steps':>8} {'Arena(B)':>10} {'Time(us)':>10} {'Bytecode(B)':>12}")
        print("-" * 74)
        for path in files:
            source = path.read_text(encoding="utf-8")
            report = runtime.compile_and_run(source)
            print(
                f"{path.name:<20} {report.result:>10.2f} {report.instructions_executed:>8} "
                f"{report.arena_bytes_used:>10} {report.elapsed_us:>10.2f} {report.bytecode_bytes:>12}"
            )
    finally:
        runtime.close()


if __name__ == "__main__":
    main()
