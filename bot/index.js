// GlukosMugg — bot for the on-mug glucose app.
//
// The bot only binds the mug, installs the device code and opens the settings page.
// The logins go from that page straight to the mug over Bluetooth; it never
// passes through this bot or any server.
import { readFileSync } from 'node:fs';
import { BubbleBot, InlineKeyboard } from '@jeejio-bubble/bot/sdk';
import PixelMugS1 from '@jeejio-bubble/bot/devices/pixelmug-s1';

const bot = new BubbleBot(requiredEnv('BOT_TOKEN'), {
  apiBaseUrl: process.env.BOT_API_BASE_URL,
  webAppDeviceAccess: 'any',
});
const mug = new PixelMugS1();
bot.registerDevices([mug]);

// The MPS package uploaded with scripts/upload-mps.mjs (BubbleBot /newMPS). Studio's own
// STUDIO_MPS_ID is "local-debug", which only exists inside a Studio run; the settings page needs
// the real ID so its Install/start button works while the computer is off. In a Studio run,
// /installMPY is still redirected to Studio's local upload whatever the ID.
const mpsId = process.env.GLUKOSMUGG_MPS_ID || '8808590337';
const mpsVersion = process.env.GLUKOSMUGG_MPS_VERSION
  || JSON.parse(readFileSync(new URL('../mpy/mps.json', import.meta.url), 'utf8')).version;
// The settings page is served from GitHub Pages (scripts/publish-settings-page.sh), not from
// the computer: it must open while the computer is off, and Bubble on Android 17 may not reach
// the local network at all. GLUKOSMUGG_SETTINGS_URL overrides it, e.g. with Studio's local URL.
const SETTINGS_PAGE = 'https://tommyeneroth.github.io/pixelmug-glucose-bot/settings/';
const settingsUrl = new URL(process.env.GLUKOSMUGG_SETTINGS_URL || SETTINGS_PAGE);
settingsUrl.searchParams.set('mps_id', mpsId);
settingsUrl.searchParams.set('mps_version', mpsVersion);
// Auto-start (firmware 142 and later, talEnableMPSAutoStart) is set for every version of the MPS
// ID: an empty version matches them all, so it keeps working after the next upload.
const AUTO_START_VERSION = '';

