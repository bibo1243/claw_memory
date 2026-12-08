import { createHash, randomUUID } from "node:crypto";
import { execFile as execFileCallback, spawn } from "node:child_process";
import { promisify } from "node:util";
import * as fs from "node:fs/promises";
import net from "node:net";
import path from "node:path";
import { fileURLToPath } from "node:url";

const execFile = promisify(execFileCallback);
const DEFAULT_APP = "jp.naver.line.mac";
const SCHEMA_VERSION = 1;
// Verified against the current LINE for Mac focus order on 2026-09-12.
// The legacy shift+Tab route leaves focus in the composer and Home scrolls
// message history instead of selecting the first chat.
const CHAT_LIST_FOCUS_KEY = "Tab";

const wait = (milliseconds) => new Promise((resolve) => setTimeout(resolve, milliseconds));

function sha256(text) {
  return createHash("sha256").update(text, "utf8").digest("hex");
}

function imageDimensions(buffer) {
  if (buffer.length >= 24 && buffer.toString("ascii", 1, 4) === "PNG") {
    return { width: buffer.readUInt32BE(16), height: buffer.readUInt32BE(20) };
  }
  if (buffer.length >= 10 && buffer[0] === 0xff && buffer[1] === 0xd8) {
    for (let offset = 2; offset + 9 < buffer.length;) {
      if (buffer[offset] !== 0xff) { offset += 1; continue; }
      while (offset < buffer.length && buffer[offset] === 0xff) offset += 1;
      const marker = buffer[offset++];
      if (marker === 0xd8 || marker === 0xd9) continue;
      if (offset + 1 >= buffer.length) break;
      const length = buffer.readUInt16BE(offset);
      if (length < 2 || offset + length > buffer.length) break;
      if ((marker >= 0xc0 && marker <= 0xc3) || (marker >= 0xc5 && marker <= 0xc7) ||
          (marker >= 0xc9 && marker <= 0xcb) || (marker >= 0xcd && marker <= 0xcf)) {
        return { width: buffer.readUInt16BE(offset + 5), height: buffer.readUInt16BE(offset + 3) };
      }
      offset += length;
    }
  }
  throw new Error("LINE screenshot is not a readable PNG or JPEG");
}

function screenshotExtension(screenshotPath) {
  const extension = path.extname(screenshotPath).toLowerCase();
  if ([".png", ".jpg", ".jpeg"].includes(extension)) return extension;
  throw new Error("LINE screenshot has an unsupported file extension");
}

function detectDraft(accessibilityText) {
  return /文字項目區域[^\n]*Value:\s*\S/.test(accessibilityText || "");
}

function parseChatCount(accessibilityText) {
  const totals = [];
  for (const match of (accessibilityText || "").matchAll(/列表 \(showing \d+-\d+ of (\d+) items\)/g)) {
    totals.push(Number(match[1]));
  }
  return totals.length ? Math.max(...totals) : null;
}

async function clipboardBridgeRequest(socketPath, payload, accessToken = null) {
  if (socketPath.startsWith("file://")) {
    const bridgeDir = fileURLToPath(socketPath);
    const requestId = randomUUID();
    const requestPath = path.join(bridgeDir, `${requestId}.request.json`);
    const temporaryPath = `${requestPath}.tmp`;
    const responsePath = path.join(bridgeDir, `${requestId}.response.json`);
    await fs.writeFile(temporaryPath, JSON.stringify({ ...payload, token: accessToken }), { encoding: "utf8", mode: 0o600 });
    await fs.rename(temporaryPath, requestPath);
    const deadline = Date.now() + 10000;
    while (Date.now() < deadline) {
      try {
        const response = JSON.parse(await fs.readFile(responsePath, "utf8"));
        await fs.rm(responsePath, { force: true });
        if (!response.ok) throw new Error(response.error || "clipboard bridge request failed");
        return response;
      } catch (error) {
        if (error?.code !== "ENOENT") throw error;
      }
      await wait(20);
    }
    await fs.rm(requestPath, { force: true });
    throw new Error("clipboard file bridge timed out");
  }
  return await new Promise((resolve, reject) => {
    const socket = socketPath.startsWith("tcp://")
      ? (() => {
          const url = new URL(socketPath);
          if (url.hostname !== "127.0.0.1") throw new Error("clipboard TCP bridge must use 127.0.0.1");
          return net.createConnection({ host: "127.0.0.1", port: Number(url.port) });
        })()
      : net.createConnection(socketPath);
    let responseText = "";
    socket.setEncoding("utf8");
    socket.on("connect", () => socket.write(JSON.stringify({ ...payload, token: accessToken }) + "\n"));
    socket.on("data", (chunk) => { responseText += chunk; });
    socket.on("error", reject);
    socket.on("close", () => {
      try {
        const response = JSON.parse(responseText);
        if (!response.ok) throw new Error(response.error || "clipboard bridge request failed");
        resolve(response);
      } catch (error) {
        reject(error);
      }
    });
  });
}

