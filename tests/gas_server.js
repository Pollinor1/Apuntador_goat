// Servidor HTTP que emula Apps Script (incluido el 302 de /exec) y ejecuta Code.gs de verdad contra hojas simuladas.
const http = require('http');
const { load } = require('./gas_mock');
const g = load(__dirname + '/../apps_script/Code.gs');
const st = require('./gas_seed')(g);
const results = new Map(); let n = 0;
const srv = http.createServer((req, res) => {
  let body = '';
  req.on('data', d => body += d);
  req.on('end', () => {
    if (req.method === 'POST' && req.url.startsWith('/exec')) {
      let out; try { out = JSON.stringify(g.post(JSON.parse(body))); } catch (e) { out = JSON.stringify({ ok: false, error: String(e) }); }
      const id = ++n; results.set(id, out);
      res.writeHead(302, { Location: 'http://127.0.0.1:' + srv.address().port + '/echo/' + id }); res.end();
    } else if (req.method === 'GET' && req.url.startsWith('/echo/')) {
      res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(results.get(+req.url.split('/')[2]));
    } else if (req.url === '/dump') {
      const rows = []; for (let r = 4; r < 60; r++) { const v = st.reg.cells.get(r + ',1'); if (v) rows.push([r, v.toISOString(), ...[2,3,4,5,6,7,8].map(c => st.reg.cells.get(r + ',' + c))]); }
      const dia = {}; for (let r = 4; r < 8; r++) dia[r] = [1,2,4,5,6,7,9,10,11,12,13,14,15,16].map(c => { const v = st.dia.cells.get(r + ',' + c); return v instanceof Date ? v.toISOString().slice(0,10) : v; });
      const sem = {}; for (let r = 4; r < 94; r++) sem[r] = [1,18,19,20,21].map(c => st.sem.cells.get(r + ',' + c));
      res.writeHead(200, { 'Content-Type': 'application/json' }); res.end(JSON.stringify({ reg: rows, dia, sem }));
    } else { res.writeHead(404); res.end(); }
  });
});
srv.listen(+process.argv[2] || 0, '127.0.0.1', () => console.log('PORT ' + srv.address().port));
