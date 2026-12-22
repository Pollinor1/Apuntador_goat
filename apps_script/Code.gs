/*******************************************************************
 * APUNTADOR · puente entre la Raspberry y tus hojas de Google
 *
 * Es un proyecto de Apps Script APARTE (no toca ENTRENA ni el de
 * Seguimiento): el móvil sigue funcionando exactamente igual. Este
 * script solo lee y escribe en las mismas hojas, con el mismo
 * formato que usan tus apps del móvil.
 *
 * Acciones (POST JSON, siempre con la clave "k"):
 *   ping  → comprueba conexión y clave
 *   pull  → plan, historial de series, registro diario, semanas
 *   push  → guarda lo que la Raspberry tiene pendiente
 *
 * Despliegue: script.google.com → Nuevo proyecto → pegar este archivo →
 * Implementar → Aplicación web → Ejecutar como: yo · Acceso: cualquier
 * persona → copiar la URL que acaba en /exec.
 * La clave (TOKEN) se guarda en Propiedades del script (ver README).
 *******************************************************************/

const SHEET_ENTRENO = 'PEGA-AQUI-EL-ID-DE-TU-HOJA-DE-ENTRENOS';
const SHEET_SEGUIM  = 'PEGA-AQUI-EL-ID-DE-TU-HOJA-DE-SEGUIMIENTO';

const REG_FILA0 = 4;          // primera fila de datos de REGISTRO
const DIA_FILA0 = 4;          // primera fila de datos de REGISTRO DIARIO / REVISIÓN SEMANAL
const COL_DIARIO = { tipo:4, entreno:5, peso:6, pasos:7, cardio:9, agua:10,
                     sensEntreno:11, sensDieta:12, recup:13, libre:14, supl:15, notas:16 };
const COL_SEMANAL = { fotos:18, reporte:19, sensaciones:20, ajustes:21 };

function token_() {
  const t = PropertiesService.getScriptProperties().getProperty('TOKEN');
  if (!t) throw new Error('Falta la propiedad TOKEN en el script (Configuración → Propiedades del script)');
  return t;
}

/* ---------------- entrada ---------------- */
function doGet() {
  return out_({ ok: true, msg: 'Apuntador activo. Usa POST.' });
}
function doPost(e) {
  try {
    const d = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (d.k !== token_()) return out_({ ok: false, error: 'Clave incorrecta' });
    if (d.action === 'ping') return out_({ ok: true, ahora: new Date().toISOString() });
    if (d.action === 'pull') return out_(pull_());
    if (d.action === 'push') return out_(push_(d.items || []));
    return out_({ ok: false, error: 'Acción desconocida' });
  } catch (err) {
    return out_({ ok: false, error: String(err && err.message || err) });
  }
}
function out_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

/* ---------------- utilidades ---------------- */
// openById es lento (varios segundos): se abre una sola vez por llamada
let _ssE = null, _ssS = null;
function ssE_() { return _ssE || (_ssE = SpreadsheetApp.openById(SHEET_ENTRENO)); }
function ssS_() { return _ssS || (_ssS = SpreadsheetApp.openById(SHEET_SEGUIM)); }
function iso_(d, ss) { return Utilities.formatDate(d, ss.getSpreadsheetTimeZone(), 'yyyy-MM-dd'); }
function esFecha_(v) { return Object.prototype.toString.call(v) === '[object Date]'; }
function num_(v) {
  if (v === '' || v === undefined || v === null) return '';
  const n = Number(String(v).replace(',', '.'));
  return isNaN(n) ? '' : n;
}

/* ---------------- PULL ---------------- */
function pull_() {
  const e = ssE_(), s = ssS_();
  return {
    ok: true,
    ahora: new Date().toISOString(),
    plan: leerPlan_(e),
    historial: leerHistorial_(e),
    diario: leerDiario_(s),
    semanas: leerSemanas_(s),
    inicio: leerInicio_(s)
  };
}

function leerPlan_(ss) {
  const sh = ss.getSheetByName('PLAN');
  const vals = sh.getRange(4, 1, sh.getLastRow() - 3, 10).getValues();
  const plan = [];
  vals.forEach(v => {
    const ses = String(v[0]).trim();
    if (!ses || !v[2] || v[1] === '' || isNaN(Number(v[1]))) return;   // salta las observaciones del final
    const reps = [v[5], v[6], v[7]].filter(x => x !== '' && x !== null).map(String);
    plan.push({ ses: ses, n: Number(v[1]), ej: String(v[2]), det: String(v[3] || ''),
                series: Number(v[4]) || reps.length, reps: reps, notas: String(v[8] || ''),
                prime: /^s[ií]$/i.test(String(v[9] || '').trim()) });
  });
  return plan;
}

function leerHistorial_(ss) {
  const sh = ss.getSheetByName('REGISTRO');
  const last = ultimaFilaConDatos_(sh);
  if (last < REG_FILA0) return [];
  const vals = sh.getRange(REG_FILA0, 1, last - REG_FILA0 + 1, 8).getValues();
  const res = [];
  vals.forEach(v => {
    if (!esFecha_(v[0]) || !v[2]) return;
    res.push([iso_(v[0], ss), String(v[1]), String(v[2]), Number(v[3]),
              v[4] === '' ? null : Number(v[4]), v[5] === '' ? null : Number(v[5]),
              v[6] === '' ? null : Number(v[6]), String(v[7] || '')]);
  });
  return res;
}

