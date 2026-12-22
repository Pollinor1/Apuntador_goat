// Ejecuta la lógica ORIGINAL del móvil (copiada de ENTRENA) y vuelca resultados para compararlos con prime.py
const fs=require('fs');
const src=fs.readFileSync(process.argv[2],'utf8');
const a=src.indexOf('const PRIME=[['), b=src.indexOf('function mixHtml');
let code=src.slice(a,b).replace(/\\\\'/g,"'");
const fmt=n=>(n===''||n===null||n===undefined)?'':String(n).replace('.',',');
const ID2EJ={};
eval(code+';globalThis.__f={primeSplit,discos,splitFor}');
const out=[];
for(const ej of ['Press plano o vertical','Remo bajo']) for(let i=1;i<=3;i++) for(let kg=0;kg<=200;kg+=0.5){
  const s=__f.primeSplit(i,kg,ej); out.push([ej,i,kg,s?(s.err?{err:s.err}:{mid:s.mid,top:s.top,tot:s.tot,w:s.w}):null,s&&s.tot?__f.discos(s.mid)+'|'+__f.discos(s.top):null]);
}
console.log(JSON.stringify(out));
