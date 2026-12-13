const fs=require('fs');
const h=fs.readFileSync('_analysis/quiz6/0102.html','utf8');
const D=JSON.parse(h.match(/const DATA = (\{[\s\S]*?\});\r?\n/)[1]);
const keys=D.pc.map(p=>p.text.replace(/\s/g,''));
const map={}, runs=[];
for (let i=0;i+5<=keys.length;i++){
  const k=keys.slice(i,i+5).join('|');
  if (k.length<10) continue;
  if (map[k]!==undefined) runs.push([map[k]+1, i+1, keys[i].slice(0,20)]);
  else map[k]=i;
}
console.log('5 行以上的重复块 %d 处', runs.length);
runs.slice(0,12).forEach(r=>console.log('   行%s <-> 行%s   %s ...', r[0], r[1], r[2]));