function leerDiario_(ss) {
  const sh = ss.getSheetByName('REGISTRO DIARIO');
  const n = sh.getLastRow() - DIA_FILA0 + 1;
  if (n < 1) return [];
  const vals = sh.getRange(DIA_FILA0, 1, n, 16).getValues();
  const res = [];
  vals.forEach(v => {
    if (!esFecha_(v[1])) return;
    res.push({ semana: v[0], fecha: iso_(v[1], ss), tipo: v[3], entreno: v[4], peso: v[5], pasos: v[6],
               cardio: v[8], agua: v[9], sensEntreno: v[10], sensDieta: v[11], recup: v[12],
               libre: v[13], supl: v[14], notas: String(v[15] || '') });
  });
  return res;
}

function leerSemanas_(ss) {
  const sh = ss.getSheetByName('REVISIÓN SEMANAL');
  const n = sh.getLastRow() - DIA_FILA0 + 1;
  if (n < 1) return [];
  const vals = sh.getRange(DIA_FILA0, 1, n, 21).getValues();
  const res = [];
  vals.forEach(v => {
    if (typeof v[0] !== 'number') return;
    res.push({ semana: v[0], del: esFecha_(v[1]) ? iso_(v[1], ss) : '', al: esFecha_(v[2]) ? iso_(v[2], ss) : '',
               pesoMedio: v[3], pesoMin: v[4], pesoMax: v[5], delta: v[6], pesajes: v[7], pasosMedios: v[8],
               dias12k: v[9], diasEntreno: v[10], cardio: v[11], agua: v[12], sensEntreno: v[13],
               sensDieta: v[14], recup: v[15], libres: v[16],
               fotos: v[17], reporte: v[18], sensaciones: String(v[19] || ''), ajustes: String(v[20] || '') });
  });
  return res;
}

function leerInicio_(ss) {
  try {
    const v = ss.getSheetByName('INICIO').getRange('C8').getValue();
    return esFecha_(v) ? iso_(v, ss) : '';
  } catch (e) { return ''; }
}

// última fila de REGISTRO con algo en la columna A (la hoja viene con miles de filas con fórmulas)
function ultimaFilaConDatos_(sh) {
  const max = sh.getMaxRows();
  const col = sh.getRange(REG_FILA0, 1, max - REG_FILA0 + 1, 1).getValues();
  let last = REG_FILA0 - 1;
  for (let i = 0; i < col.length; i++) if (col[i][0] !== '' && col[i][0] !== null) last = REG_FILA0 + i;
  return last;
}

/* ---------------- PUSH ---------------- */
function push_(items) {
  const lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    const results = items.map(it => {
      try {
        let r;
        if (it.type === 'ex') r = guardarEjercicio_(it);
        else if (it.type === 'daily') r = guardarDiario_(it);
        else if (it.type === 'weekly') r = guardarSemanal_(it);
        else r = { ok: false, error: 'tipo desconocido' };
        r.id = it.id; return r;
      } catch (err) { return { id: it.id, ok: false, error: String(err && err.message || err) }; }
    });
    return { ok: true, results: results };
  } finally { lock.releaseLock(); }
}

// Hora del día con la que ya están guardadas las fechas de REGISTRO. Las dos apps (móvil y aparato)
// tienen que escribir exactamente el mismo valor para un mismo día, porque la columna "ses" de la hoja
// cuenta días con COUNTIF sobre el valor exacto de la fecha.
function horaFecha_(ss, vals, fechaISO) {
  let hm = null;
  for (let i = vals.length - 1; i >= 0; i--) {
    const v = vals[i][0];
    if (!esFecha_(v)) continue;
    const h = Utilities.formatDate(v, ss.getSpreadsheetTimeZone(), 'HH:mm');
    if (iso_(v, ss) === fechaISO) return h;      // ese mismo día ya existe: usar su valor exacto
    if (hm === null) hm = h;                     // si no, la hora de la última fila escrita
  }
  return hm || '12:00';
}

