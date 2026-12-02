// GlukosMugg settings — runs inside the Bubble App. Sends the Dexcom Share login, unit and
// target range straight to the mug over Bluetooth (BleAppService "GlukosMugg", config
// "settings"). Nothing is stored here and nothing goes through a server.
import { BubbleWebApp } from '@jeejio-bubble/bot/sdk/WebApp.js';
import { BleAppClient } from '@jeejio-bubble/bot/sdk/BleAppClient.js';
import mpsMeta from '../mpy/mps.json';

const APP_ID = 'GlukosMugg';
const MPS = { id: '8808590337', version: mpsMeta.version };   // BubbleBot /newMPS
const MGDL_PER_MMOL = 18.0182;

// ------------------------------------------------------------------ text
const TEXT = {
  en: {
    eyebrow: 'GLUKOSMUGG', title: 'Settings', mug: 'Mug', notConnected: 'Not connected',
    connect: 'Connect to the mug', reconnect: 'Connect again', install: 'Install or start the app on the mug',
    dexcom: 'Dexcom Share',
    dexcomHint: 'The login you use in the Dexcom app (the sharing account, not a follower). It is sent over Bluetooth straight to the mug and stored only there.',
    username: 'Username or e-mail', password: 'Password',
    keep: 'Leave a field empty to keep what the mug already has.',
    region: 'Region', regionEu: 'Outside the US (EU)', regionUs: 'USA',
    display: 'On the mug', unit: 'Unit', low: 'Low', high: 'High',
    rangeHint: 'The face, the colour of the number and the bars follow this range.',
    save: 'Save on the mug', forget: 'Remove the login from the mug',
    foot: 'Not a medical device. Your CGM app or receiver and its alarms always come first.',
    connecting: 'Connecting over Bluetooth…', connected: 'Connected',
    noDevice: 'Bind your mug first: send /bindPixelMug to the bot.',
    disconnected: 'Bluetooth disconnected.',
    notInstalled: 'Could not reach the app on the mug. Tap “Install or start the app on the mug”, wait until the mug shows SETUP or the graph, then connect.',
    installing: 'Asking the mug to install or start the app…', installStarted: 'Starting the app on the mug. When it shows SETUP or the graph, connect if you want to change settings.',
    installRunning: 'The app is already running on the mug.', installRejected: 'The mug did not accept the install.',
    restartHint: 'After a power cut the mug shows its clock. To start GlukosMugg again without the phone, swipe across the touch area below the display until the Python icon appears, then press and hold the touch area below the small blinking triangle until the app starts. The button above does the same from the phone.',
    noMps: 'This page was opened without install details. Use /settings in the bot chat.',
    stSetup: 'No login yet', stLogin: 'Logging in to Dexcom…', stOk: 'Showing glucose',
    stAuth: 'Dexcom rejected the login', stError: 'Cannot reach Dexcom',
    sending: 'Sending to the mug…', saved: 'Saved on the mug. Testing the login…',
    loginOk: 'Logged in. The mug shows your glucose now.',
    loginAuth: 'Dexcom rejected the username or password. The mug stops trying until you save new ones.',
    loginError: 'Saved, but Dexcom could not be reached yet. The mug keeps trying.',
    rejected: 'The mug rejected the settings: ', needLogin: 'Enter your Dexcom username and password.',
    badRange: 'Check the range: low must be below high.', forgotten: 'The login was removed from the mug.',
    confirmForget: 'Remove the Dexcom login from the mug?', ago: 'min ago', now: 'just now',
    safetyTitle: 'Safety and privacy',
    safety1: 'GlukosMugg is not a medical device. Do not use it for diagnosis or treatment, or to decide on insulin, food or other doses. Your CGM app or receiver and its alarms always come first.',
    safety2: 'Values can be late, missing or wrong: Dexcom Share uploads with a delay, and the mug depends on Wi-Fi and on Dexcom\'s servers. The mug has no alarms.',
    safety3: 'Not made by, affiliated with or endorsed by Dexcom, Inc. Dexcom and Dexcom Share are trademarks of Dexcom, Inc. The mug uses the Dexcom Share service, which can change or stop working at any time.',
    safety4: 'Your login is sent over Bluetooth to the mug and stored there unencrypted, and the mug talks directly to Dexcom. This page does not store your login or send it anywhere except the mug. Remove the login before you give the mug away.',
    safety5: 'Provided as is, without warranty. Use at your own risk.',
    connectFailed: 'Bluetooth connection to the mug failed. Make sure the mug is on and near the phone, then try again.',
    bleTimeout: 'The mug did not answer over Bluetooth. Try again.',
    deviceTimeout: 'The mug did not answer. Check that it is on and connected to Wi-Fi, then try again.',
    openInBubble: 'Open this page from the Open settings button in the bot chat in the Bubble app.',
    mugError: 'The mug reported an error. Try again.',
    seeThrough: 'See-through behind the number',
    seeHint: 'How much of the graph shows behind the face and number: 0 % is a black panel, 100 % no panel.',
    night: 'Night mode', nightOn: 'On', nightOff: 'Off', nightFrom: 'Night from', nightTo: 'Until',
    nightBright: 'Brightness at night', nightDark: '0 % (dark)', nightClock: 'Clock at night',
    nightHint: 'At night the mug dims its display to this brightness. With the clock on it shows the time with the glucose value under it; with it off, the graph stays and the face moves slower and yawns now and then. It uses this phone’s time zone, sent when you save.',
  },
  sv: {
    eyebrow: 'GLUKOSMUGG', title: 'Inställningar', mug: 'Mugg', notConnected: 'Inte ansluten',
    connect: 'Anslut till muggen', reconnect: 'Anslut igen', install: 'Installera eller starta appen på muggen',
    dexcom: 'Dexcom Share',
    dexcomHint: 'Inloggningen du använder i Dexcom-appen (kontot som delar, inte en följare). Den skickas via Bluetooth direkt till muggen och sparas bara där.',
    username: 'Användarnamn eller e-post', password: 'Lösenord',
    keep: 'Lämna ett fält tomt för att behålla det muggen redan har.',
    region: 'Region', regionEu: 'Utanför USA (EU)', regionUs: 'USA',
    display: 'På muggen', unit: 'Enhet', low: 'Låg', high: 'Hög',
    rangeHint: 'Ansiktet, sifferfärgen och staplarna följer det här intervallet.',
    save: 'Spara på muggen', forget: 'Ta bort inloggningen från muggen',
    foot: 'Ingen medicinteknisk produkt. Din CGM-app eller mottagare och dess larm gäller alltid först.',
    connecting: 'Ansluter via Bluetooth…', connected: 'Ansluten',
    noDevice: 'Koppla muggen först: skicka /bindPixelMug till boten.',
    disconnected: 'Bluetooth kopplades från.',
    notInstalled: 'Hittar inte appen på muggen. Tryck ”Installera eller starta appen på muggen”, vänta tills muggen visar SETUP eller kurvan och anslut sedan.',
    installing: 'Ber muggen installera eller starta appen…', installStarted: 'Startar appen på muggen. När den visar SETUP eller kurvan kan du ansluta om du vill ändra inställningar.',
    installRunning: 'Appen körs redan på muggen.', installRejected: 'Muggen tog inte emot installationen.',
    restartHint: 'Efter ett strömavbrott visar muggen klockan. För att starta GlukosMugg igen utan telefonen sveper du över touchytan under displayen tills Python-ikonen syns. Håll sedan inne touchytan under den lilla blinkande triangeln tills appen startar. Knappen ovan gör samma sak från telefonen.',
    noMps: 'Sidan öppnades utan installationsuppgifter. Använd /settings i chatten med boten.',
    stSetup: 'Ingen inloggning ännu', stLogin: 'Loggar in hos Dexcom…', stOk: 'Visar glukos',
    stAuth: 'Dexcom nekade inloggningen', stError: 'Når inte Dexcom',
    sending: 'Skickar till muggen…', saved: 'Sparat på muggen. Provar inloggningen…',
    loginOk: 'Inloggad. Muggen visar ditt glukos nu.',
    loginAuth: 'Dexcom nekade användarnamnet eller lösenordet. Muggen slutar försöka tills du sparar nya.',
    loginError: 'Sparat, men Dexcom gick inte att nå än. Muggen fortsätter försöka.',
    rejected: 'Muggen nekade inställningarna: ', needLogin: 'Fyll i användarnamn och lösenord för Dexcom.',
    badRange: 'Kontrollera intervallet: låg måste vara under hög.', forgotten: 'Inloggningen togs bort från muggen.',
    confirmForget: 'Ta bort Dexcom-inloggningen från muggen?', ago: 'min sedan', now: 'nyss',
    safetyTitle: 'Säkerhet och integritet',
    safety1: 'GlukosMugg är ingen medicinteknisk produkt. Använd den inte för diagnos eller behandling, eller för att bestämma doser av insulin, mat eller annat. Din CGM-app eller mottagare och dess larm gäller alltid först.',
    safety2: 'Värdena kan vara sena, saknas eller vara fel: Dexcom Share laddar upp med fördröjning, och muggen är beroende av wifi och av Dexcoms servrar. Muggen har inga larm.',
    safety3: 'Inte gjord av, ansluten till eller godkänd av Dexcom, Inc. Dexcom och Dexcom Share är varumärken som tillhör Dexcom, Inc. Muggen använder tjänsten Dexcom Share, som kan ändras eller sluta fungera när som helst.',
    safety4: 'Din inloggning skickas via Bluetooth till muggen och sparas där okrypterad, och muggen pratar direkt med Dexcom. Sidan sparar inte inloggningen och skickar den ingen annanstans än till muggen. Ta bort inloggningen innan du ger bort muggen.',
    safety5: 'Levereras i befintligt skick, utan garantier. Används på egen risk.',
    connectFailed: 'Bluetooth-anslutningen till muggen misslyckades. Kontrollera att muggen är på och nära telefonen och försök igen.',
    bleTimeout: 'Muggen svarade inte via Bluetooth. Försök igen.',
    deviceTimeout: 'Muggen svarade inte. Kontrollera att den är på och ansluten till wifi och försök igen.',
    openInBubble: 'Öppna sidan med knappen Öppna inställningar i chatten med boten i Bubble-appen.',
    mugError: 'Muggen rapporterade ett fel. Försök igen.',
    seeThrough: 'Genomskinlighet bakom siffran',
    seeHint: 'Hur mycket av kurvan som syns bakom ansiktet och siffran: 0 % är en svart platta, 100 % ingen platta.',
    night: 'Nattläge', nightOn: 'På', nightOff: 'Av', nightFrom: 'Natt från', nightTo: 'Till',
    nightBright: 'Ljusstyrka på natten', nightDark: '0 % (mörk)', nightClock: 'Klocka på natten',
    nightHint: 'På natten dämpar muggen displayen till den här ljusstyrkan. Med klockan på visar den tiden med glukosvärdet under; med den av står grafen kvar och ansiktet rör sig långsammare och gäspar ibland. Den använder telefonens tidszon, som skickas när du sparar.',
  },
  zh: {
    eyebrow: 'GLUKOSMUGG', title: '设置', mug: '杯子', notConnected: '未连接',
    connect: '连接杯子', reconnect: '重新连接', install: '在杯子上安装或启动应用',
    dexcom: 'Dexcom Share',
    dexcomHint: '填写您在 Dexcom 应用中使用的登录信息（分享数据的账号，而非关注者账号）。信息通过蓝牙直接发送到杯子，仅保存在杯子上。',
    username: '用户名或电子邮箱', password: '密码',
    keep: '留空即保留杯子上已有的信息。',
    region: '地区', regionEu: '美国以外（欧盟服务器）', regionUs: '美国',
    display: '杯子显示', unit: '单位', low: '下限', high: '上限',
    rangeHint: '表情、数字颜色和柱状图都按此范围显示。',
    save: '保存到杯子', forget: '从杯子上删除登录信息',
    foot: '本产品不是医疗器械。请始终以您的 CGM 应用或接收器及其警报为准。',
    connecting: '正在通过蓝牙连接…', connected: '已连接',
    noDevice: '请先绑定杯子：向机器人发送 /bindPixelMug。',
    disconnected: '蓝牙已断开。',
    notInstalled: '未找到杯子上的应用。请点击“在杯子上安装或启动应用”，等杯子显示 SETUP 或曲线后再连接。',
    installing: '正在请求杯子安装或启动应用…', installStarted: '正在杯子上启动应用。杯子显示 SETUP 或曲线后，如需修改设置即可连接。',
    installRunning: '应用已在杯子上运行。', installRejected: '杯子未接受安装请求。',
    restartHint: '断电后杯子会显示时钟。如需不用手机重新启动 GlukosMugg：在屏幕下方的触摸区域滑动，直到出现 Python 图标，然后长按闪烁的小三角形下方的触摸区域，直到应用启动。上方按钮可在手机上完成同样的操作。',
    noMps: '此页面缺少安装信息。请在机器人聊天中使用 /settings 打开。',
    stSetup: '尚未登录', stLogin: '正在登录 Dexcom…', stOk: '正在显示血糖',
    stAuth: 'Dexcom 拒绝了登录', stError: '无法连接 Dexcom',
    sending: '正在发送到杯子…', saved: '已保存到杯子，正在测试登录…',
    loginOk: '登录成功，杯子正在显示您的血糖。',
    loginAuth: 'Dexcom 拒绝了用户名或密码。在您保存新的登录信息之前，杯子不会再尝试。',
    loginError: '已保存，但暂时无法连接 Dexcom。杯子会继续重试。',
    rejected: '杯子拒绝了设置：', needLogin: '请输入 Dexcom 用户名和密码。',
    badRange: '请检查范围：下限必须低于上限。', forgotten: '已从杯子上删除登录信息。',
    confirmForget: '要从杯子上删除 Dexcom 登录信息吗？', ago: '分钟前', now: '刚刚',
    safetyTitle: '安全与隐私',
    safety1: 'GlukosMugg 不是医疗器械。请勿将其用于诊断或治疗，也不要据此决定胰岛素剂量、饮食或其他用药。请始终以您的 CGM 应用或接收器及其警报为准。',
    safety2: '显示的数值可能延迟、缺失或不准确：Dexcom Share 的数据上传存在延迟，杯子还依赖 Wi-Fi 和 Dexcom 的服务器。杯子没有任何警报功能。',
    safety3: '本应用并非由 Dexcom, Inc. 开发，与其无关联，也未获其认可。Dexcom 和 Dexcom Share 是 Dexcom, Inc. 的商标。杯子使用 Dexcom Share 服务，该服务可能随时变更或停止。',
    safety4: '您的登录信息通过蓝牙发送到杯子，并以未加密的形式保存在杯子上；杯子直接与 Dexcom 通信。本页面不会保存您的登录信息，也不会将其发送到杯子以外的任何地方。将杯子转送他人之前，请先删除登录信息。',
    safety5: '本应用按“现状”提供，不作任何担保，使用风险由您自行承担。',
    connectFailed: '与杯子的蓝牙连接失败。请确认杯子已开机并靠近手机，然后重试。',
    bleTimeout: '杯子未通过蓝牙响应，请重试。',
    deviceTimeout: '杯子没有响应。请确认杯子已开机并已连接 Wi-Fi，然后重试。',
    openInBubble: '请在 Bubble 应用中，通过机器人聊天里的“打开设置”按钮打开此页面。',
    mugError: '杯子报告了一个错误，请重试。',
    seeThrough: '数字背景透明度',
    seeHint: '表情和数字后面显示多少曲线：0% 为黑色背景，100% 为无背景。',
    night: '夜间模式', nightOn: '开启', nightOff: '关闭', nightFrom: '夜间开始', nightTo: '结束',
    nightBright: '夜间亮度', nightDark: '0%（熄屏）', nightClock: '夜间时钟',
    nightHint: '夜间杯子会把屏幕调到此亮度。开启时钟时显示时间，下方是血糖值；关闭时保留曲线，表情动作变慢并偶尔打哈欠。使用本手机的时区，保存时发送。',
  },
};
// Bubble tells the page its UI language through the JeeWeb bridge; fall back to the phone's.
// Bubble itself only comes in a few languages, so a Swedish phone often runs Bubble in English:
// Chinese follows Bubble, Swedish follows Bubble or the phone, everything else is English.
const bubbleLang = String(globalThis.JeeWeb?.Language || '').toLowerCase();
const phoneLangs = (navigator.languages?.length ? navigator.languages : [navigator.language || ''])
  .map((l) => String(l).toLowerCase());
