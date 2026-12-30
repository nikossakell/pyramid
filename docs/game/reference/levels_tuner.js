const fs=require('fs');
let src=fs.readFileSync('demo_engine.js','utf8');const R=(a,c)=>{if(!src.includes(a))throw Error(a);src=src.split(a).join(c)};
R("hp: CARD[k].hp, mx: CARD[k].hp","hp: CARD[k].hp*PW.c, mx: CARD[k].hp*PW.c");R("u.mx = 75","u.mx = 75*PW.c");R("e.hp -= d; e.hit","e.hp -= d*PW.c; e.hit");R("hp: f.hp, mx: f.hp","hp: f.hp*PW.f, mx: f.hp*PW.f");
R("boss: { hp: 90, sp: 8.6, bite: 7 },","boss: { hp: 90, sp: 8.6, bite: 7 },\n bossh: { hp: 45, sp: 8.6, bite: 7 },\n special: { hp: 12, sp: 9, bite: 1.6 },");
R("const q = G.q.shift(); let r, i = 0;","const q = G.q.shift(); let r, i = 0; const n3=q.k==='swarm'?3:1;");R("G.last = r; foe(G, q.k, r);","G.last = r; if(n3===3){for(let z=0;z<3;z++)foe(G,'tiny',r,408+z*24)}else foe(G, q.k, r);");
R("const own = G.n === 0 && G.q.length > 6 &&","const own = G.first && G.first-- > 0 &&");

const PW={c:1,f:1,shot:1};src=src.split("fy(u.r) - 38, d: 1 }").join("fy(u.r) - 38, d: PW.shot }");
const E=new Function('PW',src+';return {mk,step,place,up,trap,grab,can,at,CARD,NIGHT,cx,fy}')(PW);const {mk,step,place,up,trap,grab,can,at,CARD,NIGHT,cx}=E;
let bot=fs.readFileSync('/home/claude/fridge/bot.js','utf8');bot=bot.slice(bot.indexOf('function play'),bot.indexOf('const P={')).replace('const G=mk(n,deck,{});','const G=n.make(deck);n=1;');
const play=new Function('mk','step','place','up','trap','grab','can','at','CARD','NIGHT','cx',bot+';return play')(mk,step,place,up,trap,grab,can,at,CARD,NIGHT,cx);
const mul=(s)=>()=>{s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296};
const lerp=(a,b,t)=>a+(b-a)*t;
const W=['day','night','freezer'];
const FO={day:{B:'mold',S:'ant',T:'foil',F:'fly',X:'spill',boss:'leftover'},night:{B:'night-mold',S:'mini-mold',T:'jar-mold',F:'smell',X:'moth',boss:'august-tupper'},freezer:{B:'ice-mold',S:'crystal',T:'no-label-bag',F:'penguin',X:'frost',boss:'thing'}};
const L=[// διάρκεια, ράφια, εχθροί, κανόνας, νέο
[60,2,'B',null,'place-and-collect'],[70,2,'B',null,'boost'],[75,3,'B',null,'tap-move'],[80,3,'B','door-opens','door-opens'],[85,4,'BS',null,'ant'],[90,4,'BT',null,'foil'],[90,4,'BST','door-opens-often','door-opens-often'],[95,4,'BF',null,'fly'],[95,4,'STF','door-opens',null],[100,4,'BX',null,'spill'],[105,4,'BSTFX','door-opens','big-wave'],[135,4,'BSTFX','door-opens','boss'],
[85,4,'B',null,'night'],[90,4,'BS',null,'mini-mold'],[95,4,'BS','dark','dark'],[95,4,'BT',null,'jar-mold'],[105,4,'BTF',null,'smell'],[105,4,'SF','dark',null],[110,4,'BX',null,'moth'],[110,4,'TF',null,'pairs'],[110,4,'BSF','blackout','blackout'],[115,4,'STX','dark',null],[120,4,'BSTFX',null,'two-waves'],[135,4,'BSTFX','dark','boss'],
[95,4,'B',null,'ice-mold'],[100,4,'B','cold','cold'],[100,4,'BS','cold','crystal'],[105,4,'BT',null,'no-label-bag'],[105,4,'BF','cold','penguin'],[110,4,'STF','cold',null],[110,4,'BX',null,'frost'],[115,4,'TX','cold','pairs'],[115,4,'SF','blizzard','blizzard'],[120,4,'BTFX','low-ice','low-ice'],[125,4,'BSTFX','cold','three-waves'],[150,4,'BSTFX','cold','boss']];
const LV=(n)=>{const p=[[1,1],[4,1.1],[8,1.6],[12,2.2],[18,2.8],[24,3.1],[30,3.4],[36,3.7],[48,4.2],[60,4.6],[84,5]];for(let i=1;i<p.length;i++)if(n<=p[i][0])return lerp(p[i-1][1],p[i][1],(n-p[i-1][0])/(p[i][0]-p[i-1][0]));return 5};
const HP=(n)=>n<=12?1:n<=24?lerp(1,1.2,(n-13)/11):n<=36?lerp(1.2,1.45,(n-25)/11):n<=72?+(1.35*HP(n-36)).toFixed(3):lerp(1.75,2,(n-73)/11);
const COST={B:1,S:1.15,T:2,F:1.1,X:1.5};const DK={B:'mold',S:'swarm',T:'foil',F:'smell',X:'special',Z:'boss',z:'bossh'};
function waves(n,dur,foes,dens,boss,peaks){const r=mul(n*7919+13),out=[];let budget=dens*dur/8,t=n<=3?7:9;const end=dur-11,F=[...foes];const times=[];
 const K=Math.max(4,Math.round(budget/ (F.reduce((a,f)=>a+COST[f],0)/F.length)));
 for(let i=0;i<K;i++){const u=(i+.35)/K;times.push(t+(end-t)*Math.pow(u,.72))}
 if(peaks)for(let p=1;p<=peaks;p++){const c=t+(end-t)*p/peaks;for(let i=0;i<K;i++)if(Math.abs(times[i]-c)<dur*.07)times[i]=lerp(times[i],c,.6)}
 times.sort((a,b)=>a-b).forEach((x,i)=>{const lim=i<2&&n<=36?1:F.length;let f=F[Math.floor(r()*lim)];if(n<=36&&F.length>1&&i===2)f=F[F.length-1];out.push([+x.toFixed(1),f])});
 if(n===84)[.3,.5,.7].forEach(q=>out.push([+(dur*q).toFixed(1),'z']));else if(boss)out.push([+(dur*.64).toFixed(1),'Z']);return out.sort((a,b)=>a[0]-b[0])}
