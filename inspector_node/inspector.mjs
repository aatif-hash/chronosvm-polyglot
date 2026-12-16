import fs from "node:fs";
import http from "node:http";
import path from "node:path";
import { fileURLToPath } from "node:url";

const OPCODE_NAMES = {
  0x00: "NOP",
  0x01: "LOAD_IMM",
  0x02: "ADD",
  0x03: "SUB",
  0x04: "MUL",
  0x05: "DIV",
  0x06: "FMA",
  0x07: "CMP_LT",
  0x08: "CMP_GT",
  0x09: "CMP_EQ",
  0x10: "VEC_ALLOC",
  0x11: "VEC_DOT",
  0x12: "VEC_RELU",
  0x1f: "JMP",
  0x20: "JMP_IF",
  0x21: "JMP_IF_FALSE",
  0xff: "HALT",
};

export function disassembleBuffer(buf) {
  if (buf.length % 12 !== 0) {
    throw new Error(`Invalid ChronosISA binary length: ${buf.length}`);
  }
  const instructions = [];
  for (let offset = 0; offset < buf.length; offset += 12) {
    const opcode = buf.readUInt8(offset);
    const dst = buf.readUInt8(offset + 1);
    const src1 = buf.readUInt8(offset + 2);
    const src2 = buf.readUInt8(offset + 3);
    const immDouble = buf.readDoubleLE(offset + 4);
    const immU64 = buf.readBigUInt64LE(offset + 4);
    instructions.push({
      pc: offset / 12,
      op: OPCODE_NAMES[opcode] || `UNKNOWN(0x${opcode.toString(16)})`,
      dst: `R${dst}`,
      src1: `R${src1}`,
      src2: `R${src2}`,
      imm: opcode === 0x01 ? immDouble : Number(immU64),
    });
  }
  return instructions;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const mode = process.argv[2];
  if (mode === "--disasm" && process.argv[3]) {
    const raw = fs.readFileSync(process.argv[3]);
    console.log(JSON.stringify(disassembleBuffer(raw), null, 2));
  } else {
    const port = Number(process.env.PORT || 8788);
    const server = http.createServer((req, res) => {
      if (req.url === "/health") {
        res.writeHead(200, { "Content-Type": "application/json" });
        res.end(JSON.stringify({ status: "ok", engine: "ChronosISA-Inspector" }));
        return;
      }
      res.writeHead(404);
      res.end("Not found");
    });
    server.listen(port, () => console.log(`ChronosISA Inspector listening on :${port}`));
  }
      }