const forced = new URLSearchParams(globalThis.location.search).get('lang');   // ?lang=sv for testing
const lang = forced in TEXT ? forced
  : bubbleLang.startsWith('zh') || (!bubbleLang && phoneLangs[0].startsWith('zh')) ? 'zh'
  : bubbleLang.startsWith('sv') || phoneLangs[0].startsWith('sv') ? 'sv'
  : 'en';
const t = (key) => TEXT[lang][key] ?? TEXT.en[key] ?? key;
document.documentElement.lang = lang === 'zh' ? 'zh-CN' : lang;
for (const el of document.querySelectorAll('[data-t]')) el.textContent = t(el.dataset.t);

// ------------------------------------------------------------------ elements
const $ = (sel) => document.querySelector(sel);
const connectBtn = $('#connect');
const installBtn = $('#install');
const form = $('#form');
const fields = $('#fields');
const saveBtn = $('#save');
const forgetBtn = $('#forget');
const statusEl = $('#status');
const mugLine = $('#mug-line');
const dot = $('#dot');
const readingEl = $('#reading');
const keepHint = $('#keep');
const unitSel = form.elements.unit;

const params = new URLSearchParams(globalThis.location.search);
// The uploaded MPS package (scripts/upload-mps.mjs). Links from a Studio test run carry the
// placeholder "local-debug", which does not exist in the cloud, so they fall back to the real one.
const urlMps = params.get('mps_id');
// For our own MPS ID the page's built-in version wins, so buttons sent before an upload still
// fetch the newest package; a link for another MPS ID keeps the version it names.
const defaultMpsId = import.meta.env.VITE_MPS_ID || MPS.id;
const useUrlMps = Boolean(urlMps) && urlMps !== 'local-debug' && urlMps !== defaultMpsId;
const mpsId = useUrlMps ? urlMps : defaultMpsId;
const mpsVersion = (useUrlMps && params.get('mps_version')) || import.meta.env.VITE_MPS_VERSION || MPS.version;