const deckFor=(n)=>n<=3?['reb','yogurt','feta']:n<=5?['yogurt','reb','feta','onion']:n<22?['yogurt','reb','feta','onion','rodi']:n<34?['yogurt','reb','feta','rodi','melon']:['yogurt','reb','feta','rodi','octo'];
const mid={d:1.6,grab:.85,multi:0,idle:.2,tap:1};
function rate(lv,N){PW.f=lv.hp;PW.c=1+.1*(LV(lv.n)-1);PW.shot=lv.n<=2?.7:1;let w=0;const deck=deckFor(lv.n);
 const st={make:(d)=>{const G=mk(1,d,{});G.dur=lv.dur;G.lanes=lv.sh===4?[0,1,2,3]:lv.sh===3?[1,2,3]:[1,2];G.q=lv.w.map(x=>({t:x[0],k:DK[x[1]]}));G.ice=lv.n===1?100:lv.rule==='low-ice'?100:150;G.first=lv.n<=4?2:0;return G}};
 for(let i=0;i<N;i++)w+=play(st,deck,mid).w;return w/N}
const goal=(n)=>n<=4?.97:[12,24,36].includes(n)?.68:n<12?.86:n<24?.81:n<=36?.76:.58;
const res=[];const from=+process.argv[2]||1,to=+process.argv[3]||84;
for(let n=from;n<=to;n++){const b=n<=36?L[n-1]:n<=72?[Math.max(95,L[n-37][0]),4,n<=40?'BST':L[n-37][2],L[n-37][3],null]:[lerp(120,150,(n-73)/11)|0,4,'BSTFX',null,null];const boss=[12,24,36,48,60,72,84].includes(n)||(n>72&&n%4===0);
 const peaks={11:1,23:2,35:3}[n]||(n>72?2:0);let lo=.35,hi=3.4,best=null;const mkl=(d)=>({n,dur:b[0],sh:b[1],hp:+HP(n).toFixed(3),rule:b[3],w:waves(n,b[0],b[2],d,boss,peaks)});
 if(n<=4){const d=[.62,.72,.8,.95][n-1];best=mkl(d);best.d=d;best.r=rate(best,200)}else{for(let i=0;i<8;i++){const d=(lo+hi)/2,l=mkl(d),r=rate(l,120);if(r>goal(n))lo=d;else hi=d;if(!best||Math.abs(r-goal(n))<Math.abs(best.r-goal(n)))best={...l,d,r}}best.r=rate(best,300)}
 best.foes=b[2];best.intro=b[4];best.boss=boss;res.push(best);console.log(n,'d',best.d.toFixed(2),'κύματα',best.w.length,'hp',best.hp,'νίκες',(best.r*100).toFixed(0)+'%')}
fs.writeFileSync(`lv_${from}.json`,JSON.stringify(res));module.exports={};