function guardarEjercicio_(d) {
  const ss = ssE_();
  const sh = ss.getSheetByName('REGISTRO');
  const fecha = d.date;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(fecha || '')) return { ok: false, error: 'fecha inválida' };
  const sets = (d.series || []).filter(s => s.peso !== '' && s.peso !== null && s.reps !== '' && s.reps !== null);
  if (!sets.length) return { ok: false, error: 'sin series con peso y reps' };

  const max = sh.getMaxRows();
  const n = max - REG_FILA0 + 1;
  const cols = sh.getRange(REG_FILA0, 1, n, 3).getValues();      // A:C
  // filas previas del mismo día + ejercicio (para poder corregir, igual que en el móvil)
  const prev = [];
  let last = REG_FILA0 - 1;
  for (let i = 0; i < cols.length; i++) {
    if (cols[i][0] !== '' && cols[i][0] !== null) last = REG_FILA0 + i;
    if (esFecha_(cols[i][0]) && iso_(cols[i][0], ss) === fecha && String(cols[i][2]) === d.ejercicio) prev.push(REG_FILA0 + i);
  }
  const fechaVal = Utilities.parseDate(fecha + ' ' + horaFecha_(ss, cols, fecha), ss.getSpreadsheetTimeZone(), 'yyyy-MM-dd HH:mm');
  const rows = sets.map((s, i) => [fechaVal, d.sesion, d.ejercicio, Number(s.serie),
    num_(s.peso), num_(s.reps), (s.rir === '' || s.rir === undefined || s.rir === null) ? '' : Number(s.rir),
    i === 0 ? (d.notas || '') : '']);

  // ¿bloque contiguo del mismo tamaño? → se reescribe en el sitio. Si no, se borra y se añade al final.
  const contiguo = prev.length === rows.length && prev.every((f, i) => i === 0 || f === prev[i - 1] + 1);
  let fila;
  if (contiguo) fila = prev[0];
  else {
    prev.forEach(f => sh.getRange(f, 1, 1, 8).clearContent());
    // recalcular la última fila tras borrar
    let l2 = REG_FILA0 - 1;
    for (let i = 0; i < cols.length; i++) {
      if (prev.indexOf(REG_FILA0 + i) >= 0) continue;      // las filas que acabamos de borrar cuentan como vacías
      if (cols[i][0] !== '' && cols[i][0] !== null) l2 = REG_FILA0 + i;
    }
    fila = l2 + 1;
  }
  if (fila + rows.length - 1 > max) return { ok: false, error: 'El REGISTRO está lleno (amplía la hoja)' };
  sh.getRange(fila, 1, rows.length, 8).setValues(rows);      // solo A:H; el resto son fórmulas de la hoja
  return { ok: true, msg: d.ejercicio + ': ' + rows.length + ' series', fila: fila };
}

function filaPorFecha_(sh, ss, fechaISO) {
  const last = sh.getLastRow();
  if (last < DIA_FILA0) return 0;
  const vals = sh.getRange(DIA_FILA0, 2, last - DIA_FILA0 + 1, 1).getValues();
  for (let i = 0; i < vals.length; i++) {
    if (esFecha_(vals[i][0]) && iso_(vals[i][0], ss) === fechaISO) return DIA_FILA0 + i;
  }
  return 0;
}

function guardarDiario_(d) {
  const ss = ssS_();
  const sh = ss.getSheetByName('REGISTRO DIARIO');
  const fila = filaPorFecha_(sh, ss, d.date);
  if (!fila) return { ok: false, error: 'La fecha ' + d.date + ' no está en el registro diario' };
  const descanso = d.tipo === 'Descanso';
  const val = {
    tipo: d.tipo,
    entreno: descanso ? 'Descanso' : d.entreno,
    peso: d.peso === undefined ? undefined : num_(d.peso),
    pasos: d.pasos === undefined ? undefined : num_(d.pasos),
    cardio: d.cardio,
    agua: d.agua === undefined ? undefined : num_(d.agua),
    sensEntreno: descanso ? '' : (d.sensEntreno === undefined ? undefined : num_(d.sensEntreno)),
    sensDieta: d.sensDieta === undefined ? undefined : num_(d.sensDieta),
    recup: d.recup === undefined ? undefined : num_(d.recup),
    libre: d.libre, supl: d.supl, notas: d.notas
  };
  Object.keys(val).forEach(k => {
    if (val[k] === undefined || val[k] === null) return;      // lo que el aparato no sabe, no se pisa
    sh.getRange(fila, COL_DIARIO[k]).setValue(val[k]);
  });
  return { ok: true, msg: 'Diario ' + d.date, fila: fila };
}

function guardarSemanal_(d) {
  const ss = ssS_();
  const sh = ss.getSheetByName('REVISIÓN SEMANAL');
  const semana = Number(d.semana);
  if (!semana || semana < 1) return { ok: false, error: 'semana inválida' };
  const fila = DIA_FILA0 + semana - 1;
  const a = sh.getRange(fila, 1).getValue();
  if (a !== semana) return { ok: false, error: 'La semana ' + semana + ' no existe en la hoja' };
  if (d.fotos) sh.getRange(fila, COL_SEMANAL.fotos).setValue(d.fotos);
  if (d.reporte) sh.getRange(fila, COL_SEMANAL.reporte).setValue(d.reporte);
  if (d.sensaciones) sh.getRange(fila, COL_SEMANAL.sensaciones).setValue(d.sensaciones);
  if (d.ajustes) sh.getRange(fila, COL_SEMANAL.ajustes).setValue(d.ajustes);
  return { ok: true, msg: 'Semana ' + semana, fila: fila };
}

/* ---------------- ayuda para configurar la clave ---------------- */
// Ejecuta esta función UNA vez a mano (con tu clave dentro) y luego bórrala del código si quieres.
function configurarClave() {
  PropertiesService.getScriptProperties().setProperty('TOKEN', 'PON-AQUI-UNA-CLAVE-LARGA');
}