let webapp;
let client;
let current = null;          // last state from the mug
let awaitingLogin = false;   // true between a save and the mug's first fetch result
let shownUnit = 'mmol';      // unit the low/high inputs are currently written in

function say(text, kind = '') {
  statusEl.textContent = text;
  statusEl.className = 'status' + (kind ? ' ' + kind : '');
}

// ------------------------------------------------------------------ units
const toUnit = (mgdl, unit) => (unit === 'mgdl' ? Math.round(mgdl) : Math.round((mgdl / MGDL_PER_MMOL) * 10) / 10);
const toMgdl = (v, unit) => (unit === 'mgdl' ? v : v * MGDL_PER_MMOL);
function setRange(lowMgdl, highMgdl, unit) {
  shownUnit = unit;
  unitSel.value = unit;
  const step = unit === 'mgdl' ? '1' : '0.1';
  form.elements.low.step = step;
  form.elements.high.step = step;
  form.elements.low.value = toUnit(lowMgdl, unit);
  form.elements.high.value = toUnit(highMgdl, unit);
}
unitSel.onchange = () => {
  const low = toMgdl(Number(form.elements.low.value), shownUnit);
  const high = toMgdl(Number(form.elements.high.value), shownUnit);
  setRange(low, high, unitSel.value);
};
setRange(70, 180, 'mmol');

