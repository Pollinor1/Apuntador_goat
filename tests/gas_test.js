const assert = require('assert');
const { load, Sheet, Utilities, TZ } = require('./gas_mock');
const g = load(__dirname + '/../apps_script/Code.gs');
const seedFn = require('./gas_seed');
const { reg, plan, dia, sem, ini, phoneDate } = seedFn(g);
let n = 0; const ok = (name, f) => { f(); n++; console.log('ok  -', name); };
ok('clave incorrecta', () => assert.strictEqual(g.post({ k: 'x', action: 'ping' }).ok, false));
ok('ping', () => assert.strictEqual(g.post({ k: 'secreto', action: 'ping' }).ok, true));
ok('pull: plan sin observaciones, prime, historial con ISO', () => {
  const r = g.post({ k: 'secreto', action: 'pull' });
  assert.strictEqual(r.ok, true); assert.strictEqual(r.plan.length, 37); assert.strictEqual(r.plan[1].prime, true);
  assert.strictEqual(r.historial.length, 3); assert.strictEqual(r.historial[0][0], '2026-12-04');
  assert.ok(r.diario.length >= 2); assert.strictEqual(r.diario[0].peso, 73.6);
  assert.strictEqual(r.semanas.length, 90); assert.strictEqual(r.inicio, '2026-09-21');
});
const item = (date, ej, series, id = 'a') => ({ id, type: 'ex', date, sesion: 'EMPUJES', ejercicio: ej, series, notas: 'n' });
const S3 = [{ serie: 1, peso: 62.5, reps: 8, rir: 0 }, { serie: 2, peso: 50, reps: 12, rir: 1 }, { serie: 3, peso: 50, reps: 10, rir: '' }];
ok('ejercicio nuevo: se añade tras la última fila, A:H, misma hora que el móvil', () => {
  reg.writes.length = 0;
  const r = g.post({ k: 'secreto', action: 'push', items: [item('2026-12-06', 'Press militar', S3)] });
  assert.strictEqual(r.results[0].ok, true, JSON.stringify(r));
  assert.strictEqual(r.results[0].fila, 7);
  assert.ok(reg.writes.every(([r, c]) => c <= 8), 'solo columnas A:H');
  assert.strictEqual(+reg.cells.get('7,1'), +phoneDate('2026-12-06'), 'misma serie de fecha que el móvil');
  assert.strictEqual(reg.cells.get('9,10'), '=FORMULA_1RM', 'fórmulas intactas');
  assert.strictEqual(reg.cells.get('7,8'), 'n'); assert.strictEqual(reg.cells.get('8,8'), '');
});
ok('idempotente: repetir el mismo push no duplica', () => {
  g.post({ k: 'secreto', action: 'push', items: [item('2026-12-06', 'Press militar', S3)] });
  assert.strictEqual(g.post({ k: 'secreto', action: 'pull' }).historial.filter(h => h[2] === 'Press militar').length, 3);
});
ok('mismo día ya existente (móvil): reutiliza su fecha exacta', () => {
  g.post({ k: 'secreto', action: 'push', items: [item('2026-12-04', 'Press militar', [S3[0]])] });
  const rows = [...Array(20).keys()].map(i => reg.cells.get((4 + i) + ',3')).filter(x => x === 'Press militar');
  const r = [...Array(20).keys()].map(i => 4 + i).find(i => reg.cells.get(i + ',3') === 'Press militar' && +reg.cells.get(i + ',1') === +phoneDate('2026-12-04'));
  assert.ok(r, 'fila con fecha idéntica al 04/12');
});
ok('corregir con distinto nº de series: borra y reescribe sin dejar duplicados', () => {
  g.post({ k: 'secreto', action: 'push', items: [item('2026-12-06', 'Press militar', S3.slice(0, 2))] });
  const h = g.post({ k: 'secreto', action: 'pull' }).historial.filter(h => h[2] === 'Press militar' && h[0] === '2026-12-06');
  assert.strictEqual(h.length, 2);
});
ok('corregir con mismo nº de series: reescribe en el sitio', () => {
  const before = reg.getLastRow();
  const r = g.post({ k: 'secreto', action: 'push', items: [item('2026-12-04', 'Press inclinado (multipower)', [{ serie: 1, peso: 65, reps: 8, rir: 0 }, { serie: 2, peso: 52.5, reps: 10, rir: 1 }])] });
  assert.strictEqual(r.results[0].fila, 4); assert.strictEqual(reg.cells.get('4,5'), 65);
  assert.strictEqual(reg.cells.get('6,3'), 'Press plano o vertical', 'no pisa otros ejercicios');
});
ok('no pisa datos de otro ejercicio con huecos', () => {
  assert.strictEqual(reg.cells.get('6,5'), 70);
});
ok('serie sin peso/reps se ignora; todo vacío da error', () => {
  const r = g.post({ k: 'secreto', action: 'push', items: [item('2026-12-06', 'X', [{ serie: 1, peso: '', reps: 5 }])] });
  assert.strictEqual(r.results[0].ok, false);
});
ok('diario: escribe solo lo enviado y no pisa notas previas', () => {
  const r = g.post({ k: 'secreto', action: 'push', items: [{ id: 'd', type: 'daily', date: '2026-12-05', tipo: 'Entreno', entreno: 'Tirones', pasos: 11000, sensDieta: 4 }] });
  assert.strictEqual(r.results[0].ok, true); assert.strictEqual(dia.cells.get('4,7'), 11000);
  assert.strictEqual(dia.cells.get('4,16'), 'nota previa'); assert.strictEqual(dia.cells.get('4,6'), 73.6);
  assert.strictEqual(dia.cells.get('4,8'), '=FORM', 'fórmula intacta');
});
ok('diario: descanso fuerza Entreno=Descanso y borra sensación de entreno', () => {
  g.post({ k: 'secreto', action: 'push', items: [{ id: 'd', type: 'daily', date: '2026-12-06', tipo: 'Descanso', entreno: 'Tirones', sensEntreno: 3, peso: '84,1' }] });
  assert.strictEqual(dia.cells.get('5,5'), 'Descanso'); assert.strictEqual(dia.cells.get('5,11'), ''); assert.strictEqual(dia.cells.get('5,6'), 84.1);
});
ok('diario: fecha inexistente da error claro', () => {
  const r = g.post({ k: 'secreto', action: 'push', items: [{ id: 'd', type: 'daily', date: '2030-01-01', tipo: 'Entreno' }] });
  assert.strictEqual(r.results[0].ok, false); assert.ok(/no está/.test(r.results[0].error));
});
ok('semanal: escribe R:U de la fila de la semana', () => {
  const r = g.post({ k: 'secreto', action: 'push', items: [{ id: 'w', type: 'weekly', semana: 2, fotos: 'Sí', reporte: 'Enviado', sensaciones: 'Dieta: Bien\nEntreno: Bien\nRecuperación: Mal' }] });
  assert.strictEqual(r.results[0].ok, true); assert.strictEqual(sem.cells.get('5,19'), 'Enviado'); assert.strictEqual(sem.cells.get('4,4'), 74.2);
  assert.strictEqual(g.post({ k: 'secreto', action: 'push', items: [{ id: 'w', type: 'weekly', semana: 99 }] }).results[0].ok, false);
});
ok('un item malo no tumba a los demás', () => {
  const r = g.post({ k: 'secreto', action: 'push', items: [{ id: '1', type: 'zzz' }, { id: '2', type: 'daily', date: '2026-12-06', pasos: 100 }] });
  assert.deepStrictEqual(r.results.map(x => x.ok), [false, true]);
});
console.log('\n' + n + ' pruebas OK');
