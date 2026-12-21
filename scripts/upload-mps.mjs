#!/usr/bin/env node
// Upload mpy/ as an MPS package to Jeejio, so the mug can install GlukosMugg from the cloud
// without PixelMug Studio and without a server for the bot.
//
//   node scripts/upload-mps.mjs            # MPS ID 8808590337, or GLUKOSMUGG_MPS_ID
//   node scripts/upload-mps.mjs --dry-run  # only build the package, to <name>-<version>.mps here
//
// The MPS secret key (from BubbleBot /newMPS or /myMPS) is read from GLUKOSMUGG_MPS_KEY, else
// from .mps-key (git-ignored), else asked for with hidden input. It is never printed.
// Bump "version" in mpy/mps.json before each new upload.
//
// The package format follows PixelMug Studio's mps-package.mjs (MIT): an uncompressed zip whose
// files sit under "<name>-<version>/".

import { readFile, readdir, writeFile } from 'node:fs/promises';
import { existsSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const UPLOAD_URL = 'https://us.jeejio.com/im/openApi/mps/file';
const DEFAULT_MPS_ID = '8808590337';
const here = dirname(fileURLToPath(import.meta.url));
const appRoot = join(here, '..');
const mpyRoot = join(appRoot, 'mpy');
const keyFile = join(appRoot, '.mps-key');

const NAME_RE = /^[a-z0-9._-]+$/;
const SEMVER_RE = /^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)(?:[-+][0-9A-Za-z.-]+)?$/;
const SKIP_DIRS = new Set(['dist', '.git', '__pycache__']);
const SKIP_FILES = new Set(['.DS_Store', 'Thumbs.db', 'settings.json', 'settings.json.tmp']);

async function main() {
  const mpsId = String(process.env.GLUKOSMUGG_MPS_ID || DEFAULT_MPS_ID).trim();
  const meta = JSON.parse(await readFile(join(mpyRoot, 'mps.json'), 'utf8'));
  if (!NAME_RE.test(meta.name || '')) throw new Error('mps.json name must match [a-z0-9._-]+');
  if (!SEMVER_RE.test(meta.version || '')) throw new Error('mps.json version must be semver');
  // 258 characters gave only "系统错误" (system error) from the server; 235 worked
  if ((meta.description || '').length > 240) throw new Error(`mps.json description is ${meta.description.length} characters; keep it to 240. Nothing was uploaded.`);
  if (!meta.date) {
    meta.date = new Date().toISOString().slice(0, 10);
    await writeFile(join(mpyRoot, 'mps.json'), JSON.stringify(meta, null, 2) + '\n');
  }
  if (!existsSync(join(mpyRoot, '__main__.py'))) throw new Error('mpy/__main__.py is missing');

  const topdir = `${meta.name}-${meta.version}`;
  const files = await collect(mpyRoot);
  const archive = zipStore(files, topdir);
  console.log(`Package ${topdir}.mps: ${files.length} files, ${archive.length} bytes`);
  for (const f of files) console.log('  ' + f.name);

  if (process.argv.includes('--dry-run')) {
    await writeFile(`${topdir}.mps`, archive);
    console.log(`Dry run: wrote ${topdir}.mps, nothing uploaded.`);
    return;
  }

  const key = await secretKey();
  const form = new FormData();
  form.append('secretKey', key);
  form.append('appId', mpsId);
  form.append('file', new Blob([archive], { type: 'application/octet-stream' }), `${topdir}.mps`);
  console.log(`Uploading to MPS ID ${mpsId} …`);
  const response = await fetch(UPLOAD_URL, { method: 'POST', body: form, signal: AbortSignal.timeout(120000) });
  const text = await response.text();
  let result = {};
  try { result = JSON.parse(text || '{}'); } catch { /* reported below */ }
  if (!response.ok || ![0, 200].includes(Number(result.code))) {
    const detail = result.message || result.errorInfo?.errorDetails || `HTTP ${response.status}`;
    throw new Error(`Upload failed: ${String(detail).split(key).join('<key>')}`);
  }
  console.log(`Uploaded ${topdir}.mps to MPS ID ${mpsId}.`);
}