// ------------------------------------------------------------------ state from the mug
function render(state) {
  current = state;
  const st = { setup: 'stSetup', login: 'stLogin', ok: 'stOk', auth: 'stAuth', error: 'stError' }[state.status] || 'connected';
  mugLine.textContent = `${t('connected')} · ${t(st)}${state.user ? ' · ' + state.user : ''}`;
  keepHint.hidden = !state.configured;
  forgetBtn.hidden = !state.configured;
  if (!form.dataset.filled) {
    form.elements.region.value = state.region || 'eu';
    setRange(state.low ?? 70, state.high ?? 180, state.unit || 'mmol');
    form.elements.seeThrough.value = String(Math.round((state.seeThrough ?? 40) / 10) * 10);
    const [nightOn = true, nightStart = 22 * 60, nightEnd = 7 * 60, nightBright = 40, nightClock = true] = Array.isArray(state.night) ? state.night : [];
    form.elements.night.value = nightOn ? 'on' : 'off';             // 1/0 (true/false before 1.6)
    form.elements.nightStart.value = hhmm(nightStart);
    form.elements.nightEnd.value = hhmm(nightEnd);
    form.elements.nightBright.value = String(Math.round(nightBright / 10) * 10);
    form.elements.nightClock.value = nightClock ? 'on' : 'off';
    form.dataset.filled = '1';
  }
  if (typeof state.mgdl === 'number') {
    const unit = state.unit || 'mmol';
    const v = unit === 'mgdl' ? Math.round(state.mgdl) : (state.mgdl / MGDL_PER_MMOL).toFixed(1);
    const age = state.ageMin == null ? '' : state.ageMin < 1 ? t('now') : `${state.ageMin} ${t('ago')}`;
    readingEl.innerHTML = '';
    readingEl.append(String(v).replace('.', lang === 'sv' ? ',' : '.'));
    const small = document.createElement('small');
    small.textContent = `${unit === 'mgdl' ? 'mg/dL' : 'mmol/L'}${age ? ' · ' + age : ''}`;
    readingEl.append(small);
    readingEl.className = 'reading' + (state.stale ? ' stale' : state.mgdl < state.low ? ' low' : state.mgdl > state.high ? ' high' : '');
    readingEl.hidden = false;
  } else {
    readingEl.hidden = true;
  }
  if (awaitingLogin && state.status !== 'login') {
    awaitingLogin = false;
    saveBtn.disabled = false;
    if (state.status === 'ok') say(t('loginOk'), 'ok');
    else if (state.status === 'auth') say(t('loginAuth'), 'err');
    else say(t('loginError'), 'err');
  }
}