// Bot text in English, Swedish and Simplified Chinese; the chat language picks one.
const MESSAGES = {
  en: {
    help:
      'GlukosMugg shows your glucose graph (Dexcom Share, LibreLinkUp or Nightscout) on the PixelMug S1. The mug fetches the values itself, ' +
      'so no phone or computer has to stay on.\n\n' +
      '1. /bindPixelMug — bind your mug.\n' +
      '2. /installMPY — install the glucose app on the mug (it shows SETUP).\n' +
      '3. /settings — choose the source and enter its login. It goes straight to the mug over Bluetooth.\n\n' +
      'After /installMPY the mug starts the glucose app by itself whenever it is switched on (firmware 142 or later). ' +
      '/autostartOff turns that off, /autostart turns it on again.\n\n' +
      'Not a medical device: do not use it for treatment or dosing decisions. Values can be late or missing and the mug has no alarms, ' +
      'so your CGM app or receiver and its alarms always come first. Not affiliated with or endorsed by Dexcom, Inc., Abbott or Nightscout.',
    bind: 'Select the PixelMug S1 that should show your glucose.', bindButton: 'Bind PixelMug',
    settings: 'Glucose source and login, unit and target range for the mug. Sent over Bluetooth, straight to the mug, and stored only there. Not a medical device.',
    settingsButton: 'Open settings',
    bindFirst: 'Bind a PixelMug S1 before installing the glucose app.',
    busy: 'The mug is already installing the glucose app. Please wait.',
    timeout: 'The mug did not report back in time. Try /installMPY again.',
    installing: 'Installing the glucose app on the mug ⏳',
    already: 'The glucose app is already running on the mug ✅',
    accepted: 'The mug accepted the install. Waiting for it to start ⏳',
    rejected: 'The mug rejected the install (code {code}).', failed: 'Installation failed: {error}',
    running: 'The glucose app is running on the mug. Send /settings to enter the login.',
    installFail: 'Installing the glucose app failed. Try /installMPY again.',
    runFail: 'The glucose app failed to start. Try /installMPY again.',
    crashed: 'The mug app stopped with an error: {error}',
    autoOn: 'The mug now starts the glucose app by itself whenever it is switched on.',
    autoOff: 'Auto-start is off: after a restart, start the glucose app with /installMPY or the button on the settings page.',
    autoUnconfirmed: 'The mug did not confirm the auto-start setting. It needs firmware 142 or later (Bubble app → the mug → OTA).',
    autoFailed: 'Could not change auto-start: {error}',
  },
  sv: {
    help:
      'GlukosMugg visar din glukoskurva (Dexcom Share, LibreLinkUp eller Nightscout) på PixelMug S1. Muggen hämtar värdena själv, ' +
      'så ingen telefon eller dator behöver vara på.\n\n' +
      '1. /bindPixelMug — koppla din mugg.\n' +
      '2. /installMPY — installera glukosappen på muggen (den visar SETUP).\n' +
      '3. /settings — välj källa och fyll i inloggningen. Den går direkt till muggen via Bluetooth.\n\n' +
      'Efter /installMPY startar muggen glukosappen själv varje gång den slås på (firmware 142 eller senare). ' +
      '/autostartOff stänger av det, /autostart slår på det igen.\n\n' +
      'Ingen medicinteknisk produkt: använd den inte för beslut om behandling eller doser. Värdena kan vara sena eller saknas och ' +
      'muggen har inga larm, så din CGM-app eller mottagare och dess larm gäller alltid först. Inte ansluten till eller godkänd av Dexcom, Inc., Abbott eller Nightscout.',
    bind: 'Välj den PixelMug S1 som ska visa ditt glukos.', bindButton: 'Koppla PixelMug',
    settings: 'Glukoskälla och inloggning, enhet och målintervall för muggen. Skickas via Bluetooth direkt till muggen och sparas bara där. Ingen medicinteknisk produkt.',
    settingsButton: 'Öppna inställningar',
    bindFirst: 'Koppla en PixelMug S1 innan du installerar glukosappen.',
    busy: 'Muggen installerar redan glukosappen. Vänta lite.',
    timeout: 'Muggen svarade inte i tid. Prova /installMPY igen.',
    installing: 'Installerar glukosappen på muggen ⏳',
    already: 'Glukosappen körs redan på muggen ✅',
    accepted: 'Muggen tog emot installationen. Väntar på att den startar ⏳',
    rejected: 'Muggen nekade installationen (kod {code}).', failed: 'Installationen misslyckades: {error}',
    running: 'Glukosappen körs på muggen. Skicka /settings för att fylla i inloggningen.',
    installFail: 'Det gick inte att installera glukosappen. Prova /installMPY igen.',
    runFail: 'Glukosappen startade inte. Prova /installMPY igen.',
    crashed: 'Muggappen stannade med ett fel: {error}',
    autoOn: 'Muggen startar nu glukosappen själv varje gång den slås på.',
    autoOff: 'Autostart är av: efter en omstart startar du glukosappen med /installMPY eller knappen på inställningssidan.',
    autoUnconfirmed: 'Muggen bekräftade inte autostarten. Den kräver firmware 142 eller senare (Bubble-appen → muggen → OTA).',
    autoFailed: 'Det gick inte att ändra autostarten: {error}',
  },
  'zh-CN': {
    help:
      'GlukosMugg 在 PixelMug S1 上显示您的血糖曲线（Dexcom Share、LibreLinkUp 或 Nightscout）。杯子会自己获取数据，' +
      '无需让手机或电脑一直开着。\n\n' +
      '1. /bindPixelMug — 绑定您的杯子。\n' +
      '2. /installMPY — 在杯子上安装血糖应用（杯子会显示 SETUP）。\n' +
      '3. /settings — 选择数据来源并填写登录信息，通过蓝牙直接发送到杯子。\n\n' +
      '执行 /installMPY 后，杯子每次开机都会自动启动血糖应用（需要固件 142 或更高版本）。' +
      '/autostartOff 关闭此功能，/autostart 重新开启。\n\n' +
      '本产品不是医疗器械：请勿据此做出治疗或用药剂量决定。数值可能延迟或缺失，杯子也没有警报功能，' +
      '请始终以您的 CGM 应用或接收器及其警报为准。本应用与 Dexcom, Inc.、Abbott 或 Nightscout 无关联，也未获其认可。',
    bind: '请选择用于显示血糖的 PixelMug S1。', bindButton: '绑定 PixelMug',
    settings: '杯子的血糖来源和登录信息、单位和目标范围，通过蓝牙直接发送到杯子，仅保存在杯子上。本产品不是医疗器械。',
    settingsButton: '打开设置',
    bindFirst: '请先绑定 PixelMug S1，再安装血糖应用。',
    busy: '杯子正在安装血糖应用，请稍候。',
    timeout: '杯子未及时响应。请再次发送 /installMPY。',
    installing: '正在杯子上安装血糖应用 ⏳',
    already: '血糖应用已在杯子上运行 ✅',
    accepted: '杯子已接受安装，正在等待启动 ⏳',
    rejected: '杯子拒绝了安装（代码 {code}）。', failed: '安装失败：{error}',
    running: '血糖应用正在杯子上运行。发送 /settings 填写登录信息。',
    installFail: '血糖应用安装失败。请再次发送 /installMPY。',
    runFail: '血糖应用启动失败。请再次发送 /installMPY。',
    crashed: '杯子应用因错误停止：{error}',
    autoOn: '杯子现在每次开机都会自动启动血糖应用。',
    autoOff: '自动启动已关闭：重启后请用 /installMPY 或设置页面上的按钮启动血糖应用。',
    autoUnconfirmed: '杯子未确认自动启动设置。需要固件 142 或更高版本（Bubble 应用 → 杯子 → OTA）。',
    autoFailed: '无法更改自动启动：{error}',
  },
};

