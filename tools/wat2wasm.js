// Batch wat -> wasm converter for tools/spec_corpus.py.
// Reads JSON lines {"id": ..., "wat": "..."} on stdin, writes JSON
// lines {"id": ..., "b64": "..."} or {"id": ..., "error": "..."}.
// Requires the `wabt` npm package:  npm install wabt
// Set WABT_PATH to its location if it is not resolvable from here.
const readline = require("readline");

let wabtPath = process.env.WABT_PATH || "wabt";
require(wabtPath)().then((wabt) => {
  // Enable the proposals the spec suite covers. Turning literally
  // every feature on makes this WABT build mis-encode some ref types,
  // so code_metadata stays off.
  const features = {
    ...wabt.FEATURES,
    exceptions: true,
    threads: true,
    function_references: true,
    tail_call: true,
    annotations: true,
    gc: true,
    memory64: true,
    multi_memory: true,
    extended_const: true,
    relaxed_simd: true,
  };
  const rl = readline.createInterface({ input: process.stdin });
  rl.on("line", (line) => {
    if (!line.trim()) return;
    const { id, wat } = JSON.parse(line);
    try {
      const mod = wabt.parseWat("module.wat", wat, features);
      mod.resolveNames();
      mod.validate();
      const { buffer } = mod.toBinary({ write_debug_names: true });
      mod.destroy();
      console.log(JSON.stringify({
        id, b64: Buffer.from(buffer).toString("base64"),
      }));
    } catch (err) {
      const lines = String(err && err.message || err)
        .split("\n").map((s) => s.trim()).filter(Boolean);
      console.log(JSON.stringify({
        id, error: lines.slice(0, 2).join(" "),
      }));
    }
  });
});