function setConnected(on) {
  dot.classList.toggle('on', on);
  fields.disabled = !on;
  connectBtn.disabled = on;
  connectBtn.textContent = on ? t('connected') : client ? t('reconnect') : t('connect');
  if (!on) mugLine.textContent = t('notConnected');
}


// ------------------------------------------------------------------ the mug
// Asking which mug is bound goes through the bot (system.getDevices). Device calls and Bluetooth
// only need the binding's slot ID, so the page also takes it from its link (?slot=, added by the
// bot) or from the last successful lookup. That way Install/start and Connect work while no bot
// is running at all.
const DEVICE_KEY = 'glukosmugg.device';
function rememberedDevice() {
  const slot = params.get('slot');
  if (slot) return { slotId: slot, talId: 'PixelMugS1', name: 'PixelMug' };
  try { return JSON.parse(localStorage.getItem(DEVICE_KEY) || 'null'); } catch { return null; }
}
async function findMug() {
  webapp ||= new BubbleWebApp();
  try {
    const devices = await webapp.getDevices({ timeoutMillis: 6000, timeout: 6000 });
    const device = devices[0];
    if (device) {
      try {
        localStorage.setItem(DEVICE_KEY, JSON.stringify({
          slotId: device.slotId || device.raw?.slot?.id, talId: device.talId, name: device.name,
        }));
      } catch { /* storage may be unavailable */ }
      return device;
    }
  } catch { /* no bot running: fall back below */ }
  const known = rememberedDevice();
  if (known?.slotId) return known;
  throw new Error(t('noDevice'));
}

