// Mock mínimo de Apps Script para probar Code.gs sin Google.
const fs = require('fs'), vm = require('vm');
const TZ = 'Europe/Madrid';
function parts(d, tz) {
  const f = new Intl.DateTimeFormat('en-CA', { timeZone: tz, hourCycle: 'h23', year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit' });
  const o = {}; f.formatToParts(d).forEach(p => o[p.type] = p.value); return o;
}
const Utilities = {
  formatDate(d, tz, fmt) { const p = parts(d, tz); return fmt.replace('yyyy', p.year).replace('MM', p.month).replace('dd', p.day).replace('HH', p.hour).replace('mm', p.minute); },
  parseDate(s, tz, fmt) { // 'yyyy-MM-dd HH:mm' en la zona tz
    const [d, t] = s.split(' '); const [Y, M, D] = d.split('-').map(Number); const [h, m] = t.split(':').map(Number);
    let guess = Date.UTC(Y, M - 1, D, h, m);
    for (let i = 0; i < 3; i++) { const p = parts(new Date(guess), tz); const got = Date.UTC(+p.year, +p.month - 1, +p.day, +p.hour, +p.minute); guess += Date.UTC(Y, M - 1, D, h, m) - got; }
    return new Date(guess);
  }
};
class Sheet {
  constructor(name, rows, cols) { this.name = name; this.maxRows = rows; this.cells = new Map(); this.writes = []; }
  getName() { return this.name; }
  getMaxRows() { return this.maxRows; }
  _get(r, c) { const v = this.cells.get(r + ',' + c); return v === undefined ? '' : v; }
  getLastRow() { let l = 0; for (const k of this.cells.keys()) { const [r] = k.split(',').map(Number); if (this.cells.get(k) !== '' && r > l) l = r; } return l; }
  getRange(r, c, nr = 1, nc = 1) {
    const sh = this;
    if (typeof r === 'string') { const m = r.match(/^([A-Z])(\d+)$/); r = +m[2]; c = m[1].charCodeAt(0) - 64; }
    return {
      getValues() { const o = []; for (let i = 0; i < nr; i++) { const row = []; for (let j = 0; j < nc; j++) row.push(sh._get(r + i, c + j)); o.push(row); } return o; },
      getValue() { return sh._get(r, c); },
      setValues(vs) { vs.forEach((row, i) => row.forEach((v, j) => { sh.cells.set((r + i) + ',' + (c + j), v); sh.writes.push([r + i, c + j]); })); },
      setValue(v) { sh.cells.set(r + ',' + c, v); sh.writes.push([r, c]); },
      clearContent() { for (let i = 0; i < nr; i++) for (let j = 0; j < nc; j++) { sh.cells.set((r + i) + ',' + (c + j), ''); sh.writes.push([r + i, c + j]); } }
    };
  }
}
class SS { constructor() { this.sheets = {}; } getSheetByName(n) { return this.sheets[n]; } getSpreadsheetTimeZone() { return TZ; } }
function load(files) {
  const libro = new SS();               // la plantilla: todas las pestañas en una sola hoja
  const store = { E: libro, S: libro };
  const props = { TOKEN: 'secreto' };
  const ctx = {
    console, Date, JSON, Number, String, Object, isNaN, Math, RegExp, Array,
    Utilities,
    SpreadsheetApp: { openById: () => libro },
    PropertiesService: { getScriptProperties: () => ({ getProperty: k => props[k] }) },
    LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
    ContentService: { MimeType: { JSON: 'json' }, createTextOutput: s => ({ s, setMimeType() { return this; } }) },
  };
  vm.createContext(ctx);
  vm.runInContext(fs.readFileSync(files, 'utf8') + '\n;this.__doPost=doPost;this.__doGet=doGet;', ctx);
  return { store, post: (o) => JSON.parse(ctx.__doPost({ postData: { contents: JSON.stringify(o) } }).s), ctx };
}
module.exports = { load, Sheet, Utilities, TZ };