async function secretKey() {
  let raw;
  if (process.env.GLUKOSMUGG_MPS_KEY) raw = process.env.GLUKOSMUGG_MPS_KEY;
  else if (existsSync(keyFile)) raw = await readFile(keyFile, 'utf8');
  else if (!process.stdin.isTTY) throw new Error('No MPS key: set GLUKOSMUGG_MPS_KEY or create .mps-key');
  else raw = await hiddenPrompt('MPS secret key from BubbleBot (hidden; paste it, then press Enter twice): ');
  // Bubble copies the whole BubbleBot message ("MPS Created Successfully! Name: … ID: … Secret
  // Key: …"), wraps the key over two lines, and terminals add bracketed-paste markers: keep only
  // what follows "Secret Key:" and the characters a key can contain. Only its length is shown.
  let text = raw.replace(/\x1b\[20[01]~/g, '');
  const label = text.match(/(?:secret\s*)?key\s*[:：]/i);
  if (label) text = text.slice(label.index + label[0].length);
  const key = text.replace(/[^A-Za-z0-9_-]/g, '');
  console.log(`Key: ${key.length} characters (BubbleBot shows about 40, split over two lines).`);
  if (!key) throw new Error('The key is empty.');
  if (/^\d+$/.test(key)) throw new Error('That is a number, probably the MPS ID. Copy the grey box after "Secret Key:" instead. Nothing was uploaded.');
  // a working key has had 43 characters; one of its two lines alone is about 30, so a half key stops here
  if (key.length < 38 || key.length > 60) throw new Error(`That does not look like the key (${key.length} characters; it has about 43). Copy only the grey box after "Secret Key:" (both lines), or the whole BubbleBot message. Nothing was uploaded.`);
  return key;
}

function hiddenPrompt(question) {
  return new Promise((resolve, reject) => {
    process.stdout.write(question);
    const stdin = process.stdin;
    let value = '';
    stdin.setRawMode(true);
    stdin.resume();
    stdin.setEncoding('utf8');
    const done = (error) => {
      stdin.setRawMode(false);
      stdin.pause();
      stdin.removeListener('data', onData);
      process.stdout.write('\n');
      if (error) reject(error); else resolve(value.trim());
    };
    // A paste may contain line breaks (the key is shown over two lines), so the key ends with
    // Enter on an empty line, or with a second Enter.
    const onData = (chunk) => {
      for (const ch of chunk) {
        if (ch === '\r' || ch === '\n') {
          if (value.trim() && !value.endsWith('\n')) { value += '\n'; continue; }
          if (value.trim()) return done();
          continue;
        }
        if (ch === '\u0003') return done(new Error('Cancelled'));
        if (ch === '\u007f' || ch === '\b') value = value.slice(0, -1);
        else value += ch;
      }
    };
    stdin.on('data', onData);
  });
}

async function collect(root) {
  const out = [];
  async function visit(dir) {
    for (const entry of await readdir(dir, { withFileTypes: true })) {
      const full = join(dir, entry.name);
      const rel = relative(root, full).replaceAll('\\', '/');
      if (entry.isDirectory()) {
        if (!SKIP_DIRS.has(entry.name)) await visit(full);
      } else if (entry.isFile() && !SKIP_FILES.has(entry.name) && !entry.name.endsWith('.pyc')) {
        out.push({ name: rel, data: await readFile(full) });
      }
    }
  }
  await visit(root);
  return out.sort((a, b) => a.name.localeCompare(b.name));
}

function zipStore(files, topdir) {
  const local = [], central = [];
  let offset = 0;
  for (const file of files) {
    const name = Buffer.from(`${topdir}/${file.name}`, 'utf8');
    const crc = crc32(file.data), size = file.data.length;
    const header = Buffer.alloc(30 + name.length);
    header.writeUInt32LE(0x04034b50, 0); header.writeUInt16LE(20, 4);
    header.writeUInt32LE(crc, 14); header.writeUInt32LE(size, 18); header.writeUInt32LE(size, 22);
    header.writeUInt16LE(name.length, 26); name.copy(header, 30);
    local.push(header, file.data);
    const record = Buffer.alloc(46 + name.length);
    record.writeUInt32LE(0x02014b50, 0); record.writeUInt16LE(20, 4); record.writeUInt16LE(20, 6);
    record.writeUInt32LE(crc, 16); record.writeUInt32LE(size, 20); record.writeUInt32LE(size, 24);
    record.writeUInt16LE(name.length, 28); record.writeUInt32LE(offset, 42); name.copy(record, 46);
    central.push(record);
    offset += header.length + size;
  }
  const dir = Buffer.concat(central), end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(files.length, 8); end.writeUInt16LE(files.length, 10);
  end.writeUInt32LE(dir.length, 12); end.writeUInt32LE(offset, 16);
  return Buffer.concat([...local, dir, end]);
}

function crc32(buffer) {
  let crc = 0xffffffff;
  for (const byte of buffer) {
    crc ^= byte;
    for (let i = 0; i < 8; i++) crc = (crc >>> 1) ^ (0xedb88320 & -(crc & 1));
  }
  return (crc ^ 0xffffffff) >>> 0;
}

main().catch((error) => { console.error(error.message); process.exit(1); });