// Errors from the Bubble SDK arrive in English ("BLE disconnected", "Device call timed out: …").
// Show the page's own text for the ones we know; anything else is passed through.
function friendly(error) {
  const message = error instanceof Error ? error.message : String(error ?? '');
  if (/JeeWeb\.\w+ is not available/.test(message)) return t('openInBubble');
  if (/BLE (disconnected|closed|idle)/i.test(message)) return t('disconnected');
  if (/BLE (connect failed|failed)|BLE data error|BLE write failed/i.test(message)) return t('connectFailed');
  if (/BLE (ready|response) timed out|Empty BLE app response|Stale BLE app response/i.test(message)) return t('bleTimeout');
  if (/BLE app (mismatch|protocol mismatch|session is not ready)/i.test(message)) return t('notInstalled');
  if (/Device call timed out|WebApp request timed out/i.test(message)) return t('deviceTimeout');
  if (/Device RPC (failed|response is missing)/i.test(message)) return t('mugError');
  return message;
}

// ------------------------------------------------------------------ connect
connectBtn.onclick = async () => {
  connectBtn.disabled = true;
  say(t('connecting'));
  try {
    const device = await findMug();
    client?.close();
    client = new BleAppClient(webapp.ble, { appId: APP_ID });
    client.on('state', render);
    client.on('event', (event) => {
      if (event.name !== 'settings') return;
      if (event.event === 'configApplied') say(t('saved'));
      if (event.event === 'configError') {
        awaitingLogin = false;
        saveBtn.disabled = false;
        say(t('rejected') + (event.error || ''), 'err');
      }
    });
    client.on('connectionState', (event) => {
      if (event.connection === 'disconnected' || event.connection === 'failed') {
        setConnected(false);
        say(event.connection === 'failed' ? t('connectFailed') : t('disconnected'), 'err');
      }
    });
    try {
      await client.connect(device);
    } catch (error) {
      throw new Error(t('notInstalled'));
    }
    setConnected(true);
    say('');
    render(await client.requestSnapshot());
  } catch (error) {
    setConnected(false);
    say(friendly(error), 'err');
  }
};

