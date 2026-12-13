const fs=require('fs');
const h=fs.readFileSync('_analysis/quiz6/0102.html','utf8');
const D=JSON.parse(h.match(/const DATA = (\{[\s\S]*?\});\r?\n/)[1]);
const key='君のような聡い人が';
D.ps.forEach((r,i)=>{ if ((r.text||'').indexOf(key)>=0) {
  console.log('--- PS 表中下标 %d rec=%s n=%s vid=%s %s', i, r.rec, r.n===null?'-':r.n, r.vid||'-', r.text.slice(0,26));
  for (let k=i-2;k<=i+3;k++){ const q=D.ps[k]; if(q) console.log('     rec=%s n=%s %s', q.rec, q.n===null?'-':q.n, (q.text||'').slice(0,34).replace(/\n/g,'')); }
}});
