// The settings page's contact line, from an answer shaped as the Bluetooth library gives it:
// the mug's own answer sits in `result`. With the library installed (npm --prefix webapp install)
// the answer goes through the real client.
//   node tests/check-contact.mjs        (part of npm test)
import assert from 'node:assert';
import { existsSync, readFileSync } from 'node:fs';

const src = readFileSync(new URL('../webapp/main.js', import.meta.url), 'utf8');
const TEXT = new Function(`return ${src.match(/const TEXT = (\{[\s\S]*?\n\});/)[1]}`)();
const body = src.match(/async function showContact\(\) \{[\s\S]*?\n\}/)[0];
const lib = new URL('../webapp/node_modules/@jeejio-bubble/bot/sdk/BleAppClient.js', import.meta.url);

async function line(reply) {
  let client = { command: async () => { if (!reply) throw new Error('unknown'); return { ok: true, result: reply }; } };
  if (existsSync(lib)) {
    const { BleAppClient } = await import(lib);
    const ble = {
      state: 'ready', onData() {}, onState() {}, onSimpleData() {}, off() {}, connect: async () => ({}),
      send: async (device, m) => ({ message: m.t === 'hello'
        ? { t: 'hello', ok: true, v: 1, session: 's', app: 'GlukosMugg' }
        : { t: 'res', id: m.id, session: 's', ok: Boolean(reply), result: reply, error: reply ? undefined : 'unknown' } }),
    };
    client = new BleAppClient(ble, { appId: 'GlukosMugg' });
    await client.connect({ id: 1 });
  }
  const el = {};
  await new Function('client', 'contactEl', 't', 'lang', `${body}; return showContact();`)(client, el, (key) => TEXT.en[key], 'en');
  client.close?.();
  return el.hidden ? null : el.textContent;
}

assert.equal(await line({ n: [310, 62, 2, 0, 0, 0, 12, -62, 14] }), 'Contact since the start (5 h 10 min): 62 answers · '
  + '2 failed (no answer 2) · longest wait for a new value 12 min · Wi-Fi -62 dBm (good) · the mug’s clock is 14 s fast (corrected)');
assert.match(await line({ n: [3, 1, 0, 0, 0, 0, 0, null, null] }), /1 answers · 0 failed · longest wait for a new value 0 min$/);
const from = new Date(2026, 11, 22, 14, 5).getTime() / 60000;
assert.match(await line({ n: [2007, 431, 0, 0, 0, 0, 36, -67, 0, from, 13] }),
  /longest wait for a new value 36 min \(Dec 22.* 14:05–14:41, times asked: 13\) · Wi-Fi/);
assert.match(await line({ n: [60, 12, 0, 0, 0, 0, 6, -67, 0, from, 1] }), /new value 6 min · Wi-Fi/);     // a normal wait
assert.equal(await line({ n: null }), null);
assert.equal(await line(null), null);        // an older version on the mug
console.log('contact line ok');
process.exit(0);