// ------------------------------------------------------------------ install
installBtn.onclick = async () => {
  installBtn.disabled = true;
  say(t('installing'));
  try {
    if (!mpsId || !mpsVersion) throw new Error(t('noMps'));
    const device = await findMug();
    const response = await webapp.callDevice(device, {
      method: 'talMpyExecOneScript',
      params: { id: mpsId, version: mpsVersion },
    });
    const code = execCode(response);
    if (code === 264) say(t('installRunning'), 'ok');
    else if ([260, 261, 262, 263, 265].includes(code)) say(t('installStarted'));
    else throw new Error(t('installRejected'));
  } catch (error) {
    say(friendly(error), 'err');
  } finally {
    installBtn.disabled = false;
  }
};

function execCode(response) {
  const result = response?.result;
  const value = result && typeof result === 'object'
    ? result.value ?? result.result?.value ?? result.result
    : result ?? response?.value;
  const code = Number(value);
  return Number.isFinite(code) ? code : Number(response?.code);
}

// ------------------------------------------------------------------ save / forget
// Night hours travel as minutes since local midnight; the form shows them as HH:MM.
const hhmm = (m) => `${String(Math.floor(m / 60)).padStart(2, '0')}:${String(m % 60).padStart(2, '0')}`;
function minutes(value, fallback) {
  const match = /^(\d{1,2}):(\d{2})/.exec(String(value || ''));
  return match ? (Number(match[1]) % 24) * 60 + (Number(match[2]) % 60) : fallback;
}

// The phone's time zone for night mode: standard and summer offsets in minutes east of UTC, and
// which summer-time rule the mug should apply. Zones outside Europe and North America get a
// fixed offset (today's), which is right until their clocks change.
function timeZone() {
  const year = new Date().getFullYear();
  const jan = -new Date(year, 0, 1).getTimezoneOffset();
  const jul = -new Date(year, 6, 1).getTimezoneOffset();
  const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
  const rule = jan === jul ? 'none' : zone.startsWith('Europe/') ? 'eu' : zone.startsWith('America/') ? 'us' : 'none';
  if (rule === 'none') {
    const now = -new Date().getTimezoneOffset();
    return { std: now, dst: now, rule };
  }
  return { std: Math.min(jan, jul), dst: Math.max(jan, jul), rule };
}

form.onsubmit = async (event) => {
  event.preventDefault();
  const data = new FormData(form);
  const username = String(data.get('username') || '').trim();
  const password = String(data.get('password') || '');
  if (!current?.configured && (!username || !password)) return say(t('needLogin'), 'err');
  const unit = String(data.get('unit'));
  const low = Math.round(toMgdl(Number(data.get('low')), unit));
  const high = Math.round(toMgdl(Number(data.get('high')), unit));
  if (!(low >= 40 && high <= 400 && low < high)) return say(t('badRange'), 'err');

  const seeThrough = Number(data.get('seeThrough'));
  const night = data.get('night') !== 'off';
  const nightStart = minutes(data.get('nightStart'), 22 * 60);
  const nightEnd = minutes(data.get('nightEnd'), 7 * 60);
  const nightBright = Number(data.get('nightBright'));
  const nightClock = data.get('nightClock') !== 'off';
  const settings = {
    region: String(data.get('region')), unit, low, high, seeThrough,
    night, nightStart, nightEnd, nightBright, nightClock, tz: timeZone(),
  };
  if (username) settings.username = username;
  if (password) settings.password = password;

  saveBtn.disabled = true;
  awaitingLogin = true;
  say(t('sending'));
  try {
    await client.setConfig('settings', settings);
    form.elements.password.value = '';
  } catch (error) {
    awaitingLogin = false;
    saveBtn.disabled = false;
    say(friendly(error), 'err');
  }
};

forgetBtn.onclick = async () => {
  if (!confirm(t('confirmForget'))) return;
  try {
    await client.command('forget', {});
    form.elements.username.value = '';
    form.elements.password.value = '';
    say(t('forgotten'), 'ok');
    render(await client.requestSnapshot());
  } catch (error) {
    say(friendly(error), 'err');
  }
};

connectBtn.disabled = false;
window.addEventListener('pagehide', () => {
  client?.close();
  webapp?.stop();
});