function localeOf(ctx) {
  const language = String(ctx?.chat?.language || ctx?.from?.language || '').toLowerCase();
  if (language.startsWith('zh')) return 'zh-CN';
  if (language.startsWith('sv')) return 'sv';
  return 'en';
}

function text(locale, key, vars = {}) {
  const template = MESSAGES[locale]?.[key] ?? MESSAGES.en[key] ?? key;
  return template.replace(/\{(\w+)\}/g, (_, name) => String(vars[name] ?? ''));
}

const pendingInstalls = new Map();

async function finishInstall(deviceId, message, started = false) {
  const pending = pendingInstalls.get(deviceId);
  if (!pending) return;
  pendingInstalls.delete(deviceId);
  clearTimeout(pending.timer);
  await pending.ctx.sendText(text(pending.locale, message.key, message.vars));
  // Once the app runs, let the mug start it by itself after a power cut or restart.
  if (started) await pending.ctx.sendText(text(pending.locale, await setAutoStart(pending.ctx, pending.device, true)));
}

// Turns the mug's auto-start of this MPS on or off; returns the key of the text to send.
async function setAutoStart(ctx, device, enable) {
  try {
    const response = await bot.callDevice(ctx.chat, device,
      mug.rpc.talEnableMPSAutoStart({ id: mpsId, version: AUTO_START_VERSION, enable }));
    const result = response?.tal?.result ?? response?.result ?? response;
    const value = result?.result?.value ?? result?.value ?? result?.return ?? result?.result ?? result;
    const ok = value === true || value === 1 || value === 'true' || value === '1';
    return ok ? (enable ? 'autoOn' : 'autoOff') : 'autoUnconfirmed';
  } catch (error) {
    console.error('auto-start:', error.message);
    return 'autoUnconfirmed';
  }
}

bot.on('device_notify', async (ctx) => {
  const deviceId = String(ctx.from?.id || '');
  for (const event of mug.parseNotify(ctx.tal?.notify || [])) {
    const value = event.params?.value;
    if (event.name === 'mpyVmError') {
      await finishInstall(deviceId, { key: 'crashed', vars: { error: typeof value === 'string' ? value : JSON.stringify(value) } });
    } else if (event.name === 'mpyVmEvent') {
      if (value === 'MPS_IS_RUNNING') await finishInstall(deviceId, { key: 'running' }, true);
      if (value === 'INSTALL_FAIL') await finishInstall(deviceId, { key: 'installFail' });
      if (value === 'RUNNING_FAIL') await finishInstall(deviceId, { key: 'runFail' });
    }
  }
});

