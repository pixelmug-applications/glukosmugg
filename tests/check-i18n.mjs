// Every text the settings page uses exists in English, Swedish and Chinese.
//   node tests/check-i18n.mjs        (part of npm test)
import { readFileSync } from 'node:fs';

const src = readFileSync(new URL('../webapp/main.js', import.meta.url), 'utf8');
const html = readFileSync(new URL('../webapp/index.html', import.meta.url), 'utf8');
const TEXT = new Function(`return ${src.match(/const TEXT = (\{[\s\S]*?\n\});/)[1]}`)();
const used = new Set([
  ...[...src.matchAll(/\bt\('([a-zA-Z]+)'\)/g)].map((m) => m[1]),
  ...[...html.matchAll(/data-t="([a-zA-Z]+)"/g)].map((m) => m[1]),
]);
let failed = false;
for (const lang of ['en', 'sv', 'zh']) {
  const missing = [...used].filter((key) => !(key in TEXT[lang]));
  const extra = Object.keys(TEXT.en).filter((key) => !(key in TEXT[lang]));
  if (missing.length || extra.length) {
    failed = true;
    console.error(`${lang}: missing ${[...missing, ...extra].join(', ')}`);
  }
}
console.log(failed ? 'i18n: FAILED' : `i18n: ${used.size} texts in en, sv and zh`);
process.exit(failed ? 1 : 0);
