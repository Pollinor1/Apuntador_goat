const { Sheet, Utilities, TZ } = require('./gas_mock');
// Hojas simuladas con la estructura real de tus dos libros (datos de ejemplo).
module.exports = function seed(g) {
const E = g.store.E, S = g.store.S;
const phoneDate = (iso) => Utilities.parseDate(iso + ' 03:00', TZ, 'yyyy-MM-dd HH:mm'); // lo que escribe el móvil (46288.125)
const reg = new Sheet('REGISTRO', 15003); E.sheets.REGISTRO = reg;
for (let r = 4; r <= 15003; r++) { reg.cells.set(r + ',9', '=FORMULA_VOL'); reg.cells.set(r + ',10', '=FORMULA_1RM'); reg.cells.set(r + ',11', '=SEL'); reg.cells.set(r + ',12', '=SES'); }
reg.cells.set('3,1', 'Fecha');
const seed = [['2026-12-04', 'EMPUJES', 'Press inclinado (multipower)', 1, 50, 10, 1, ''], ['2026-12-04', 'EMPUJES', 'Press inclinado (multipower)', 2, 40, 12, 1, ''], ['2026-12-04', 'EMPUJES', 'Press plano o vertical', 1, 70, 8, 0, 'nota']];
seed.forEach((s, i) => { const r = 4 + i; s[0] = phoneDate(s[0]); s.forEach((v, j) => reg.cells.set(r + ',' + (j + 1), v)); });
const plan = new Sheet('PLAN', 100); E.sheets.PLAN = plan;
(() => { const P = JSON.parse(require('fs').readFileSync(__dirname + '/../device/plan_default.json', 'utf8'));
 const rows = [['Sesión','Nº','Ejercicio','Máquina / detalle','Series efectivas','Reps S1 (top set)','Reps S2','Reps S3','Notas','Prime']];
 P.forEach(p => rows.push([p.ses, p.n, p.ej, p.det, p.series, p.reps[0], p.reps[1] || '', p.reps[2] || '', '', p.prime ? 'Sí' : '']));
 rows.push([], ['OBSERVACIONES'], ['✓  Solo cuentan las series efectivas']);
 return rows; })().forEach((row, i) => row.forEach((v, j) => plan.cells.set((3 + i) + ',' + (j + 1), v)));
const dia = new Sheet('REGISTRO DIARIO', 500); S.sheets['REGISTRO DIARIO'] = dia;
[['2026-12-05', 'Sábado'], ['2026-12-06', 'Domingo'], [new Date().toISOString().slice(0,10), 'Hoy'], [new Date(Date.now()+86400000).toISOString().slice(0,10), 'Mañana']].forEach((x, i) => { const r = 4 + i; dia.cells.set(r + ',1', 11); dia.cells.set(r + ',2', Utilities.parseDate(x[0] + ' 00:00', TZ, 'yyyy-MM-dd HH:mm')); dia.cells.set(r + ',3', x[1]); dia.cells.set(r + ',8', '=FORM'); });
dia.cells.set('4,6', 73.6); dia.cells.set('4,16', 'nota previa');
const sem = new Sheet('REVISIÓN SEMANAL', 100); S.sheets['REVISIÓN SEMANAL'] = sem;
for (let k = 1; k <= 90; k++) sem.cells.set((3 + k) + ',1', k); sem.cells.set('4,4', 74.2);
const ini = new Sheet('INICIO', 50); S.sheets.INICIO = ini; ini.cells.set('8,3', Utilities.parseDate('2026-09-21 00:00', TZ, 'yyyy-MM-dd HH:mm'));

return { reg, plan, dia, sem, ini, phoneDate };
};