async function setClipboard(text, socketPath = null, accessToken = null) {
  if (socketPath) {
    await clipboardBridgeRequest(socketPath, { op: "set", text }, accessToken);
    return;
  }
  await new Promise((resolve, reject) => {
    const child = spawn("/usr/bin/pbcopy", [], { stdio: ["pipe", "ignore", "pipe"] });
    let errorText = "";
    child.stderr.on("data", (chunk) => { errorText += chunk.toString(); });
    child.on("error", reject);
    child.on("close", (code) => code === 0 ? resolve() : reject(new Error(errorText || `pbcopy exited ${code}`)));
    child.stdin.end(text);
  });
}

async function getClipboard(socketPath = null, accessToken = null) {
  const bytes = socketPath
    ? Buffer.from((await clipboardBridgeRequest(socketPath, { op: "get" }, accessToken)).base64, "base64")
    : (await execFile("/usr/bin/pbpaste", [], {
        encoding: "buffer",
        maxBuffer: 64 * 1024 * 1024,
      })).stdout;
  return new TextDecoder("utf-8", { fatal: true }).decode(bytes).replaceAll("\0", "");
}

async function atomicWriteJson(target, value) {
  const temporary = `${target}.${randomUUID()}.tmp`;
  await fs.writeFile(temporary, JSON.stringify(value, null, 2), "utf8");
  await fs.rename(temporary, target);
}

export class LineKeyboardCapture {
  static async create({ sky, outputDir, requestedCount, app = DEFAULT_APP, clipboardSocket = null, clipboardToken = null }) {
    if (!sky) throw new Error("sky is required; import @oai/sky in node_repl and pass it in");
    if (!path.isAbsolute(outputDir || "")) throw new Error("outputDir must be an absolute path");
    if (!Number.isInteger(requestedCount) || requestedCount < 1 || requestedCount > 2000) {
      throw new Error("requestedCount must be an integer from 1 to 2000");
    }
    if (clipboardSocket !== null && !path.isAbsolute(clipboardSocket) && !/^tcp:\/\/127\.0\.0\.1:\d+$/.test(clipboardSocket) && !clipboardSocket.startsWith("file:///")) {
      throw new Error("clipboardSocket must be an absolute path, file URL, or loopback TCP URL when provided");
    }
    if ((clipboardSocket?.startsWith("tcp://") || clipboardSocket?.startsWith("file://")) && !/^[a-f0-9]{64}$/.test(clipboardToken || "")) {
      throw new Error("authenticated clipboard bridge requires a 256-bit token");
    }

    await fs.mkdir(path.dirname(outputDir), { recursive: true });
    try {
      await fs.mkdir(outputDir, { recursive: false });
    } catch (error) {
      if (error?.code === "EEXIST") throw new Error(`Refusing to reuse existing outputDir: ${outputDir}`);
      throw error;
    }

    const controller = new LineKeyboardCapture({ sky, outputDir, requestedCount, app, clipboardSocket, clipboardToken });
    await controller._persist();
    return controller;
  }

