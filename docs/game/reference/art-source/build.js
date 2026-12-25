const fs=require('fs'),path=require('path'),sharp=require('sharp');const {Resvg}=require('@resvg/resvg-js');const {optimize}=require('svgo');
const A=require('./art.js');const {P,LN,LN2,E,RR,eyes,badEye,FOOD,BAD,TAP,O,FX,Rec}=A;const {LA}=require('./rec.js');
const OUT='out/frontend/src/game/assets';fs.rmSync('out',{recursive:true,force:true});
const write=(p,s)=>{const f=path.join(OUT,p);fs.mkdirSync(path.dirname(f),{recursive:true});s=optimize(s,{multipass:true,plugins:[{name:'preset-default',params:{overrides:{cleanupIds:false}}}]}).data;fs.writeFileSync(f,s);return s};
const rec=(fn)=>{const c=new Rec();fn(c);return c};
const NAME={yogurt:'yogurt',reb:'chickpeas',feta:'feta',onion:'onion',rodi:'pomegranate',octo:'octopus',melon:'watermelon',olives:'olives',tomato:'tomato',corn:'corn',sardines:'sardines',pasta:'pasta',egg:'egg',halloumi:'halloumi',broccoli:'broccoli',apple:'apple',orange:'orange',mandarin:'mandarin',chicken:'chicken',soup:'lentil-soup',peas:'peas',banana:'banana',shrimp:'shrimp',strawberries:'strawberries',spinach:'spinach',salmon:'salmon',souvlaki:'souvlaki'};
const ORDER='yogurt olives feta reb onion rodi tomato corn sardines pasta egg halloumi melon broccoli apple octo orange mandarin chicken soup peas banana shrimp strawberries spinach salmon souvlaki'.split(' ');
const FOE={mold:['mold',0],ant:['ant',0],foil:['foil',1],fly:['fly',0],spill:['spill',0],leftover:['leftover',2],cockroach:['cockroach',0],tiny:['mini-mold',0],jar:['jar-mold',1],smell:['smell',0],moth:['moth',0],boss:['august-tupper',2],icemold:['ice-mold',1],crystal:['crystal',0],bag:['no-label-bag',0],draft:['draft',0],frost:['frost',0],thing:['thing',2]};
const BF=[-42,-88,84,98],BE=[-44,-72,88,86],BB=[-52,-112,112,120],BT=[-36,-74,72,80],BX=[-20,-20,40,40];
const sprites={};// όνομα → {svg, box}
const add=(group,name,state,box,fn)=>{const c=rec(fn),s=c.svg(...box);write(`${group}/${name}/${state}.svg`,s);sprites[`${group}/${name}/${state}`]={svg:s,box};return c};
for(const k of ORDER){const n=NAME[k],f=FOOD[k];
 const a=add('foods',n,'idle',BF,c=>f(c,.2,9,1,1,0,0));const b=rec(c=>f(c,.75,9,1,1,0,0));if(a.o.join()!==b.o.join())add('foods',n,'idle-2',BF,c=>f(c,.75,9,1,1,0,0));
 const act=rec(c=>f(c,.2,.02,1,1,0,0));if(act.o.join()!==a.o.join())add('foods',n,'act',BF,c=>f(c,.2,.02,1,1,0,0));
 if(['feta','halloumi','egg'].includes(k)){add('foods',n,'dmg-1',BF,c=>f(c,.2,9,1,.5,0,0));add('foods',n,'dmg-2',BF,c=>f(c,.2,9,1,.2,0,0))}
 if(k==='rodi')add('foods',n,'swell',BF,c=>f(c,.2,9,1,1,1,0));
 const two=rec(c=>f(c,.2,9,2,1,0,0)),extra=two.o.filter(x=>x.includes('#FF5A1F')||false);const i=two.o.findIndex(x=>x.includes('fill="#FF5A1F"'));
 if(i>=0)add('foods',n,'band',BF,c=>{c.o.push(two.o[i],two.o[i+1])});
}
for(const k in FOE){const [n,ty]=FOE[k],bx=ty===2?BB:BE,S=k==='thing'?[1,2,3]:[0];
 for(const s of S)for(const [st,t,eat] of [['walk-1',.1,0],['walk-2',.42,0],['bite-1',.02,1],['bite-2',.2,1]])for(const hp of ty===1?[99,7]:[99])
  add('foes',n,(s?`s${s}-`:'')+(hp===7?'bare-':'')+st,bx,c=>{if(k==='tiny'&&0);BAD[k](c,k==='boss'&&st==='walk-2'?.8:t,{k,hp,eat,stage:s})});
 if(k==='boss')add('foes',n,'open',bx,c=>BAD.boss(c,.4,{k,hp:99,sp0:.35}))}
