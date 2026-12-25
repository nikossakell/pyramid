const fs=require('fs');const t=fs.readFileSync(process.env.F||'project/Main.dc.html','utf8');
const src=t.slice(t.indexOf('/*ENGINE*/'),t.indexOf('/*END*/'));
const E=new Function(src+';return {mk,step,place,up,trap,grab,can,at,CARD,NIGHT,cx,fy}')();
const {mk,step,place,up,trap,grab,can,at,CARD,NIGHT,cx}=E;
const deckArg=process.argv[2];
function play(n,deck,o){const G=mk(n,deck,{});let next=0,used={};
 while(G.state==='play'&&G.t<400){step(G,1/30);G.ev=[];
  if(G.t<next)continue;next=G.t+o.d*(.6+Math.random()*.8);
  // one action per think
  const c=G.c.find(c=>c.t>.6);if(c&&Math.random()<o.grab){grab(G,c);if(o.multi)G.c.forEach(c=>Math.random()<o.grab&&grab(G,c));}
  if(Math.random()<o.idle)continue;
  const danger=G.lanes.map(r=>{const es=G.e.filter(e=>e.r===r);const g=G.u.filter(u=>(u.r===r&&u.k==='reb')||(u.k==='octo'&&Math.abs(u.r-r)<=1)).reduce((a,u)=>a+u.lv,0);return{r,g,near:Math.min(999,...es.map(e=>e.x)),hp:es.reduce((a,e)=>a+e.hp,0),n:es.length}});
  if(o.tap&&G.tcd<=0){const e=G.e.filter(e=>e.x<(e.k==='boss'?380:150)).sort((a,b)=>(b.k==='boss')-(a.k==='boss')||a.x-b.x)[0];if(e){trap(G,e);continue;}}
  const has=k=>deck.includes(k);const put=(k,cs,r)=>{for(const c of cs)if(!at(G,c,r)&&place(G,k,c,r)){used[k]=(used[k]||0)+1;return true}return false};
  const hot=danger.slice().sort((a,b)=>(b.hp*2-b.g*7+(b.n?450-b.near:0)/20)-(a.hp*2-a.g*7+(a.n?450-a.near:0)/20));
  if(has('rodi')&&can(G,'rodi')){const big=G.e.filter(e=>e.x<330).map(e=>({e,n:G.e.filter(q=>Math.abs(q.r-e.r)<=1&&Math.abs(q.x-e.x)<90).length+(e.k==='boss'?3:0)})).sort((a,b)=>b.n-a.n)[0];if(big&&big.n>=2){const cc=Math.max(0,Math.min(4,Math.floor((big.e.x-62)/62)));if(put('rodi',[cc,cc-1,cc+1].filter(c=>c>=0&&c<5),big.e.r))continue;}}
  if(has('melon')&&can(G,'melon')){const d=hot[0];if(d.hp>=12&&put('melon',[1,2,0],d.r))continue;}
  if(has('feta')&&can(G,'feta')){const d=danger.filter(d=>d.near<330&&d.near>120&&!G.u.some(u=>u.r===d.r&&u.k==='feta')).sort((a,b)=>a.near-b.near)[0];if(d){const cc=Math.max(1,Math.min(4,Math.floor((d.near-62)/62)-1));if(put('feta',[cc,cc-1].filter(c=>c>0),d.r))continue;}}
  const need=hot[0];const ny=G.u.filter(u=>u.k==='yogurt').length;
  const urgent=danger.some(d=>d.n&&d.g===0);
  if(!urgent&&has('yogurt')&&ny<(n?3:2)&&G.clock<G.dur*.5){const r=G.lanes.find(r=>!at(G,0,r));if(r!==undefined&&put('yogurt',[0],r))continue;if(G.ice<50)continue}
  if(has('octo')&&G.ice>=200&&can(G,'octo')&&G.u.filter(u=>u.k==='octo').length<3){if(put('octo',[1,2,0],[1,2][Math.floor(Math.random()*2)]))continue;}
  if(has('onion')&&need.g>=2&&need.n&&can(G,'onion')&&!G.u.some(u=>u.r===need.r&&u.k==='onion')){if(put('onion',[2,3],need.r))continue;}
  if(has('reb')&&can(G,'reb')&&put('reb',[1,2,0,3],need.r))continue;
  if(G.ice>=175){const u=G.u.filter(u=>u.lv<2&&CARD[u.k].up).sort((a,b)=>(b.k==='octo')-(a.k==='octo')||(b.k==='reb')-(a.k==='reb'))[0];if(u&&up(G,u))continue;}
 }
 return{w:G.state==='win',lids:G.lids,t:G.clock,ice:G.ice,why:G.why};}
const P={καλός:{d:.8,grab:1,multi:1,idle:.05,tap:1},μέτριος:{d:1.6,grab:.85,multi:0,idle:.2,tap:1},αρχάριος:{d:2.8,grab:.8,multi:0,idle:.25,tap:0}};
const N=400;for(const n of [0,1,2])for(const p in P){let w=0,l=0,tt=0,b=0,ice=0;for(let i=0;i<N;i++){const r=play(n,deckArg&&n==2?deckArg.split(','):NIGHT[n].deck,P[p]);w+=r.w;l+=r.w?r.lids:0;tt+=r.t;b+=r.why==='boss';ice+=r.ice}
 console.log('Νύχτα',n+1,p,'νίκες',(100*w/N).toFixed(0)+'%','καπάκια',(l/(w||1)).toFixed(1),'boss-ήττες',b,'ice τέλος',(ice/N).toFixed(0))}
