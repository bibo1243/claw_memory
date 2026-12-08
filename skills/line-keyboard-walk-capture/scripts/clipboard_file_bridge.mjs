import { execFile as execFileCallback, spawn } from "node:child_process";
import { randomBytes } from "node:crypto";
import { promisify } from "node:util";
import * as fs from "node:fs/promises";
import path from "node:path";

const execFile = promisify(execFileCallback);
const bridgeDir = process.argv[2];
if (!path.isAbsolute(bridgeDir || "")) throw new Error("absolute bridge directory is required");
const accessToken = randomBytes(32).toString("hex");
const processing = new Set();

async function setClipboard(text) {
  await new Promise((resolve, reject) => {
    const child = spawn("/usr/bin/pbcopy", [], { stdio: ["pipe", "ignore", "pipe"] });
    let stderr = "";
    child.stderr.on("data", (chunk) => { stderr += chunk.toString(); });
    child.on("error", reject);
    child.on("close", (code) => code === 0 ? resolve() : reject(new Error(stderr || `pbcopy exited ${code}`)));
    child.stdin.end(text);
  });
}

async function getClipboard() {
  const result = await execFile("/usr/bin/pbpaste", [], {
    encoding: "buffer",
    maxBuffer: 64 * 1024 * 1024,
  });
  return result.stdout.toString("base64");
}

async function handleRequest(name) {
  if (processing.has(name)) return;
  processing.add(name);
  const requestPath = path.join(bridgeDir, name);
  const id = name.slice(0, -".request.json".length);
  const responsePath = path.join(bridgeDir, `${id}.response.json`);
  const temporaryPath = `${responsePath}.tmp`;
  let response;
  try {
    const request = JSON.parse(await fs.readFile(requestPath, "utf8"));
    if (request.token !== accessToken) throw new Error("unauthorized clipboard request");
    if (request.op === "set" && typeof request.text === "string") {
      await setClipboard(request.text);
      response = { ok: true };
    } else if (request.op === "get") {
      response = { ok: true, base64: await getClipboard() };
    } else {
      throw new Error("unsupported clipboard request");
    }
  } catch (error) {
    response = { ok: false, error: String(error?.message || error) };
  }
  await fs.writeFile(temporaryPath, JSON.stringify(response), { encoding: "utf8", mode: 0o600 });
  await fs.rename(temporaryPath, responsePath);
  await fs.rm(requestPath, { force: true });
  processing.delete(name);
}

await fs.mkdir(bridgeDir, { recursive: true, mode: 0o700 });
await fs.chmod(bridgeDir, 0o700);
const timer = setInterval(async () => {
  try {
    const names = await fs.readdir(bridgeDir);
    for (const name of names) {
      if (/^[a-f0-9-]+\.request\.json$/.test(name)) void handleRequest(name);
    }
  } catch (error) {
    process.stderr.write(`${String(error?.message || error)}\n`);
  }
}, 20);

process.stdout.write(`READY file://${bridgeDir} ${accessToken}\n`);

async function shutdown() {
  clearInterval(timer);
  while (processing.size) await new Promise((resolve) => setTimeout(resolve, 20));
  process.exit(0);
}

process.on("SIGINT", shutdown);
process.on("SIGTERM", shutdown);