for(const [s,l,f] of [['idle',0,'idle'],['ready',.45,'idle'],['catch',1,'idle'],['chew-1',0,'yum'],['chew-2',.12,'yum'],['happy',.5,'yum'],['dizzy',0,'dizzy']])add('tap','tap',s,BT,c=>TAP(c,.33,l,f));
for(const k in FX)add('fx',k,'0',BX,c=>FX[k](c));
add('fx','ice-block','0',BF,c=>{c.save();c.globalAlpha=.45;P(c,'M-32 -48 L-22 -60 L20 -58 L33 -44 L32 2 L-32 3 Z','#BFE9FF',0);c.restore();P(c,'M-32 -48 L-22 -60 L20 -58 L33 -44 L32 2 L-32 3 Z',null,3.5);LN(c,'M-25 -40 l8 -9 M-25 -27 l5 -5 M25 -12 l-8 8','#FFFFFF',4.5)});
add('fx','ice-block','1',BF,c=>{c.save();c.globalAlpha=.4;P(c,'M-32 -48 L-22 -60 L20 -58 L33 -44 L32 2 L-32 3 Z','#BFE9FF',0);c.restore();P(c,'M-32 -48 L-22 -60 L20 -58 L33 -44 L32 2 L-32 3 Z',null,3.5);LN(c,'M4 -59 l-7 14 l9 7 l-8 13 M33 -34 l-13 5 l4 9 M-32 -14 l12 -3 l3 10',O,3)});
add('fx','wet','0',[-36,-10,72,20],c=>{E(c,0,0,32,5,'#BFE9FF',2.5);LN(c,'M-18 -1 h10 M4 1 h14','#FFFFFF',2.5)});
/* ---- UI ---- */
const ui=(n,b,fn)=>write(`ui/${n}.svg`,rec(fn).svg(...b));
const cube=(c,x,y,s,g)=>{c.save();c.translate(x,y);c.scale(s,s);c.rotate(g??.14);RR(c,-12,-12,24,24,6,'#A9E1FF',3.5);LN2(c,-5,-5,1,-7,3,'#FFFFFF');c.restore()};
ui('ice',[-18,-18,36,36],c=>cube(c,0,0,1.15));
ui('ice-tray',[0,0,200,96],c=>{RR(c,4,14,192,74,18,'#4F7BE8',5);LN(c,'M20 24 h90','#8FB0FF',4);for(let y=0;y<2;y++)for(let x=0;x<6;x++)RR(c,16+x*28.6,28+y*27,24,22,6,'#2F55B5',2.5)});
ui('ice-tray-full',[0,0,200,96],c=>{RR(c,4,14,192,74,18,'#4F7BE8',5);LN(c,'M20 24 h90','#8FB0FF',4);for(let y=0;y<2;y++)for(let x=0;x<6;x++){RR(c,16+x*28.6,28+y*27,24,22,6,'#A9E1FF',2.5);LN2(c,21+x*28.6,34+y*27,27+x*28.6,33+y*27,3,'#FFFFFF')}});
const bag=(c,open)=>{P(c,open?'M-34 -46 Q0 -34 34 -46 Q46 0 38 38 Q0 50 -38 38 Q-46 0 -34 -46 Z':'M-20 -34 Q0 -28 20 -34 Q48 -4 38 38 Q0 50 -38 38 Q-48 -4 -20 -34 Z','#CFE9FF',4.5);[[-14,20,1,.2],[10,24,1,-.3],[-2,2,.95,.5],[20,4,.8,0],[-22,0,.75,-.2]].forEach(q=>cube(c,...q));c.save();c.globalAlpha=.35;P(c,open?'M-34 -46 Q0 -34 34 -46 Q46 0 38 38 Q0 50 -38 38 Q-46 0 -34 -46 Z':'M-20 -34 Q0 -28 20 -34 Q48 -4 38 38 Q0 50 -38 38 Q-48 -4 -20 -34 Z','#CFE9FF',0);c.restore();LN(c,'M-30 8 q-1 14 2 22','#FFFFFF',5);if(!open){P(c,'M-20 -34 Q-26 -52 -14 -56 Q0 -48 14 -56 Q26 -52 20 -34 Q0 -28 -20 -34 Z','#CFE9FF',4.5);RR(c,-22,-39,44,9,4.5,'#FF5A1F',4)}};
ui('ice-bag',[-54,-64,108,116],c=>bag(c,0));ui('ice-bag-open',[-54,-64,108,116],c=>bag(c,1));
const lid=(c,col,o)=>{RR(c,9,3,8,6,3,col,o);RR(c,1,8,4,11,2,col,o);RR(c,21,8,4,11,2,col,o);RR(c,1.5,7,23,8,4,col,o)};
ui('lid',[-1,1,28,20],c=>lid(c,'#FF5A1F',2));ui('lid-empty',[-1,1,28,20],c=>lid(c,'#33468C',2));
ui('sound-on',[0,0,24,24],c=>{P(c,'M3 9h4l6-5v16l-6-5H3z','#F4F7FF',0);LN(c,'M16 8q3 4 0 8M19 5q5 7 0 14','#F4F7FF',2.4)});ui('sound-off',[0,0,24,24],c=>{P(c,'M3 9h4l6-5v16l-6-5H3z','#F4F7FF',0);LN(c,'M16 9l5 6M21 9l-5 6','#F4F7FF',2.4)});
ui('pause',[0,0,24,24],c=>LN(c,'M8 5v14M16 5v14','#F4F7FF',4.5));ui('play',[0,0,24,24],c=>P(c,'M7 4.5 L19 12 L7 19.5 Z','#F4F7FF',0));
ui('lock',[0,0,32,32],c=>{LN(c,'M10 15 v-4 a6 6 0 0 1 12 0 v4',O,6);LN(c,'M10 15 v-4 a6 6 0 0 1 12 0 v4','#9FB2C8',2.5);RR(c,6,14,20,14,4,'#9FB2C8',3);E(c,16,21,2.2,2.6,O)});
ui('melt',[0,0,32,32],c=>{P(c,'M16 3 Q27 16 24 22 Q21 29 16 29 Q11 29 8 22 Q5 16 16 3 Z','#8FD6FF',3);LN(c,'M12 19 q0 5 4 6','#FFFFFF',3)});
ui('finger',[0,0,56,64],c=>{P(c,'M20 30 V11 Q20 5 25.5 5 Q31 5 31 11 V26 Q37 23 39 28 Q45 26 46 32 Q51 32 51 38 Q51 56 34 58 Q22 58 17 48 L9 36 Q8 30 14 31 Z','#FFFFFF',4)});
for(const [w,a,b] of [['day','#BFE3FF','#FF8A2B'],['night','#2B3F8C','#A9C0FF'],['freezer','#8FC9E6','#FFFFFF']])ui('world-'+w,[0,0,48,48],c=>{RR(c,3,3,42,42,12,a,3.5);if(w==='day'){E(c,24,24,8.5,8.5,b,3);LN(c,'M24 9.5v2M24 36.5v2M9.5 24h2M36.5 24h2M14 14l1.5 1.5M32.5 32.5L34 34M34 14l-1.5 1.5M14 34l1.5-1.5',O,3)}if(w==='night')P(c,'M28 11 Q14 14 16 27 Q19 38 33 35 Q23 31 23 22 Q23 15 28 11 Z',b,3);if(w==='freezer'){c.translate(24,24);for(let i=0;i<3;i++){c.save();c.rotate(i*Math.PI/3);LN2(c,0,-13,0,13,5.5);LN2(c,0,-13,0,13,2.5,b);LN(c,'M-4 -11 l4 4 l4 -4 M-4 11 l4 -4 l4 4',O,2.5);c.restore()}}});
/* τίτλος με μαγνητάκια */
const mag=(lines,W,Hh,n)=>{let x9=0;const cols=['#D9430C','#B32587','#2F5BD7','#2E8B3E'],rot=[-4,3,-2,5,0,-5,4,-3];let i=0;const c=new Rec();lines.forEach((ln,li)=>{let x=8;for(const ch of ln){if(ch===' '){x+=22;continue}const g=LA.charToGlyph(ch),p=LA.getPath(ch,0,0,96).toPathData(2),w=LA.getAdvanceWidth(ch,96);c.save();c.translate(x+w/2,80+li*84);c.rotate(rot[i%8]*Math.PI/180);c.translate(-w/2,0);c.save();c.translate(3,4);c.em(p,`fill="${O}"`);c.restore();c.em(p,`fill="${cols[i%4]}"`);c.restore();x+=w+4;i++}x9=Math.max(x9,x)});write(`ui/${n}.svg`,c.svg(0,0,W||Math.ceil(x9+10),Hh,'<title>Fridge Fight</title>'))};
mag(['FRIDGE','FIGHT'],0,182,'title-stacked');mag(['FRIDGE FIGHT'],0,98,'title-line');
/* ---- κόσμοι 390×456 ---- */
const W=390,H=456,TOP=44,RH=100;
const board=(w)=>{const c=new Rec();const T={day:['#E6F0F9','#D5E3F0','#FFFFFF'],night:['#25356F','#2C3E7E','#3B4C8C'],freezer:['#7FB6D8','#8CC1E0','#C6E8F8']}[w];
 let defs='';c.fillStyle=T[0];c.beginPath();c.o.push(`<rect width="390" height="456" fill="${T[0]}"/>`);for(let x=26;x<W;x+=26)LN2(c,x,0,x,H,3,T[1]);
 if(w==='day'){defs='<defs><radialGradient id="g" gradientUnits="userSpaceOnUse" cx="195" cy="10" r="430"><stop stop-color="#FFF9DC"/><stop offset="1" stop-color="#FFF9DC" stop-opacity="0"/></radialGradient></defs>';c.o.push('<rect width="390" height="456" fill="url(#g)"/>')}
 if(w==='freezer'){c.o.push('<path fill="#D9F1FC" d="M0 0H390V26Q372 44 356 28Q340 50 320 26Q300 34 286 20Q262 42 240 22Q214 30 196 18Q170 40 150 20Q128 34 108 22Q88 48 66 26Q48 44 30 28Q14 50 0 34Z"/>');[[40,40],[92,46],[152,36],[262,38],[330,44],[368,40]].forEach(([x,h])=>P(c,`M${x-7} 6 L${x} ${h+16} L${x+7} 6 Z`,'#EAF8FF',0));[[60,110],[140,190],[300,130],[340,260],[90,330],[230,300],[190,400],[350,390]].forEach(([x,y],i)=>{c.save();c.translate(x,y);c.scale(.55+.1*(i%3),.55+.1*(i%3));c.globalAlpha=.35;FX.snow(c);c.restore()})}
 if(w==='night'){[[70,96],[330,190],[120,300],[300,404]].forEach(([x,y])=>{c.save();c.globalAlpha=.25;E(c,x,y,3,2,'#A9C0FF');E(c,x+9,y,3,2,'#A9C0FF');c.restore()})}
 RR(c,160,4,70,18,8,w==='day'?'#FFFFFF':T[2],3);return c.svg(0,0,W,H,defs)};
