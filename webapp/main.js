// GlukosMugg settings — runs inside the Bubble App. Sends the glucose sources (Dexcom Share,
// LibreLinkUp or Nightscout, for one or two people), unit and target range straight to the mug
// over Bluetooth (BleAppService "GlukosMugg", config "settings"). Nothing but the weather
// place's name is stored here (on the phone), and nothing goes through a server; the place
// search asks Open-Meteo's geocoding directly.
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
    source: 'Glucose', src: 'Source', srcDexcom: 'Dexcom Share', srcLibre: 'LibreLinkUp (FreeStyle Libre)', srcNs: 'Nightscout',
    dexcomHint: 'The login you use in the Dexcom app (the sharing account, not a follower).',
    libreHint: 'The login of a LibreLinkUp follower account that follows the person (not the FreeStyle Libre app’s own login).',
    nsHint: 'Works with every CGM that uploads to Nightscout: xDrip+, Juggluco, AAPS, Loop and others.',
    username: 'Username or e-mail', password: 'Password',
    libreWho: 'Which person the account follows', nsUrl: 'Nightscout address', nsToken: 'Access token or API secret (if needed)',
    backup: 'Backup source', backupNone: 'None',
    backupHint: 'Asked when the source above does not answer. The countdown bar on the left of the mug turns amber while the backup is used.',
    second: 'Follow a second person', secondNo: 'No', secondYes: 'Yes',
    secondHint: 'The mug takes turns showing the two, with each one’s letter in the corner, and stays on the one who is low. At night the clock shows both values.',
    person: 'Person', letter: 'Letter on the mug',
    forecastHint: 'The two rightmost columns of the graph are a forecast, as faint grey ghost bars that blink by turns: where glucose would be in 10 and 20 minutes if it kept the slope of the last 20 minutes. Only a guess, never a measured value.',
    needUrl: 'Enter the Nightscout address, starting with https://.', viaBackup: 'via backup',
    badLetter: 'The letter on the mug must be A–Z or 0–9.',
    keep: 'Leave a field empty to keep what the mug already has.',
    region: 'Region', regionEu: 'Outside the US (EU)', regionUs: 'USA',
    display: 'On the mug', unit: 'Unit', low: 'Low', high: 'High',
    rangeHint: 'The face, the colour of the number and the bars follow this range.',
    save: 'Save on the mug', forget: 'Remove the logins from the mug',
    foot: 'Not a medical device. Your CGM app or receiver and its alarms always come first.',
    connecting: 'Connecting over Bluetooth…', connected: 'Connected',
    noDevice: 'Bind your mug first: send /bindPixelMug to the bot.',
    disconnected: 'Bluetooth disconnected.',
    notInstalled: 'Could not reach the app on the mug. Tap “Install or start the app on the mug”, wait until the mug shows SETUP or the graph, then connect.',
    installing: 'Asking the mug to install or start the app…', installStarted: 'Starting the app on the mug. When it shows SETUP or the graph, connect if you want to change settings.',
    installRunning: 'The app is already running on the mug.', installRejected: 'The mug did not accept the install.',
    restartHint: 'After a power cut or a restart the mug starts GlukosMugg by itself (firmware 142 or later; Bubble app → the mug → OTA). On older firmware it shows its clock: swipe across the touch area below the display until the Python icon appears, then press and hold the touch area below the small blinking triangle until the app starts. The button above does the same from the phone.',
    autoStart: 'Start GlukosMugg when the mug is switched on', autoYes: 'Yes', autoNo: 'No',
    autoOn: 'The mug now starts GlukosMugg by itself whenever it is switched on.', autoOff: 'Auto-start is off: after a restart, start GlukosMugg with the button above.',
    autoUnconfirmed: 'The mug did not confirm auto-start. It needs firmware 142 or later (Bubble app → the mug → OTA).',
    noMps: 'This page was opened without install details. Use /settings in the bot chat.',
    stSetup: 'No login yet', stLogin: 'Logging in…', stOk: 'Showing glucose',
    stAuth: 'Login or token rejected', stError: 'Cannot reach the source',
    sending: 'Sending to the mug…', saved: 'Saved on the mug. Testing the login…',
    loginOk: 'Logged in. The mug shows the glucose now.',
    loginAuth: 'The login or token was rejected. The mug stops asking that source until you save a new one.',
    loginError: 'Saved, but the source could not be reached yet. The mug keeps trying.',
    rejected: 'The mug rejected the settings: ', needLogin: 'Enter the username and password.',
    badRange: 'Check the range: low must be below high.', forgotten: 'The logins were removed from the mug.',
    confirmForget: 'Remove all logins and tokens from the mug?', ago: 'min ago', now: 'just now',
    safetyTitle: 'Safety and privacy',
    safety1: 'GlukosMugg is not a medical device. Do not use it for diagnosis or treatment, or to decide on insulin, food or other doses. Your CGM app or receiver and its alarms always come first.',
    safety2: 'Values can be late, missing or wrong: the sources upload with a delay, the forecast is only a guess, and the mug depends on Wi-Fi and on the sources’ servers. The mug has no alarms.',
    safety3: 'Not made by, affiliated with or endorsed by Dexcom, Inc., Abbott or the Nightscout project. Dexcom and Dexcom Share are trademarks of Dexcom, Inc.; FreeStyle Libre and LibreLinkUp of Abbott. The mug uses their follower services, which can change or stop working at any time.',
    safety4: 'Your logins and tokens are sent over Bluetooth to the mug and stored there unencrypted, and the mug talks directly to the sources. This page does not store them or send them anywhere except the mug. Remove the logins before you give the mug away.',
    safety5: 'Provided as is, without warranty. Use at your own risk.',
    connectFailed: 'Bluetooth connection to the mug failed. Make sure the mug is on and near the phone, then try again.',
    bleTimeout: 'The mug did not answer over Bluetooth. Try again.',
    deviceTimeout: 'The mug did not answer. Check that it is on and connected to Wi-Fi, then try again.',
    openInBubble: 'Open this page from the Open settings button in the bot chat in the Bubble app.',
    mugError: 'The mug reported an error. Try again.',
    seeThrough: 'See-through behind the number',
    seeHint: 'How much of the graph shows behind the face and number: 0 % is a black panel, 100 % no panel.',
    style: 'Style', stylePlayful: 'Playful', styleRefined: 'Refined',
    coTitle: 'Contact since the start', coOk: 'answers', coFailed: 'failed', coNone: 'no answer', coServer: 'server error', coLogin: 'login rejected', coOther: 'other', coLongest: 'longest wait for a new value', coAsked: 'times asked:',
    coWifi: 'Wi-Fi', coGood: 'good', coFair: 'fair', coWeak: 'weak', coClock: 'the mug’s clock is', coFast: 'fast', coSlow: 'slow', coFixed: 'corrected',
    styleHint: 'Refined shows only the value, a small trend arrow and the curve. Playful also has the face, the critter, sunglasses, snow and notes.',
    eyes: 'Eye colour', eyeBlue: 'Blue', eyeGreen: 'Green', eyeBrown: 'Brown',
    eyesHint: 'The colour of the face’s eyes. The mouth is skin-coloured and still shows the range: a smile in range, a straight mouth when high, a frown when low. With an old value the whole face turns grey.',
    night: 'Night mode', nightOn: 'On', nightOff: 'Off', nightFrom: 'Night from', nightTo: 'Until',
    nightBright: 'Brightness at night', nightDark: '0 % (dark)', nightClock: 'Clock at night',
    nightHint: 'At night the mug dims its display to this brightness. With the clock on it shows the time with the glucose value under it; with it off, the graph stays and the face moves slower and yawns now and then. It uses this phone’s time zone, sent when you save.',
    weather: 'Weather and daylight', weatherShow: 'Show the weather', find: 'Find', here: 'Use this phone’s location',
    tempUnit: 'Temperature in', placeHolder: 'Town or place', hereName: 'This phone’s location',
    weatherHint: 'Every third short view between the graphs shows the weather at the place you choose: sun, moon, clouds, fog, rain, snow or thunder, animated, with the temperature.',
    daylight: 'Length of the day',
    daylightHint: 'Under the time in range the mug then shows, by turns, the clock, how long the day is where you are and how much longer (+) or shorter (-) it is than yesterday, in minutes and seconds.',
    drinkSection: 'Tea and New Year', steep: 'Tea timer',
    steepHint: 'When you pour a hot drink into the mug, a ring starts to fill around the edge of the display and the drink view shows the time left. When the tea is ready the ring blinks and the drink comes up. Nothing beeps. Needs mug firmware 142 or later.',
    right: 'Drink is just right at', rightHint: 'When a hot drink has cooled to this temperature it turns from amber to mint, and the mug shows it once. Choose the number the mug shows when you like your drink. The drink itself is warmer than the number, so taste with care.',
    newYear: 'Try the New Year show',
    newYearHint: 'At midnight on New Year’s Eve the mug counts down the last ten seconds, then the new year fills the display behind fireworks. This button shows it now, for about a minute. If you slept, the first tap on the mug on New Year’s Day shows it once more; another tap ends it.',
    placeNone: 'No place found. Try another spelling or a nearby town.', placeFailed: 'The place search did not answer. Check the internet connection and try again.',
    hereFailed: 'The location could not be read. Search for the place instead.', needPlace: 'Choose a place for the weather and the length of the day: search, or use this phone’s location.',
    placeKept: 'The mug keeps the place it has.', placeChosen: 'Place',
    safety6: 'With weather on, the mug asks Open-Meteo (open-meteo.com) every 30 minutes for the weather at the chosen place, rounded to about 1 km; nothing else is sent. The length of the day is worked out on the mug and asks no one. The place search sends what you type to Open-Meteo. Weather data by Open-Meteo.com, CC BY 4.0.',
  },
  sv: {
    eyebrow: 'GLUKOSMUGG', title: 'Inställningar', mug: 'Mugg', notConnected: 'Inte ansluten',
    connect: 'Anslut till muggen', reconnect: 'Anslut igen', install: 'Installera eller starta appen på muggen',
    source: 'Glukos', src: 'Källa', srcDexcom: 'Dexcom Share', srcLibre: 'LibreLinkUp (FreeStyle Libre)', srcNs: 'Nightscout',
    dexcomHint: 'Inloggningen du använder i Dexcom-appen (kontot som delar, inte en följare).',
    libreHint: 'Inloggningen till ett följarkonto i LibreLinkUp som följer personen (inte FreeStyle Libre-appens egen inloggning).',
    nsHint: 'Fungerar med alla CGM:er som laddar upp till Nightscout: xDrip+, Juggluco, AAPS, Loop med flera.',
    username: 'Användarnamn eller e-post', password: 'Lösenord',
    libreWho: 'Vilken person kontot följer', nsUrl: 'Nightscout-adress', nsToken: 'Åtkomsttoken eller API-hemlighet (om det behövs)',
    backup: 'Reservkälla', backupNone: 'Ingen',
    backupHint: 'Frågas när källan ovan inte svarar. Nedräkningsstapeln till vänster på muggen blir orange när reserven används.',
    second: 'Följ en person till', secondNo: 'Nej', secondYes: 'Ja',
    secondHint: 'Muggen turas om att visa de två, med var och ens bokstav i hörnet, och stannar på den som ligger lågt. På natten visar klockan båda värdena.',
    person: 'Person', letter: 'Bokstav på muggen',
    forecastHint: 'Grafens två kolumner längst till höger är en prognos, som svaga grå skuggstaplar som blinkar växelvis: där glukoset skulle vara om 10 och 20 minuter om det fortsatte som de senaste 20 minuterna. Bara en gissning, aldrig ett uppmätt värde.',
    needUrl: 'Fyll i Nightscout-adressen, som börjar med https://.', viaBackup: 'via reserven',
    badLetter: 'Bokstaven på muggen måste vara A–Z eller 0–9.',
    keep: 'Lämna ett fält tomt för att behålla det muggen redan har.',
    region: 'Region', regionEu: 'Utanför USA (EU)', regionUs: 'USA',
    display: 'På muggen', unit: 'Enhet', low: 'Låg', high: 'Hög',
    rangeHint: 'Ansiktet, sifferfärgen och staplarna följer det här intervallet.',
    save: 'Spara på muggen', forget: 'Ta bort inloggningarna från muggen',
    foot: 'Ingen medicinteknisk produkt. Din CGM-app eller mottagare och dess larm gäller alltid först.',
    connecting: 'Ansluter via Bluetooth…', connected: 'Ansluten',
    noDevice: 'Koppla muggen först: skicka /bindPixelMug till boten.',
    disconnected: 'Bluetooth kopplades från.',
    notInstalled: 'Hittar inte appen på muggen. Tryck ”Installera eller starta appen på muggen”, vänta tills muggen visar SETUP eller kurvan och anslut sedan.',
    installing: 'Ber muggen installera eller starta appen…', installStarted: 'Startar appen på muggen. När den visar SETUP eller kurvan kan du ansluta om du vill ändra inställningar.',
    installRunning: 'Appen körs redan på muggen.', installRejected: 'Muggen tog inte emot installationen.',
    restartHint: 'Efter ett strömavbrott eller en omstart startar muggen GlukosMugg själv (firmware 142 eller senare; Bubble-appen → muggen → OTA). På äldre firmware visar den klockan: svep över touchytan under displayen tills Python-ikonen syns och håll sedan inne touchytan under den lilla blinkande triangeln tills appen startar. Knappen ovan gör samma sak från telefonen.',
    autoStart: 'Starta GlukosMugg när muggen slås på', autoYes: 'Ja', autoNo: 'Nej',
    autoOn: 'Muggen startar nu GlukosMugg själv varje gång den slås på.', autoOff: 'Autostart är av: efter en omstart startar du GlukosMugg med knappen ovan.',
    autoUnconfirmed: 'Muggen bekräftade inte autostarten. Den kräver firmware 142 eller senare (Bubble-appen → muggen → OTA).',
    noMps: 'Sidan öppnades utan installationsuppgifter. Använd /settings i chatten med boten.',
    stSetup: 'Ingen inloggning ännu', stLogin: 'Loggar in…', stOk: 'Visar glukos',
    stAuth: 'Inloggningen eller token nekades', stError: 'Når inte källan',
    sending: 'Skickar till muggen…', saved: 'Sparat på muggen. Provar inloggningen…',
    loginOk: 'Inloggad. Muggen visar glukoset nu.',
    loginAuth: 'Inloggningen eller token nekades. Muggen slutar fråga den källan tills du sparar en ny.',
    loginError: 'Sparat, men källan gick inte att nå än. Muggen fortsätter försöka.',
    rejected: 'Muggen nekade inställningarna: ', needLogin: 'Fyll i användarnamn och lösenord.',
    badRange: 'Kontrollera intervallet: låg måste vara under hög.', forgotten: 'Inloggningarna togs bort från muggen.',
    confirmForget: 'Ta bort alla inloggningar och tokens från muggen?', ago: 'min sedan', now: 'nyss',
    safetyTitle: 'Säkerhet och integritet',
    safety1: 'GlukosMugg är ingen medicinteknisk produkt. Använd den inte för diagnos eller behandling, eller för att bestämma doser av insulin, mat eller annat. Din CGM-app eller mottagare och dess larm gäller alltid först.',
    safety2: 'Värdena kan vara sena, saknas eller vara fel: källorna laddar upp med fördröjning, prognosen är bara en gissning, och muggen är beroende av wifi och av källornas servrar. Muggen har inga larm.',
    safety3: 'Inte gjord av, ansluten till eller godkänd av Dexcom, Inc., Abbott eller Nightscout-projektet. Dexcom och Dexcom Share är varumärken som tillhör Dexcom, Inc.; FreeStyle Libre och LibreLinkUp tillhör Abbott. Muggen använder deras följartjänster, som kan ändras eller sluta fungera när som helst.',
    safety4: 'Dina inloggningar och tokens skickas via Bluetooth till muggen och sparas där okrypterade, och muggen pratar direkt med källorna. Sidan sparar dem inte och skickar dem ingen annanstans än till muggen. Ta bort inloggningarna innan du ger bort muggen.',
    safety5: 'Levereras i befintligt skick, utan garantier. Används på egen risk.',
    connectFailed: 'Bluetooth-anslutningen till muggen misslyckades. Kontrollera att muggen är på och nära telefonen och försök igen.',
    bleTimeout: 'Muggen svarade inte via Bluetooth. Försök igen.',
    deviceTimeout: 'Muggen svarade inte. Kontrollera att den är på och ansluten till wifi och försök igen.',
    openInBubble: 'Öppna sidan med knappen Öppna inställningar i chatten med boten i Bubble-appen.',
    mugError: 'Muggen rapporterade ett fel. Försök igen.',
    seeThrough: 'Genomskinlighet bakom siffran',
    seeHint: 'Hur mycket av kurvan som syns bakom ansiktet och siffran: 0 % är en svart platta, 100 % ingen platta.',
    style: 'Stil', stylePlayful: 'Lekfull', styleRefined: 'Stilren',
    coTitle: 'Kontakt sedan start', coOk: 'svar', coFailed: 'misslyckade', coNone: 'inget svar', coServer: 'serverfel', coLogin: 'nekad inloggning', coOther: 'annat', coLongest: 'längsta väntan på nytt värde', coAsked: 'antal frågor:',
    coWifi: 'Wi-Fi', coGood: 'bra', coFair: 'okej', coWeak: 'svagt', coClock: 'muggens klocka går', coFast: 'före', coSlow: 'efter', coFixed: 'rättas',
    styleHint: 'Stilren visar bara värdet, en liten trendpil och kurvan. Lekfull har också ansiktet, figuren, solglasögonen, snön och noterna.',
    eyes: 'Ögonfärg', eyeBlue: 'Blå', eyeGreen: 'Grön', eyeBrown: 'Brun',
    eyesHint: 'Färgen på ansiktets ögon. Munnen är hudfärgad och visar fortfarande intervallet: ett leende inom intervallet, rak mun när det är högt, sur min när det är lågt. Med ett gammalt värde blir hela ansiktet grått.',
    night: 'Nattläge', nightOn: 'På', nightOff: 'Av', nightFrom: 'Natt från', nightTo: 'Till',
    nightBright: 'Ljusstyrka på natten', nightDark: '0 % (mörk)', nightClock: 'Klocka på natten',
    nightHint: 'På natten dämpar muggen displayen till den här ljusstyrkan. Med klockan på visar den tiden med glukosvärdet under; med den av står grafen kvar och ansiktet rör sig långsammare och gäspar ibland. Den använder telefonens tidszon, som skickas när du sparar.',
    weather: 'Väder och dagsljus', weatherShow: 'Visa vädret', find: 'Sök', here: 'Använd telefonens position',
    tempUnit: 'Temperatur i', placeHolder: 'Ort eller plats', hereName: 'Telefonens position',
    weatherHint: 'Var tredje korta vy mellan graferna visar vädret på platsen du väljer: sol, måne, moln, dimma, regn, snö eller åska, animerat, med temperaturen.',
    daylight: 'Dagens längd',
    daylightHint: 'Under tiden i målområdet visar muggen då i tur och ordning klockan, hur lång dagen är där du är och hur mycket längre (+) eller kortare (-) den är än i går, i minuter och sekunder.',
    drinkSection: 'Te och nyår', steep: 'Tetimer',
    steepHint: 'När du häller en varm dryck i muggen börjar en ring fyllas runt kanten på skärmen, och dryckesvyn visar hur lång tid som är kvar. När teet är klart blinkar ringen och drycken visas. Inget piper. Kräver firmware 142 eller senare på muggen.',
    right: 'Drycken är lagom vid', rightHint: 'När en varm dryck har svalnat till den här temperaturen går den från gult till mint, och muggen visar den en gång. Välj den siffra muggen visar när du tycker att drycken är god. Själva drycken är varmare än siffran, så smaka försiktigt.',
    newYear: 'Prova nyårsshowen',
    newYearHint: 'Vid midnatt på nyårsafton räknar muggen ner de sista tio sekunderna, och sedan fyller det nya året skärmen bakom fyrverkerier. Knappen visar showen nu, i ungefär en minut. Om du sov visar muggen den en gång till när du knackar på den första gången på nyårsdagen; en knackning till avslutar den.',
    placeNone: 'Ingen plats hittades. Prova en annan stavning eller en ort i närheten.', placeFailed: 'Platssökningen svarade inte. Kontrollera internetanslutningen och försök igen.',
    hereFailed: 'Positionen gick inte att läsa. Sök efter platsen i stället.', needPlace: 'Välj en plats för vädret och dagens längd: sök, eller använd telefonens position.',
    placeKept: 'Muggen behåller platsen den har.', placeChosen: 'Plats',
    safety6: 'Med vädret på frågar muggen Open-Meteo (open-meteo.com) var 30:e minut efter vädret på den valda platsen, avrundad till ungefär 1 km; inget annat skickas. Dagens längd räknas ut på muggen, utan att fråga någon. Platssökningen skickar det du skriver till Open-Meteo. Väderdata från Open-Meteo.com, CC BY 4.0.',
  },
  zh: {
    eyebrow: 'GLUKOSMUGG', title: '设置', mug: '杯子', notConnected: '未连接',
    connect: '连接杯子', reconnect: '重新连接', install: '在杯子上安装或启动应用',
    source: '血糖', src: '数据来源', srcDexcom: 'Dexcom Share', srcLibre: 'LibreLinkUp（FreeStyle Libre）', srcNs: 'Nightscout',
    dexcomHint: '填写您在 Dexcom 应用中使用的登录信息（分享数据的账号，而非关注者账号）。',
    libreHint: '填写关注此人的 LibreLinkUp 关注者账号的登录信息（不是 FreeStyle Libre 应用本身的登录信息）。',
    nsHint: '适用于所有上传到 Nightscout 的 CGM：xDrip+、Juggluco、AAPS、Loop 等。',
    username: '用户名或电子邮箱', password: '密码',
    libreWho: '该账号关注的第几个人', nsUrl: 'Nightscout 地址', nsToken: '访问令牌或 API 密钥（如需要）',
    backup: '备用来源', backupNone: '无',
    backupHint: '当上面的来源无响应时使用。使用备用来源时，杯子左侧的倒计时条会变为橙色。',
    second: '关注第二个人', secondNo: '否', secondYes: '是',
    secondHint: '杯子轮流显示两个人，角落显示各自的字母；如有人血糖偏低，则一直显示此人。夜间时钟同时显示两人的数值。',
    person: '人员', letter: '杯子上显示的字母',
    forecastHint: '曲线最右侧的两列为淡灰色的预测柱，两列交替闪烁：按照最近 20 分钟的变化趋势，推算 10 分钟和 20 分钟后的血糖。仅为估计，并非实测值。',
    needUrl: '请输入以 https:// 开头的 Nightscout 地址。', viaBackup: '来自备用来源',
    badLetter: '杯子上的字母必须是 A–Z 或 0–9。',
    keep: '留空即保留杯子上已有的信息。',
    region: '地区', regionEu: '美国以外（欧盟服务器）', regionUs: '美国',
    display: '杯子显示', unit: '单位', low: '下限', high: '上限',
    rangeHint: '表情、数字颜色和柱状图都按此范围显示。',
    save: '保存到杯子', forget: '从杯子上删除所有登录信息',
    foot: '本产品不是医疗器械。请始终以您的 CGM 应用或接收器及其警报为准。',
    connecting: '正在通过蓝牙连接…', connected: '已连接',
    noDevice: '请先绑定杯子：向机器人发送 /bindPixelMug。',
    disconnected: '蓝牙已断开。',
    notInstalled: '未找到杯子上的应用。请点击“在杯子上安装或启动应用”，等杯子显示 SETUP 或曲线后再连接。',
    installing: '正在请求杯子安装或启动应用…', installStarted: '正在杯子上启动应用。杯子显示 SETUP 或曲线后，如需修改设置即可连接。',
    installRunning: '应用已在杯子上运行。', installRejected: '杯子未接受安装请求。',
    restartHint: '断电或重启后，杯子会自动启动 GlukosMugg（需要固件 142 或更高版本；Bubble 应用 → 杯子 → OTA）。在较旧的固件上杯子会显示时钟：在屏幕下方的触摸区域滑动，直到出现 Python 图标，然后长按闪烁的小三角形下方的触摸区域，直到应用启动。上方按钮可在手机上完成同样的操作。',
    autoStart: '杯子开机时启动 GlukosMugg', autoYes: '是', autoNo: '否',
    autoOn: '杯子现在每次开机都会自动启动 GlukosMugg。', autoOff: '自动启动已关闭：重启后请用上方按钮启动 GlukosMugg。',
    autoUnconfirmed: '杯子未确认自动启动。需要固件 142 或更高版本（Bubble 应用 → 杯子 → OTA）。',
    noMps: '此页面缺少安装信息。请在机器人聊天中使用 /settings 打开。',
    stSetup: '尚未登录', stLogin: '正在登录…', stOk: '正在显示血糖',
    stAuth: '登录信息或令牌被拒绝', stError: '无法连接数据来源',
    sending: '正在发送到杯子…', saved: '已保存到杯子，正在测试登录…',
    loginOk: '登录成功，杯子正在显示血糖。',
    loginAuth: '登录信息或令牌被拒绝。在您保存新的信息之前，杯子不会再访问该来源。',
    loginError: '已保存，但暂时无法连接数据来源。杯子会继续重试。',
    rejected: '杯子拒绝了设置：', needLogin: '请输入用户名和密码。',
    badRange: '请检查范围：下限必须低于上限。', forgotten: '已从杯子上删除所有登录信息。',
    confirmForget: '要从杯子上删除所有登录信息和令牌吗？', ago: '分钟前', now: '刚刚',
    safetyTitle: '安全与隐私',
    safety1: 'GlukosMugg 不是医疗器械。请勿将其用于诊断或治疗，也不要据此决定胰岛素剂量、饮食或其他用药。请始终以您的 CGM 应用或接收器及其警报为准。',
    safety2: '显示的数值可能延迟、缺失或不准确：数据来源的上传存在延迟，趋势预测仅为估计，杯子还依赖 Wi-Fi 和数据来源的服务器。杯子没有任何警报功能。',
    safety3: '本应用并非由 Dexcom, Inc.、Abbott 或 Nightscout 项目开发，与其无关联，也未获其认可。Dexcom 和 Dexcom Share 是 Dexcom, Inc. 的商标；FreeStyle Libre 和 LibreLinkUp 是 Abbott 的商标。杯子使用它们的关注者服务，这些服务可能随时变更或停止。',
    safety4: '您的登录信息和令牌通过蓝牙发送到杯子，并以未加密的形式保存在杯子上；杯子直接与数据来源通信。本页面不会保存这些信息，也不会将其发送到杯子以外的任何地方。将杯子转送他人之前，请先删除登录信息。',
    safety5: '本应用按“现状”提供，不作任何担保，使用风险由您自行承担。',
    connectFailed: '与杯子的蓝牙连接失败。请确认杯子已开机并靠近手机，然后重试。',
    bleTimeout: '杯子未通过蓝牙响应，请重试。',
    deviceTimeout: '杯子没有响应。请确认杯子已开机并已连接 Wi-Fi，然后重试。',
    openInBubble: '请在 Bubble 应用中，通过机器人聊天里的“打开设置”按钮打开此页面。',
    mugError: '杯子报告了一个错误，请重试。',
    seeThrough: '数字背景透明度',
    seeHint: '表情和数字后面显示多少曲线：0% 为黑色背景，100% 为无背景。',
    style: '风格', stylePlayful: '活泼', styleRefined: '简约',
    coTitle: '启动以来的连接', coOk: '次成功', coFailed: '次失败', coNone: '无响应', coServer: '服务器错误', coLogin: '登录被拒', coOther: '其他', coLongest: '等待新数值最长', coAsked: '查询次数：',
    coWifi: 'Wi-Fi', coGood: '良好', coFair: '一般', coWeak: '较弱', coClock: '杯子时钟', coFast: '偏快', coSlow: '偏慢', coFixed: '已校正',
    styleHint: '简约风格只显示数值、小趋势箭头和曲线。活泼风格还有表情、小家伙、墨镜、雪花和音符。',
    eyes: '眼睛颜色', eyeBlue: '蓝色', eyeGreen: '绿色', eyeBrown: '棕色',
    eyesHint: '表情眼睛的颜色。嘴巴为肤色，仍会显示范围：在范围内微笑，偏高时嘴巴平直，偏低时皱眉。数值过旧时整个表情变为灰色。',
    night: '夜间模式', nightOn: '开启', nightOff: '关闭', nightFrom: '夜间开始', nightTo: '结束',
    nightBright: '夜间亮度', nightDark: '0%（熄屏）', nightClock: '夜间时钟',
    nightHint: '夜间杯子会把屏幕调到此亮度。开启时钟时显示时间，下方是血糖值；关闭时保留曲线，表情动作变慢并偶尔打哈欠。使用本手机的时区，保存时发送。',
    weather: '天气与日照', weatherShow: '显示天气', find: '搜索', here: '使用本手机的位置',
    tempUnit: '温度单位', placeHolder: '城镇或地点', hereName: '本手机的位置',
    weatherHint: '曲线之间的短暂画面每三次中有一次显示所选地点的天气：晴、月亮、云、雾、雨、雪或雷暴的动画，并显示温度。',
    daylight: '白昼时长',
    daylightHint: '开启后，在范围内时间的下方会轮流显示时间、您所在地的白昼时长，以及比昨天长（+）或短（-）多少（分和秒）。',
    drinkSection: '茶与新年', steep: '泡茶计时',
    steepHint: '向杯中倒入热饮后，屏幕边缘会有一圈光环开始填充，饮品画面显示剩余时间。茶泡好时光环闪烁并显示饮品画面，不会发出声音。需要杯子固件 142 或更高版本。',
    right: '饮品最佳温度', rightHint: '热饮降到此温度时，颜色由琥珀色变为薄荷绿，杯子会显示一次。请选择您觉得口感最好时杯子显示的数字。饮品本身比显示的数字更热，请小心品尝。',
    newYear: '试看新年表演',
    newYearHint: '除夕午夜，杯子会倒数最后十秒，然后新的年份在烟花后面铺满屏幕。点此按钮可立即观看，约一分钟。如果您睡着了，元旦当天第一次轻敲杯子会再放一次；再敲一下即可结束。',
    placeNone: '未找到地点。请换一种拼写或附近的城镇。', placeFailed: '地点搜索没有响应。请检查网络连接后重试。',
    hereFailed: '无法读取位置。请改为搜索地点。', needPlace: '请为天气和白昼时长选择地点：搜索，或使用本手机的位置。',
    placeKept: '杯子保留现有的地点。', placeChosen: '地点',
    safety6: '开启天气后，杯子每 30 分钟向 Open-Meteo（open-meteo.com）查询所选地点的天气，地点精确到约 1 公里；不发送其他任何信息。白昼时长由杯子自行计算，不查询任何服务。地点搜索会把您输入的内容发送给 Open-Meteo。天气数据来自 Open-Meteo.com，CC BY 4.0。',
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
const autoSel = $('#autostart');
const form = $('#form');
const fields = $('#fields');
const saveBtn = $('#save');
const forgetBtn = $('#forget');
const statusEl = $('#status');
const mugLine = $('#mug-line');
const dot = $('#dot');
const readingEl = $('#reading');
const contactEl = $('#contact');
const keepHint = $('#keep');
const unitSel = form.elements.unit;

// One block of source fields per person, from the template; their names get the person's index.
const SRC = { d: 'dexcom', l: 'libre', n: 'ns' };
const blocks = [0, 1].map((i) => {
  const node = $('#person-tpl').content.firstElementChild.cloneNode(true);
  for (const el of node.querySelectorAll('[data-t]')) el.textContent = t(el.dataset.t);
  for (const el of node.querySelectorAll('[name]')) el.name = `${el.name}${i}`;
  node.querySelector('[name^="name"]').placeholder = String(i + 1);
  $('#people').append(node);
  return node;
});
const field = (i, name) => form.elements[`${name}${i}`];
{ // "Follow a second person" sits between the two blocks
  const toggle = form.elements.second.closest('label');
  blocks[0].after(toggle, toggle.nextElementSibling);
  blocks[1].classList.add('second-person');
}
function layout() {
  const two = form.elements.second.value === 'yes';
  blocks.forEach((node, i) => {
    node.hidden = i === 1 && !two;
    node.querySelector('.who').textContent = two ? `${t('person')} ${i + 1}` : '';
    const src = field(i, 'src').value;
    const backup = src !== 'ns' && field(i, 'backup').value === 'ns';
    for (const el of node.querySelectorAll('[class*="for-"]')) {
      let show = el.classList.contains(`for-${src}`);
      if (el.classList.contains('for-backup')) show = backup;
      if (el.classList.contains('for-two')) show = two;
      el.hidden = !show;
    }
  });
}
form.addEventListener('change', layout);
layout();

// ------------------------------------------------------------------ the place, for the weather and the daylight
// Only latitude and longitude, rounded to 2 decimals (about 1 km), go to the mug. The place's
// name stays on this phone, so the page can show it next time.
const PLACE_KEY = 'glukosmugg.place';
const weatherFields = $('#weather-fields');
const placeLine = $('#place-line');
const placePick = form.elements.placePick;
let place = null;            // {lat, lon, name} chosen on this page, not yet saved
let found = [];
const round2 = (x) => Math.round(Number(x) * 100) / 100;
function savedPlace() {
  try { return JSON.parse(localStorage.getItem(PLACE_KEY) || 'null'); } catch { return null; }
}
const hasPlace = () => Boolean(current?.w);      // the mug has a place stored
function showPlace() {
  const weather = form.elements.weather.value === 'on';
  $('#temp-unit').hidden = !weather;
  weatherFields.hidden = !weather && form.elements.daylight.value !== 'on';
  const p = place || (hasPlace() ? savedPlace() : null);
  placeLine.textContent = p ? `${t('placeChosen')}: ${p.name}` : hasPlace() ? t('placeKept') : '';
}
form.elements.place.placeholder = t('placeHolder');
form.elements.weather.addEventListener('change', showPlace);
form.elements.daylight.addEventListener('change', showPlace);
function choose(p) {
  place = { lat: round2(p.lat), lon: round2(p.lon), name: p.name };
  showPlace();
}
async function findPlace() {
  const q = form.elements.place.value.trim();
  if (!q) return;
  placePick.hidden = true;
  try {
    const url = `https://geocoding-api.open-meteo.com/v1/search?count=5&format=json&language=${lang}&name=${encodeURIComponent(q)}`;
    const answer = await (await fetch(url)).json();
    found = (answer.results || []).map((r) => ({
      lat: r.latitude, lon: r.longitude,
      name: [r.name, r.admin1 !== r.name ? r.admin1 : '', r.country].filter(Boolean).join(', '),
    })).filter((p, i, all) => all.findIndex((q) => q.name === p.name) === i);
  } catch {
    return say(t('placeFailed'), 'err');
  }
  if (!found.length) return say(t('placeNone'), 'err');
  say('');
  placePick.replaceChildren(...found.map((p, i) => new Option(p.name, String(i))));
  placePick.hidden = found.length < 2;
  choose(found[0]);
}
$('#find-place').onclick = findPlace;
form.elements.place.addEventListener('keydown', (event) => {
  if (event.key === 'Enter') {      // search, do not save the form
    event.preventDefault();
    findPlace();
  }
});
placePick.onchange = () => choose(found[Number(placePick.value)]);
$('#here').onclick = () => {
  if (!navigator.geolocation) return say(t('hereFailed'), 'err');
  navigator.geolocation.getCurrentPosition(
    (pos) => { say(''); choose({ lat: pos.coords.latitude, lon: pos.coords.longitude, name: t('hereName') }); },
    () => say(t('hereFailed'), 'err'),
    { enableHighAccuracy: false, timeout: 15000, maximumAge: 600000 },
  );
};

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
// A person from the mug: [source d/l/n, masked login or site, status, mg/dL, age in minutes,
// backup 0 none / 1 set / 2 in use, letter, region or which followed person].
const STALE_MIN = 16;
const ST = { setup: 'stSetup', login: 'stLogin', ok: 'stOk', auth: 'stAuth', error: 'stError' };
function render(state) {
  current = state;
  const people = Array.isArray(state.p) ? state.p : [];
  const two = people.length > 1;
  const lines = people.map((p) => [two && p[6] ? `${p[6]}:` : '', t(ST[p[2]] || 'connected'), p[1],
    p[5] === 2 ? t('viaBackup') : ''].filter(Boolean).join(' · ').replace(': · ', ': '));
  mugLine.style.whiteSpace = 'pre-line';
  const connected = t('connected') + (state.v ? ` (${state.v})` : '');   // the app's version on the mug
  mugLine.textContent = [connected, ...(lines.length ? lines : [t('stSetup')])].join(two ? '\n' : ' · ');
  keepHint.hidden = !people.length;
  forgetBtn.hidden = !people.length;
  if (!form.dataset.filled) {
    form.elements.second.value = two ? 'yes' : 'no';
    people.forEach((p, i) => {
      const src = SRC[p[0]] || 'dexcom';
      field(i, 'src').value = src;
      if (src === 'dexcom') field(i, 'region').value = p[7] || 'eu';
      if (src === 'libre') field(i, 'idx').value = String(p[7] ?? 0);
      field(i, 'backup').value = p[5] ? 'ns' : 'none';
      field(i, 'name').value = p[6] || '';
      field(i, src === 'ns' ? 'url' : 'user').placeholder = p[1] || '';
      if (p[5]) field(i, 'backupUrl').placeholder = '•••';
    });
    layout();
    setRange(state.low ?? 70, state.high ?? 180, state.unit || 'mmol');
    form.elements.seeThrough.value = String(Math.round((state.s ?? state.seeThrough ?? 40) / 10) * 10);   // "seeThrough" before 1.9
    form.elements.eyes.value = String((state.e ?? 0) & 3);             // 0 blue, 1 green, 2 brown
    form.elements.style.value = state.e & 4 ? 'refined' : 'playful';   // + 4 in the refined style
    const [nightOn = true, nightStart = 22 * 60, nightEnd = 7 * 60, nightBright = 40, nightClock = true] = Array.isArray(state.night) ? state.night : [];
    form.elements.night.value = nightOn ? 'on' : 'off';             // 1/0 (true/false before 1.6)
    form.elements.nightStart.value = hhmm(nightStart);
    form.elements.nightEnd.value = hhmm(nightEnd);
    form.elements.nightBright.value = String(Math.round(nightBright / 10) * 10);
    form.elements.nightClock.value = nightClock ? 'on' : 'off';
    form.elements.weather.value = state.w & 3 ? 'on' : 'off';      // 0 off, 1 on in °C, 2 in °F, + 4 daylight, + 8 x tea minutes, + 128 x just right
    form.elements.daylight.value = state.w & 4 ? 'on' : 'off';
    form.elements.tempUnit.value = (state.w & 3) === 2 ? 'f' : 'c';
    form.elements.steep.value = String((state.w >> 3) & 15);       // + 8 x the tea timer's minutes
    form.elements.right.value = String(state.w >> 7 || 55);        // + 128 x the drink's just right in °C (1.22)
    showPlace();
    form.dataset.filled = '1';
  }
  const unit = state.unit || 'mmol';
  readingEl.innerHTML = '';
  for (const p of people) {
    if (typeof p[3] !== 'number') continue;
    const v = unit === 'mgdl' ? Math.round(p[3]) : (p[3] / MGDL_PER_MMOL).toFixed(1);
    const age = p[4] == null ? '' : p[4] < 1 ? t('now') : `${p[4]} ${t('ago')}`;
    const stale = p[4] == null || p[4] > STALE_MIN;
    const line = document.createElement('span');
    line.className = 'one' + (stale ? ' stale' : p[3] < state.low ? ' low' : p[3] > state.high ? ' high' : '');
    if (two) {
      const letter = document.createElement('b');
      letter.textContent = p[6] || '';
      line.append(letter);
    }
    line.append(String(v).replace('.', lang === 'sv' ? ',' : '.'));
    const small = document.createElement('small');
    small.textContent = `${unit === 'mgdl' ? 'mg/dL' : 'mmol/L'}${age ? ' · ' + age : ''}`;
    line.append(small);
    readingEl.append(line);
  }
  readingEl.hidden = !readingEl.childElementCount;
  if (awaitingLogin && people.length && people.every((p) => p[2] !== 'login')) {
    awaitingLogin = false;
    saveBtn.disabled = false;
    if (people.every((p) => p[2] === 'ok')) say(t('loginOk'), 'ok');
    else if (people.some((p) => p[2] === 'auth')) say(t('loginAuth'), 'err');
    else say(t('loginError'), 'err');
  }
}

// How the contact with the first person's source has been since the mug's app started, from the
// "contact" command: [minutes, answers, no answer, server errors, rejected logins, other errors,
// longest wait for a new value in minutes, Wi-Fi dBm, seconds the mug's clock is fast,
// when the longest wait began in epoch minutes, times asked during it (1.21.1)]. 1.21 and later.
async function showContact() {
  contactEl.hidden = true;
  let n;
  try {
    n = (await client.command('contact', {}))?.result?.n;      // the mug's answer is inside the library's
  } catch { return; }                      // an older version on the mug
  if (!Array.isArray(n)) return;
  const [up, ok, none, server, login, other, longest, dbm, fast, from, asks] = n;
  const span = (min) => (min < 60 ? `${min} min` : `${Math.floor(min / 60)} h ${min % 60} min`);
  const why = [[none, t('coNone')], [server, t('coServer')], [login, t('coLogin')], [other, t('coOther')]]
    .filter(([count]) => count).map(([count, name]) => `${name} ${count}`).join(', ');
  const failed = none + server + login + other;
  const parts = [`${t('coTitle')} (${span(up)}): ${ok} ${t('coOk')}`,
    `${failed} ${t('coFailed')}${why ? ` (${why})` : ''}`, `${t('coLongest')} ${span(longest)}`];
  if (longest >= 8 && typeof from === 'number') {       // a normal wait is 5 to 7 min
    const at = (min, day) => new Date(min * 60000).toLocaleString(lang,
      { ...(day && { day: 'numeric', month: 'short' }), hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
    parts[2] += ` (${at(from, true)}–${at(from + longest)}, ${t('coAsked')} ${asks})`;
  }
  if (typeof dbm === 'number' && dbm < 0) {
    parts.push(`${t('coWifi')} ${dbm} dBm (${dbm >= -65 ? t('coGood') : dbm >= -75 ? t('coFair') : t('coWeak')})`);
  }
  if (typeof fast === 'number' && Math.abs(fast) >= 5) {
    const off = Math.abs(fast) < 120 ? `${Math.abs(fast)} s` : span(Math.round(Math.abs(fast) / 60));
    parts.push(`${t('coClock')} ${off} ${fast > 0 ? t('coFast') : t('coSlow')} (${t('coFixed')})`);
  }
  contactEl.textContent = parts.join(' · ');
  contactEl.hidden = false;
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
    showContact();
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
    // Let the mug start the app by itself after a power cut, unless that was switched off here.
    if (autoSel.value === 'yes') await setAutoStart(device, true, true);
  } catch (error) {
    say(friendly(error), 'err');
  } finally {
    installBtn.disabled = false;
  }
};

// ------------------------------------------------------------------ auto-start
// Firmware 142 and later can start an installed MPS when the mug is switched on. The setting
// covers every version of the MPS ID (empty version), so it survives the next update. The mug
// cannot be asked for the current setting, so the page remembers what was last chosen here.
const AUTO_KEY = 'glukosmugg.autostart';
try { if (localStorage.getItem(AUTO_KEY) === 'no') autoSel.value = 'no'; } catch { /* private mode */ }

async function setAutoStart(device, enable, quietWhenOk = false) {
  try {
    if (!mpsId) throw new Error(t('noMps'));
    const response = await webapp.callDevice(device, {
      method: 'talEnableMPSAutoStart',
      params: { id: mpsId, version: '', enable },
    });
    const result = response?.result;
    const value = result && typeof result === 'object'
      ? result.value ?? result.return ?? result.result?.value ?? result.result
      : result ?? response?.value;
    const ok = value === true || value === 1 || value === 'true' || value === '1';
    if (!ok) say(t('autoUnconfirmed'), 'err');
    else if (!quietWhenOk) say(t(enable ? 'autoOn' : 'autoOff'), 'ok');
    return ok;
  } catch (error) {
    say(friendly(error) || t('autoUnconfirmed'), 'err');
    return false;
  }
}

autoSel.onchange = async () => {
  const enable = autoSel.value === 'yes';
  try { localStorage.setItem(AUTO_KEY, autoSel.value); } catch { /* private mode */ }
  autoSel.disabled = true;
  try {
    await setAutoStart(await findMug(), enable);
  } catch (error) {
    say(friendly(error), 'err');
  } finally {
    autoSel.disabled = false;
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

function clearSecrets() {
  for (const i of [0, 1]) for (const name of ['pass', 'token', 'backupToken']) field(i, name).value = '';
}

form.onsubmit = async (event) => {
  event.preventDefault();
  const data = new FormData(form);
  const stored = current?.p || [];
  const okUrl = (url) => /^https?:\/\/[^\s?#]+$/.test(url);
  const people = [];
  for (let i = 0; i < (data.get('second') === 'yes' ? 2 : 1); i++) {
    const get = (name) => String(data.get(`${name}${i}`) || '').trim();
    const src = get('src');
    const had = Boolean(stored[i]) && SRC[stored[i][0]] === src;
    const name = get('name').toUpperCase();
    if (!/^[A-Z0-9]?$/.test(name)) return say(t('badLetter'), 'err');
    const person = { src, name };
    if (src === 'ns') {
      const url = get('url');
      if (url ? !okUrl(url) : !had) return say(t('needUrl'), 'err');
      if (url) person.url = url;
      if (get('token')) person.token = get('token');
    } else {
      const user = get('user');
      const pass = String(data.get(`pass${i}`) || '');
      if (!had && (!user || !pass)) return say(t('needLogin'), 'err');
      if (user) person.user = user;
      if (pass) person.pass = pass;
      if (src === 'dexcom') person.region = get('region');
      else person.idx = Number(get('idx'));
      if (get('backup') === 'ns') {
        const url = get('backupUrl');
        if (url ? !okUrl(url) : !(had && stored[i][5])) return say(t('needUrl'), 'err');
        person.backup = {};
        if (url) person.backup.url = url;
        if (get('backupToken')) person.backup.token = get('backupToken');
      } else {
        person.backup = null;
      }
    }
    people.push(person);
  }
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
  const eyes = Number(data.get('eyes'));
  const refined = data.get('style') === 'refined';
  const at = place ? { lat: place.lat, lon: place.lon } : {};      // without it the mug keeps its place
  const weather = data.get('weather') === 'on' ? { f: data.get('tempUnit') === 'f', ...at } : null;
  const daylight = data.get('daylight') === 'on' ? { ...at } : null;
  const steep = Number(data.get('steep')) || 0;
  const right = Number(data.get('right')) || 55;
  if ((weather || daylight) && !place && !hasPlace()) return say(t('needPlace'), 'err');
  const settings = {
    people, unit, low, high, seeThrough, night, nightStart, nightEnd, nightBright, nightClock, eyes, refined, tz: timeZone(), weather, daylight, steep, right,
  };

  saveBtn.disabled = true;
  awaitingLogin = true;
  say(t('sending'));
  try {
    await client.setConfig('settings', settings);
    clearSecrets();
    if ((weather || daylight) && place) {
      try { localStorage.setItem(PLACE_KEY, JSON.stringify(place)); } catch { /* private mode */ }
      place = null;
    }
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
    clearSecrets();
    for (const i of [0, 1]) for (const name of ['user', 'url']) field(i, name).value = '';
    say(t('forgotten'), 'ok');
    render(await client.requestSnapshot());
  } catch (error) {
    say(friendly(error), 'err');
  }
};

$('#newyear').onclick = async () => {
  try {
    await client.command('newyear', {});
  } catch (error) {
    say(friendly(error), 'err');
  }
};

connectBtn.disabled = false;
window.addEventListener('pagehide', () => {
  client?.close();
  webapp?.stop();
});