bot.on('message:text', async (ctx) => {
  const locale = localeOf(ctx);
  const command = extractCommand(ctx.message?.content || ctx.message?.text || '');

  if (command === '/start' || command === '/help') {
    await ctx.sendText(text(locale, 'help'));
    return;
  }

  if (command === '/bindPixelMug') {
    await ctx.sendBindDevice({
      content: text(locale, 'bind'),
      actionButtonTitle: text(locale, 'bindButton'),
    });
    return;
  }

  if (command === '/settings') {
    // The mug's binding slot goes into the link, so the page can install/start the app and
    // connect over Bluetooth later even when this bot is not running.
    const link = new URL(settingsUrl);
    try {
      const [device] = await bot.getBoundDevices(ctx);
      const slot = device?.slotId || device?.raw?.slot?.id;
      if (slot) link.searchParams.set('slot', String(slot));
    } catch (error) {
      console.error('could not look up the bound mug:', error.message);
    }
    await ctx.sendKeyboard(text(locale, 'settings'),
      new InlineKeyboard().url(text(locale, 'settingsButton'), link.toString()));
    return;
  }

  if (command === '/autostart' || command === '/autostartOff') {
    const [device] = await bot.getBoundDevices(ctx);
    if (!device) {
      await ctx.sendBindDevice({ content: text(locale, 'bindFirst') });
      return;
    }
    await ctx.sendText(text(locale, await setAutoStart(ctx, device, command === '/autostart')));
    return;
  }

  if (command !== '/installMPY') return;

  const [device] = await bot.getBoundDevices(ctx);
  if (!device) {
    await ctx.sendBindDevice({ content: text(locale, 'bindFirst') });
    return;
  }
  const deviceId = String(device.deviceId);
  if (pendingInstalls.has(deviceId)) {
    await ctx.sendText(text(locale, 'busy'));
    return;
  }
  const pending = { ctx, locale, device };
  pendingInstalls.set(deviceId, pending);
  pending.timer = setTimeout(() => {
    finishInstall(deviceId, { key: 'timeout' }).catch(console.error);
  }, 120000);
  pending.timer.unref?.();

  try {
    await ctx.sendText(text(locale, 'installing'));
    // Studio intercepts this RPC for local runs; cloud deployments use the uploaded MPS.
    const response = await bot.callDevice(ctx.chat, device, mug.rpc.talMpyExecOneScript({ id: mpsId, version: mpsVersion }));
    if (pendingInstalls.get(deviceId) !== pending) return;
    const result = response.tal?.result;
    const value = result?.result ?? result;
    const code = Number(value?.value ?? value?.return ?? value);
    if (code === 264) {
      await finishInstall(deviceId, { key: 'already' }, true);
    } else if ([260, 261, 262, 263, 265].includes(code)) {
      await ctx.sendText(text(locale, 'accepted'));
    } else {
      await finishInstall(deviceId, { key: 'rejected', vars: { code } });
    }
  } catch (error) {
    if (pendingInstalls.get(deviceId) === pending) await finishInstall(deviceId, { key: 'failed', vars: { error: error.message } });
  }
});

bot.on('error', (ctx) => console.error(ctx.error.message));

await bot.setCommands([
  { command: 'help', description: 'What GlukosMugg does', descTranslations: { en: 'What GlukosMugg does', 'zh-CN': 'GlukosMugg 简介' } },
  { command: 'bindPixelMug', description: 'Bind your PixelMug S1', descTranslations: { en: 'Bind your PixelMug S1', 'zh-CN': '绑定 PixelMug S1' } },
  { command: 'installMPY', description: 'Install the glucose app on the mug', descTranslations: { en: 'Install the glucose app on the mug', 'zh-CN': '在杯子上安装血糖应用' } },
  { command: 'settings', description: 'Glucose source, unit and range', descTranslations: { en: 'Glucose source, unit and range', 'zh-CN': '血糖来源、单位和范围' } },
  { command: 'autostart', description: 'Start the app by itself when the mug is switched on', descTranslations: { en: 'Start the app by itself when the mug is switched on', 'zh-CN': '杯子开机时自动启动应用' } },
  { command: 'autostartOff', description: 'Turn auto-start off', descTranslations: { en: 'Turn auto-start off', 'zh-CN': '关闭自动启动' } },
]);
await bot.start();

function requiredEnv(name) {
  const value = process.env[name];
  if (!value) throw new Error(`Missing required environment variable: ${name}`);
  return value;
}

function extractCommand(value) {
  const match = String(value || '').trim().match(/\/[a-zA-Z0-9_-]+(?:@[a-zA-Z0-9_-]+)?/);
  return match ? match[0].split('@')[0] : '';
}