const shelf=(w)=>{const c=new Rec(),T={day:['#8FB2D6','#FFFFFF'],night:['#7F9CE0','#B9CEFF'],freezer:['#5F97BC','#F2FBFF']}[w];c.o.push(`<rect width="390" height="7" fill="${T[0]}"/><rect width="390" height="2.4" fill="${T[1]}"/><rect y="7" width="390" height="5" fill="#050918" opacity=".2"/>`);if(w==='freezer')[[18,14],[70,9],[122,17],[200,10],[262,15],[330,11],[372,16]].forEach(([x,h])=>c.o.push(`<path fill="#EAF8FF" d="M${x-5} 6L${x} ${6+h}L${x+5} 6Z"/>`));return c.svg(0,0,W,w==='freezer'?24:12)};
const blocked=(w)=>{const c=new Rec(),col={day:['#B9C9DD','#A9BCD3'],night:['#18234F','#1D2A5C'],freezer:['#5F97BC','#6AA3C8']}[w];[[14,58,60],[78,70,44],[130,40,68],[200,60,52],[268,48,74],[322,62,40]].forEach((b,i)=>{RR(c,b[0],78-b[2],b[1],b[2],8,col[i%2],0);if(i%2===0)RR(c,b[0]+8,70-b[2],b[1]-16,10,4,col[(i+1)%2],0);LN2(c,b[0]+10,90-b[2],b[0]+b[1]-14,90-b[2],4,col[(i+1)%2])});return c.svg(0,0,W,78)};
const edge=(w)=>{const k={day:['#6E8FB5',.55],night:['#050918',.85],freezer:['#2B5F82',.7]}[w];return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 62 456" width="62" height="456"><defs><linearGradient id="g"><stop stop-color="${k[0]}" stop-opacity="0"/><stop offset="1" stop-color="${k[0]}" stop-opacity="${k[1]}"/></linearGradient></defs><rect width="62" height="456" fill="url(#g)"/></svg>`};
const raw={};for(const w of ['day','night','freezer']){raw[w]={b:write(`worlds/${w}/board.svg`,board(w)),s:write(`worlds/${w}/shelf.svg`,shelf(w)),k:write(`worlds/${w}/blocked.svg`,blocked(w)),e:write(`worlds/${w}/edge.svg`,edge(w))};
 const c=new Rec(),T={day:['#F3F8FD','#CFE0F0'],night:['#1E2C61','#33468C'],freezer:['#8FC3E0','#DDF3FD']}[w];RR(c,3,3,352,252,20,T[0],6);for(const y of [88,170])c.o.push(`<rect x="6" y="${y}" width="346" height="6" fill="${T[1]}"/>`);if(w==='freezer')c.o.push('<path fill="#EAF8FF" d="M6 20Q6 6 20 6H338Q352 6 352 20V24Q338 36 324 22Q306 40 288 22Q262 32 240 18Q214 34 190 18Q160 34 136 20Q110 36 88 20Q64 40 42 22Q22 36 6 24Z"/>');if(w==='day')RR(c,150,10,58,11,5.5,'#FFFFFF',2.5);if(w==='night')[[300,120],[60,50],[250,210]].forEach(([x,y])=>{E(c,x,y,3,2.4,'#FFE45C');E(c,x+11,y,3,2.4,'#FFE45C')});write(`worlds/${w}/map.svg`,c.svg(0,0,358,258))}
write('worlds/door-slab.svg',`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 472" width="400" height="472"><rect width="400" height="472" fill="#C4D1E0"/><rect width="6" height="472" fill="${O}"/><rect x="24" y="130" width="14" height="210" rx="7" fill="#A9B8CA" stroke="${O}" stroke-width="4"/></svg>`);
write('worlds/light-beam.svg',`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 390 456" width="390" height="456"><defs><linearGradient id="g" x1="1" x2="0"><stop stop-color="#FFF6C8" stop-opacity=".95"/><stop offset="1" stop-color="#FFF6C8" stop-opacity="0"/></linearGradient></defs><path d="M390 0V456L0 380V76Z" fill="url(#g)"/></svg>`);
/* ---- κάρτες 120×150 ---- */
const CR={yogurt:'ice',olives:'shoot',feta:'wall',reb:'shoot',onion:'control',rodi:'burst',tomato:'shoot',corn:'shoot',sardines:'burst',pasta:'control',egg:'wall',halloumi:'wall',melon:'burst',broccoli:'control',apple:'shoot',octo:'shoot',orange:'shoot',mandarin:'shoot',chicken:'shoot',soup:'support',peas:'control',banana:'control',shrimp:'shoot',strawberries:'support',spinach:'support',salmon:'burst',souvlaki:'shoot'};
/* Βαθμίδα = ομάδα πακέτων (cards.json set): 0 αρχική, 1 ασυνήθιστη, 2 σπάνια, 3 επική. Το φόντο δείχνει ΜΟΝΟ πόσο δύσκολα βγαίνει. */
const TIER=[['#DDE9F5','#C3D6E8'],['#BDE7CE','#93D1AD','#D3F1DF'],['#8FC3FF','#5E9FF0','#B0D5FF'],['#6B4CC6','#4F359F','#8265DA']];
const tierOf=(k)=>{const i=ORDER.indexOf(k);return i<3?0:i<11?1:i<19?2:3};
const rays=(col,n)=>{let d='';for(let i=0;i<n;i++){const a=(i-.25)*2*Math.PI/n,b=(i+.25)*2*Math.PI/n,p=(t)=>`${(60+130*Math.cos(t)).toFixed(1)} ${(58+130*Math.sin(t)).toFixed(1)}`;d+=`M60 58L${p(a)}L${p(b)}Z`}return `<path d="${d}" fill="${col}"/>`};
const spark=(x,y,s)=>`<path d="M${x} ${y-s}Q${x+s*.16} ${y-s*.16} ${x+s} ${y}Q${x+s*.16} ${y+s*.16} ${x} ${y+s}Q${x-s*.16} ${y+s*.16} ${x-s} ${y}Q${x-s*.16} ${y-s*.16} ${x} ${y-s}Z" fill="#FFFFFF"/>`;
const backdrop=(t)=>{const q=TIER[t];let s=`<rect width="120" height="120" fill="${q[0]}"/>`;
 if(t===1)for(let y=0;y<5;y++)for(let x=0;x<7;x++)s+=`<circle cx="${x*20+(y%2?10:0)}" cy="${y*20+6}" r="4" fill="${q[2]}"/>`;
 if(t===2)s+=rays(q[2],12);if(t===3)s+=rays(q[2],16);
 s+=`<path d="M0 92H120V120H0Z" fill="${q[1]}"/>`;if(t===3)s+=[[13,21,8],[107,31,8.5],[9,60,4.5],[111,64,5],[30,9,4]].map((p)=>spark(...p)).join('');return s};
const card=(k)=>{const c=new Rec();c.o.push(backdrop(tierOf(k)));E(c,60,97,36,6,'#0B1230');c.o[c.o.length-1]=c.o[c.o.length-1].replace('/>',' opacity=".18"/>');c.save();c.translate(k==='salmon'?62:60,96);c.scale(1.36,1.36);FOOD[k](c,.2,9,1,1,0,0);c.restore();return c.svg(0,0,120,120)};
for(const k of ORDER)write(`cards/${NAME[k]}.svg`,card(k));
write('cards/back.svg',(()=>{const c=new Rec();c.o.push('<rect width="120" height="160" rx="14" fill="#B32587"/>');RR(c,8,8,104,144,9,'#C93A9C',0);cube(c,60,72,2.1);cube(c,38,104,1.1,-.3);cube(c,84,106,.9,.5);return c.svg(0,0,120,160)})());
/* ---- atlas ---- */
(async()=>{const S=3;const groups={foods:[],foes:[],fx:[]};
 for(const n in sprites){const g=n.startsWith('foods')?'foods':n.startsWith('foes')?'foes':'fx',q=sprites[n];const {data,info}=await sharp(new Resvg(q.svg,{fitTo:{mode:'zoom',value:S}}).render().asPng()).ensureAlpha().raw().toBuffer({resolveWithObject:true});let x0=1e9,y0=1e9,x1=-1,y1=-1;for(let y=0;y<info.height;y++)for(let x=0;x<info.width;x++)if(data[(y*info.width+x)*4+3]>2){if(x<x0)x0=x;if(x>x1)x1=x;if(y<y0)y0=y;if(y>y1)y1=y}
  if(x0<=0||y0<=0||x1>=info.width-1||y1>=info.height-1)console.log('ΚΟΒΕΤΑΙ',n,x0,y0,info.width-1-x1,info.height-1-y1);
  const w=x1-x0+1,h=y1-y0+1;groups[g].push({n,w,h,ax:-q.box[0]*S-x0,ay:-q.box[1]*S-y0,png:await sharp(data,{raw:{width:info.width,height:info.height,channels:4}}).extract({left:x0,top:y0,width:w,height:h}).png().toBuffer()})}
 for(const g in groups){const L=groups[g].sort((a,b)=>b.h-a.h),MW=2048;let x=2,y=2,rh=0;for(const s of L){if(x+s.w+2>MW){x=2;y+=rh+4;rh=0}s.x=x;s.y=y;x+=s.w+4;rh=Math.max(rh,s.h)}const MH=y+rh+2;
  await sharp({create:{width:MW,height:MH,channels:4,background:{r:0,g:0,b:0,alpha:0}}}).composite(L.map(s=>({input:s.png,left:s.x,top:s.y}))).webp({quality:90,alphaQuality:95}).toFile(`${OUT}/atlas/${(fs.mkdirSync(OUT+'/atlas',{recursive:true}),g)}.webp`);
  const J={image:`${g}.webp`,scale:S,width:MW,height:MH,sprites:{}};for(const s of L.sort((a,b)=>a.n<b.n?-1:1))J.sprites[s.n.replace(/^(foods|foes|fx|tap)\//,(m)=>m==='tap/'?'':'').replace(/\/0$/,'')]=[s.x,s.y,s.w,s.h,+s.ax.toFixed(1),+s.ay.toFixed(1)];fs.writeFileSync(`${OUT}/atlas/${g}.json`,JSON.stringify(J));console.log(g,L.length,MW+'x'+MH,(fs.statSync(`${OUT}/atlas/${g}.webp`).size/1024|0)+'KB')}
 fs.writeFileSync('roles.json',JSON.stringify(Object.fromEntries(ORDER.map(k=>[NAME[k],CR[k]]))));
 console.log(require('child_process').execSync(`find ${OUT} -name "*.svg" | wc -l; du -sh ${OUT}`).toString());
})();
module.exports={NAME,ORDER,FOE,raw,sprites};