  constructor({ sky, outputDir, requestedCount, app, clipboardSocket, clipboardToken }) {
    this.sky = sky;
    this.outputDir = outputDir;
    this.requestedCount = requestedCount;
    this.app = app;
    this.clipboardSocket = clipboardSocket;
    this.clipboardToken = clipboardToken;
    this.entries = [];
    this.createdAt = new Date().toISOString();
    this.prepared = false;
    this.invalid = false;
    this.capturePath = path.join(outputDir, "capture.json");
  }

  async _state() {
    return await this.sky.get_app_state({ app: this.app, disableDiff: true });
  }

  async _safePoint(state) {
    if (!state?.screenshot?.url) throw new Error("LINE screenshot is unavailable");
    const screenshotPath = fileURLToPath(state.screenshot.url);
    const bytes = await fs.readFile(screenshotPath);
    const { width, height } = imageDimensions(bytes);
    return {
      // Stay clear of LINE's right-side scrollbar and floating scroll controls.
      x: Math.max(1, width - 64),
      y: Math.max(1, Math.round(height * 0.52)),
    };
  }

  _payload() {
    return {
      schemaVersion: SCHEMA_VERSION,
      createdAt: this.createdAt,
      requestedCount: this.requestedCount,
      app: this.app,
      prepared: this.prepared,
      invalid: this.invalid,
      entries: this.entries,
    };
  }

  async _persist() {
    await atomicWriteJson(this.capturePath, this._payload());
  }

  async _recordFailure(error) {
    this.invalid = true;
    await this._persist();
    await atomicWriteJson(path.join(this.outputDir, "failure.json"), {
      failedAt: new Date().toISOString(),
      captured: this.entries.length,
      message: String(error?.message || error),
    });
  }

  async _navigateAfter(entry) {
    await this.sky.press_key({ app: this.app, key: CHAT_LIST_FOCUS_KEY });
    await this.sky.press_key({ app: this.app, key: "Down" });
  }

  async prepareTop() {
    if (this.invalid) throw new Error("This run is invalid; create a new output directory");
    if (this.entries.length) throw new Error("prepareTop must run before capture begins");

    try {
      const initial = await this._state();
      const point = await this._safePoint(initial);
      await this.sky.click({ app: this.app, x: point.x, y: point.y });
      const focused = await this._state();
      const hasDraft = detectDraft(focused.text);
      const chatCount = parseChatCount(focused.text);
      await this.sky.press_key({ app: this.app, key: CHAT_LIST_FOCUS_KEY });
      if (chatCount === null) {
        await this.sky.press_key({ app: this.app, key: "Home" });
      } else {
        for (let index = 0; index < chatCount + 10; index += 1) {
          await this.sky.press_key({ app: this.app, key: "Up" });
        }
      }

      const preparedState = await this._state();
      if (!preparedState?.screenshot?.url) throw new Error("Cannot save top verification screenshot");
      const preparedSource = fileURLToPath(preparedState.screenshot.url);
      const screenshot = path.join(this.outputDir, `prepare_top${screenshotExtension(preparedSource)}`);
      await fs.copyFile(preparedSource, screenshot);
      this.prepared = true;
      await this._persist();
      return { prepared: true, chatCount, usedHomeFallback: chatCount === null, priorChatHadDraft: hasDraft, screenshot };
    } catch (error) {
      await this._recordFailure(error);
      throw error;
    }
  }

  async _captureCurrent() {
    const index = this.entries.length + 1;
    const selectedState = await this._state();
    if (!selectedState?.screenshot?.url) throw new Error(`Chat ${index}: screenshot unavailable`);
    const selectedSource = fileURLToPath(selectedState.screenshot.url);
    const screenshot = path.join(this.outputDir, `chat_${String(index).padStart(3, "0")}${screenshotExtension(selectedSource)}`);
    await fs.copyFile(selectedSource, screenshot);

    const point = await this._safePoint(selectedState);
    await this.sky.click({ app: this.app, x: point.x, y: point.y });
    const focusedState = await this._state();
    const hasDraft = detectDraft(focusedState.text);

    const sentinel = `__LINE_COPY_SENTINEL_${randomUUID()}__`;
    await setClipboard(sentinel, this.clipboardSocket, this.clipboardToken);
    await this.sky.press_key({ app: this.app, key: "super+a" });
    await wait(180);
    await this.sky.press_key({ app: this.app, key: "super+c" });
    await wait(280);
    const content = await getClipboard(this.clipboardSocket, this.clipboardToken);
    if (content === sentinel) throw new Error(`Chat ${index}: clipboard sentinel was not replaced`);
    if (!content.length) throw new Error(`Chat ${index}: copied content is empty`);

    const hash = sha256(content);
    const duplicate = this.entries.find((entry) => entry.hash === hash);
    if (duplicate) throw new Error(`Chat ${index}: content duplicates chat ${duplicate.index}`);

    const entry = { index, content, screenshot, hasDraft, hash };
    this.entries.push(entry);
    await this._persist();
    return {
      index,
      chars: content.length,
      hash,
      hasDraft,
      screenshot,
    };
  }

  async captureBatch(batchCount = 10) {
    if (!this.prepared) throw new Error("Call prepareTop and visually verify prepare_top.png first");
    if (this.invalid) throw new Error("This run is invalid; create a new output directory");
    if (!Number.isInteger(batchCount) || batchCount < 1) throw new Error("batchCount must be a positive integer");
    const remaining = this.requestedCount - this.entries.length;
    if (remaining < 1) return await this.status();
    const amount = Math.min(batchCount, remaining);

    try {
      if (this.entries.length) await this._navigateAfter(this.entries.at(-1));
      const captured = [];
      for (let offset = 0; offset < amount; offset += 1) {
        const result = await this._captureCurrent();
        captured.push(result);
        if (offset < amount - 1) await this._navigateAfter(this.entries.at(-1));
      }
      return {
        captured: this.entries.length,
        requestedCount: this.requestedCount,
        uniqueHashes: new Set(this.entries.map((entry) => entry.hash)).size,
        draftIndexes: this.entries.filter((entry) => entry.hasDraft).map((entry) => entry.index),
        batch: captured,
      };
    } catch (error) {
      await this._recordFailure(error);
      throw error;
    }
  }

  async status() {
    return {
      outputDir: this.outputDir,
      capturePath: this.capturePath,
      prepared: this.prepared,
      invalid: this.invalid,
      captured: this.entries.length,
      requestedCount: this.requestedCount,
      uniqueHashes: new Set(this.entries.map((entry) => entry.hash)).size,
      draftIndexes: this.entries.filter((entry) => entry.hasDraft).map((entry) => entry.index),
      lastScreenshot: this.entries.at(-1)?.screenshot || null,
    };
  }

  async finalize() {
    if (this.invalid) throw new Error("This run is invalid");
    if (this.entries.length !== this.requestedCount) {
      throw new Error(`Captured ${this.entries.length}; expected ${this.requestedCount}`);
    }
    const indexes = this.entries.map((entry) => entry.index);
    if (!indexes.every((value, offset) => value === offset + 1)) throw new Error("Indexes are not contiguous");
    const uniqueHashes = new Set(this.entries.map((entry) => entry.hash));
    if (uniqueHashes.size !== this.requestedCount) throw new Error("Hashes are not unique");
    for (const entry of this.entries) {
      if (sha256(entry.content) !== entry.hash) throw new Error(`Chat ${entry.index}: stored hash mismatch`);
      await fs.access(entry.screenshot);
    }

    const verification = {
      finalizedAt: new Date().toISOString(),
      captured: this.entries.length,
      uniqueHashes: uniqueHashes.size,
      totalChars: this.entries.reduce((total, entry) => total + entry.content.length, 0),
      draftIndexes: this.entries.filter((entry) => entry.hasDraft).map((entry) => entry.index),
      capturePath: this.capturePath,
    };
    await atomicWriteJson(path.join(this.outputDir, "verification.json"), verification);
    return verification;
  }
}
