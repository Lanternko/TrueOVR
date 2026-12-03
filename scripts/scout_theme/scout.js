/* 球探報告清單：讀名單頁既有的全域 P／REAL／st／list()／render()，只負責畫面 */
(()=>{
if(typeof P==='undefined'||typeof st==='undefined'||typeof list!=='function'||typeof render!=='function')return;
const wrap=document.querySelector('.wrap'),ctrl=wrap&&wrap.querySelector('.ctrl');
if(!ctrl||!P.length)return;
const has=k=>typeof P[0][k]==='number';
const AB=[['outside','外線'],['inside','內線'],['handle','持球'],['offball','無球'],['play','組織'],['rebound','籃板'],['perim','外防'],['help','護框']].filter(a=>has(a[0]));
if(AB.length<3)return;
const OFF=[['threeValue','三分'],['mid','中距離'],['short','近框'],['ft','罰球'],['foulDraw','造犯規'],['creation','持球進攻'],['pass','傳球'],['tovSkill','少失誤'],['gravity','引力'],['spot','空檔射手'],['cutroll','切入順下']].filter(a=>has(a[0]));
const DEF=[['onBall','單防'],['pressure','壓迫'],['help','護框'],['rebound','籃板']].filter(a=>has(a[0]));
const hasD=has('dovr');
const STY=[['ovr','全部'],['outside','射手'],['inside','禁區'],['handle','持球'],['play','組織'],['offball','無球'],['rebound','籃板'],['perim','外防'],['help','護框'],['dovr','進步']].filter(a=>has(a[0]));
const RL=typeof REAL!=='undefined'?REAL:{},TC=typeof TEAM_COLORS!=='undefined'?TEAM_COLORS:{},RK=typeof ROOKIES!=='undefined'?ROOKIES:new Set();
const E=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const tm=p=>String(p.team).split('/').pop();
const tc=p=>{const c=TC[tm(p)];return (c&&c[2])||'#5B6676'};
const f1=v=>typeof v==='number'?v.toFixed(1):'–',pc=v=>typeof v==='number'?(v*100).toFixed(1)+'%':'–';
const feet=i=>Math.floor(i/12)+"'"+(i%12)+'"';
const byName=n=>P.find(p=>p.name===n);

/* 聯盟基準：有固定上場的球員的中位數與前一成 */
let pool=P.filter(p=>p.gp>=5&&p.min>=12);if(pool.length<40)pool=P;
const L={};
for(const [k] of [...AB,...OFF,...DEF,['offR'],['defR']]){
  if(!has(k))continue;
  const a=pool.map(p=>p[k]).sort((x,y)=>x-y),q=f=>a[Math.min(a.length-1,Math.floor(f*a.length))];
  L[k]={p50:q(.5),p90:q(.9)};
}
/* 刻度：99 是頂（畫在軌道 86% 處），超過 99 的異常值可以越線但不超出軌道；雷達外框＝99，超過的往框外長 */
const LO=30,TOP=99,K=.86,u=v=>(v-LO)/(TOP-LO);
const pct=v=>Math.max(2,Math.min(100,u(v)*K*100)),nz=v=>Math.max(.04,Math.min(1.25,u(v))),P99=K*100;
const cls=(k,v)=>v>=L[k].p90?'s':v>=L[k].p50?'a':'';
const tags=p=>AB.map(([k,n])=>[n,p[k]-L[k].p90]).filter(x=>x[1]>=0).sort((a,b)=>b[1]-a[1]).slice(0,2).map(x=>x[0]);
const tier=v=>{const r=Math.round(v);return 't'+(r>=100?6:r>=90?4:r>=80?3:r>=70?2:1)};
const delta=(d,fo)=>{const c=d>=.5?'up':d<=-.5?'down':'flat';return '<span class="sc-delta sc-'+c+(fo?' fo':'')+'">'+(c==='up'?'▲':c==='down'?'▼':'–')+' '+Math.abs(d).toFixed(1)+'</span>'};
const face=p=>{const r=RL[p.name];return r&&r.id?'<img alt="" loading="lazy" decoding="async" src="https://cdn.nba.com/headshots/nba/latest/260x190/'+r.id+'.png" onerror="this.remove()">':''};
const sur=n=>{const a=n.split(' ');while(a.length>1&&/^(jr|sr|ii|iii|iv|v)\.?$/i.test(a[a.length-1]))a.pop();return a[a.length-1]};
const ini=p=>{const a=p.name.split(' ');return E((a[0][0]+(a.length>1?a[a.length-1][0]:'')).toUpperCase())};
/* 傷兵與戰績：讀球隊頁同一份 teams-data.json（只有本季頁才用） */
let INJ={},REC={},ROT={},INJT={},FORM=null;
const injI=p=>{const r=RL[p.name],x=r&&INJ[r.id];if(!x)return '';
  const t=(x.status==='Out'?'傷停':'每日觀察')+(x.injury?'：'+x.injury:'')+(x.returnDate?'，預計 '+x.returnDate.slice(5).replace('-','/')+' 回歸':'');
  return '<i class="sc-inj'+(x.status==='Out'?'':' dtd')+'" title="'+E(t)+'" aria-label="'+E(t)+'"></i>'};
const g5=p=>{const r=RL[p.name];return (r&&Array.isArray(r.g5))?r.g5:[]};
function spark(p){
  const w=96,h=24,g=g5(p).map(x=>x[17]).filter(v=>typeof v==='number').reverse();
  if(g.length<2)return '<svg class="sc-spark" width="'+w+'" height="'+h+'" aria-hidden="true"></svg>';
  const mx=Math.max(...g,12),bw=(w-12)/5;
  return '<svg class="sc-spark" width="'+w+'" height="'+h+'" role="img" aria-label="近 '+g.length+' 場單場評分">'+g.map((v,i)=>{const bh=Math.max(2,v/mx*h);return '<rect x="'+(i*(bw+3)).toFixed(1)+'" y="'+(h-bh).toFixed(1)+'" width="'+bw.toFixed(1)+'" height="'+bh.toFixed(1)+'" fill="'+(i===g.length-1?'var(--s-hi)':'var(--s-lo)')+'"/>'}).join('')+'</svg>';
}
const eq=(p,fo)=>'<span class="sc-eq'+(fo?' hasfo':'')+'">'+AB.map(([k,n])=>'<span class="'+cls(k,p[k])+(k===fo?' fo':'')+'"><em>'+Math.round(p[k])+'</em><span class="c"><span class="f" style="width:'+pct(p[k])+'%"></span></span><u>'+n+'</u></span>').join('')+'</span>';
const hbar=(p,[k,n])=>'<div class="sc-hb '+cls(k,p[k])+'"><span>'+n+'</span><b>'+(p[k]>=99?'99+':Math.round(p[k]))+'</b><div class="t"><div class="f" style="width:'+pct(p[k])+'%"></div><div class="m" style="left:'+pct(L[k].p50)+'%"></div><div class="t99" style="left:'+P99+'%"></div></div></div>';

function radar(p,v){
  const S=340,c=S/2,R=c-70,n=AB.length;
  const pt=(i,r)=>{const a=-Math.PI/2+i*2*Math.PI/n;return [c+Math.cos(a)*r,c+Math.sin(a)*r]};
  const xy=a=>a.map(x=>x.toFixed(1)).join(',');
  const poly=f=>AB.map(([k],i)=>xy(pt(i,R*f(k)))).join(' ');
  let s='<svg class="sc-radar" viewBox="0 0 '+S+' '+S+'" role="img" aria-label="'+E(p.name)+(v?' 對 '+E(v.name):'')+' 八項能力">';
  s+=[(70-LO)/(TOP-LO),1].map(f=>'<polygon class="ring'+(f===1?' top':'')+'" points="'+AB.map((_,i)=>xy(pt(i,R*f))).join(' ')+'"/>').join('');
  s+=AB.map((_,i)=>{const [x,y]=pt(i,R);return '<line class="axis" x1="'+c+'" y1="'+c+'" x2="'+x.toFixed(1)+'" y2="'+y.toFixed(1)+'"/>'}).join('');
  s+='<polygon class="avg" points="'+poly(k=>nz(L[k].p50))+'"/>';
  if(v)s+='<polygon class="vs" points="'+poly(k=>nz(v[k]))+'"/>';
  s+='<polygon class="me" points="'+poly(k=>nz(p[k]))+'"/>';
  s+=AB.map(([k,nm],i)=>{const [x,y]=pt(i,R*1.25+24);
    return '<text class="'+(p[k]>=L[k].p90?'hi':'')+'" x="'+x.toFixed(1)+'" y="'+(y-10).toFixed(1)+'">'+nm+'</text><text class="v" x="'+x.toFixed(1)+'" y="'+(y+10).toFixed(1)+'">'+Math.round(p[k])+(v?'<tspan class="d"> · </tspan><tspan class="o">'+Math.round(v[k])+'</tspan>':'')+'</text>'}).join('');
  s+='<text class="r99" x="'+(c+4)+'" y="'+(c-R+9)+'">99</text>';
  return s+'</svg>';
}

/* ---------- 版面 ---------- */
const mk=(id,cls)=>{const d=document.createElement('div');d.id=id;if(cls)d.className=cls;return d};
const ttl=mk('scTtl','sc-ttl'),lead=mk('scLead'),bar=mk('scBar'),legend=mk('scLegend'),listEl=mk('scList'),more=mk('scMore');
const card=document.getElementById('card');
wrap.insertBefore(lead,card||ctrl);wrap.insertBefore(ttl,lead);
const tbox=wrap.querySelector(':scope>.tbox');
ctrl.after(bar,legend,listEl,more);
const ms=document.getElementById('modeSeg');
if(ms&&ms.previousElementSibling&&ms.previousElementSibling.classList.contains('lbl'))ms.previousElementSibling.classList.add('lbl-mode');
bar.innerHTML='<div class="sc-chips" role="group" aria-label="球風排序">'+STY.map(([k,n])=>'<button type="button" class="sc-chip" data-sty="'+k+'">'+n+'</button>').join('')+'</div>'
  +'<div class="sc-mode" role="group" aria-label="顯示方式"><button type="button" data-m="report">報告</button><button type="button" data-m="table">完整表格</button></div>';
legend.innerHTML='<span id="scCount"></span><span class="sc-q" tabindex="0" title="能力數字：白色＝聯盟前一成、灰色＝高於平均、暗灰＝低於平均。總評顏色：紫 100 以上、金 90 以上、藍 80 以上、白 70 以上、灰 70 以下。近況＝最近幾場的表現比平常高或低多少。">?</span>';

let mode='report';try{if(localStorage.getItem('bbac.scout')==='table')mode='table'}catch(e){}
let open=null,vs='',shown=40,arr=[];
const STEP=40;

/* 置頂：第一隊（兩後衛、兩前鋒、一中鋒，依總評）；球隊頁換成該隊的第一隊 */
const grp=p=>{const s=String(p.pos);return s==='C'?'C':/G$/.test(s)?'G':'F'};
const GN={G:'後衛',F:'前鋒',C:'中鋒'};
/* 由左到右：後衛→前鋒→中鋒，組內 PG→SG→SF→PF→C，同位置矮的在左 */
const POS_O={G:0,F:1,C:2},POS_D={PG:0,SG:1,SF:2,PF:3,C:4},posD=p=>{const v=POS_D[String(p.pos)];return v==null?2:v};
const posCmp=(a,b)=>POS_O[grp(a)]-POS_O[grp(b)]||posD(a)-posD(b)||(a.ht||0)-(b.ht||0)||b.ovr-a.ovr;
function five(src){
  const need={G:2,F:2,C:1},out=[],rest=[];
  for(const p of [...src].sort((a,b)=>b.ovr-a.ovr)){const g=grp(p);if(need[g]>0){need[g]--;out.push(p)}else rest.push(p)}
  while(out.length<5&&rest.length)out.push(rest.shift());
  return out.sort(posCmp);
}
let leadKey=null;
const ZH={PG:'控球後衛',SG:'得分後衛',SF:'小前鋒',PF:'大前鋒',C:'中鋒'};
function buildLead(team,pos){
  const key=team+'|'+pos;if(leadKey===key)return;leadKey=key;
  const base=team==='ALL'?P:team==='ROOKIE'?P.filter(p=>RK.has(p.name)):P.filter(p=>tm(p)===team);
  const all=pos==='ALL'?base:base.filter(p=>p.pos===pos);
  let src=all.filter(p=>p.gp>=5&&p.min>=12);if(src.length<5)src=all;
  if(!src.length){lead.innerHTML='';return}
  /* 全部：第一隊（兩後衛兩前鋒一中鋒）；點了位置：該位置依總評前五，版面不變 */
  const fv=pos==='ALL'?five(src):[...src].sort((a,b)=>b.ovr-a.ovr).slice(0,5),avg=fv.reduce((s,p)=>s+p.ovr,0)/fv.length;
  const season=(document.querySelector('.mbrand small')||{}).textContent||'';
  const mv=(a,f)=>a.map(x=>'<button type="button" class="sc-mv" data-go="'+E(x.name)+'"><b>'+E(x.name)+'</b>'+f(x)+'</button>').join('');
  const big=k=>x=>'<span class="sc-delta">'+Math.round(x[k])+'</span>';
  const rv=(k,d)=>x=>'<span class="sc-delta">'+((RL[x.name]||{})[k]||0).toFixed(d)+'</span>';
  let side='';
  if(team!=='ALL'&&team!=='ROOKIE'){
    const q=all.filter(x=>(RL[x.name]||{}).gp>0),top=k=>[...q].sort((a,b)=>(RL[b.name][k]||0)-(RL[a.name][k]||0)).slice(0,3);
    side='<div><h3>前三得分</h3>'+mv(top('pts'),rv('pts',1))+'</div><div><h3>前三出場時間</h3>'+mv(top('mpg'),x=>rv('mpg',1)(x).replace('</span>',' 分鐘</span>'))+'</div>';
  }else if(hasD){
    let q=all.filter(x=>x.gp>=5&&x.min>=15);if(q.length<6)q=all.filter(x=>x.gp>=1);
    const ups=[...q].sort((a,b)=>b.dovr-a.dovr).slice(0,3),dns=[...q].sort((a,b)=>a.dovr-b.dovr).filter(x=>!ups.includes(x)).slice(0,3);
    side='<div><h3>比季前進步最多</h3>'+mv(ups,x=>delta(x.dovr))+'</div><div><h3>比季前退步最多</h3>'+mv(dns,x=>delta(x.dovr))+'</div>';
  }else if(has('offR')&&has('defR')){
    side='<div><h3>進攻最強</h3>'+mv([...all].sort((a,b)=>b.offR-a.offR).slice(0,3),big('offR'))+'</div><div><h3>防守最強</h3>'+mv([...all].sort((a,b)=>b.defR-a.defR).slice(0,3),big('defR'))+'</div>';
  }
  const cardH=p=>{const nm=p.name.split(' '),first=nm.length>1?nm[0]:'',last=nm.length>1?nm.slice(1).join(' '):p.name,o=p.ovr.toFixed(1).split('.');
    return '<button type="button" class="sc-ft" data-go="'+E(p.name)+'" style="--tc:'+tc(p)+'">'
      +'<span class="sc-ftph"><span class="sc-ftpos">'+(pos==='ALL'?GN[grp(p)]:'第 '+(fv.indexOf(p)+1)+' 名')+'</span>'+injI(p)+'<span class="sc-ftini">'+ini(p)+'</span>'+face(p)+'</span>'
      +'<span class="sc-ftnm'+(last.length>11?' lg':'')+'">'+(first?'<small>'+E(first)+'</small>':'')+E(last)+'</span>'
      +'<span class="sc-ftft"><span class="sc-ftmeta">'+E(tm(p))+' · '+E(p.pos)+'</span><span class="sc-ftov '+tier(p.ovr)+'">'+o[0]+'<small>.'+o[1]+'</small></span></span></button>'};
  lead.innerHTML='<div class="sc-ftwrap"><div class="sc-fthd"><span><span class="sc-kick"><i></i>'+E(season)+' '+(team==='ALL'?'聯盟':team==='ROOKIE'?'新秀':E(team)+' ')+(pos==='ALL'?'第一隊':(ZH[pos]||E(pos))+'前 '+fv.length+' 名')+'</span>'
    +(REC[team]?'<span class="sc-ftrec"><b>'+REC[team][0]+'</b>勝<b>'+REC[team][1]+'</b>敗</span>':'')+'</span>'
    +'<span class="sc-ftavg">平均總評 <b class="'+tier(avg)+'">'+avg.toFixed(1)+'</b></span></div>'
    +'<div class="sc-ftrow">'+fv.map(cardH).join('')+'</div></div>'
    +(side?'<aside class="sc-side">'+side+'</aside>':'');
}

function row(p,i){
  const r=RL[p.name]||{},o=p.ovr.toFixed(1).split('.'),fo=AB.some(a=>a[0]===st.sort)?st.sort:null,on=open===p.name;
  const tg=tags(p).map(t=>'<span class="sc-tag">'+t+'</span>').join('')+(RK.has(p.name)?'<span class="sc-tag rk">新秀</span>':'');
  const s3=(v,n)=>'<span><b class="'+(v>=90?'hi':'')+'">'+(typeof v==='number'?(v>=99?'99+':Math.round(v)):'–')+'</b><span>'+n+'</span></span>';
  const fd=st.sort==='dovr'&&hasD?[p.dovr,'比季前',1]:has('form')?[p.form,'近況',0]:hasD?[p.dovr,'比季前',0]:null;
  return '<article class="sc-row'+(i<3&&!st.asc?' t3':'')+(on?' open':'')+'" style="--tc:'+tc(p)+'" data-n="'+E(p.name)+'">'
    +'<button type="button" class="sc-head" aria-expanded="'+on+'">'
    +'<span class="sc-rk">'+(i+1)+'</span>'
    +'<span class="sc-av"><span class="sc-avc">'+ini(p)+face(p)+'</span>'+injI(p)+'</span>'
    +'<span class="sc-nm"><b>'+E(p.name)+'</b><span>'+E(p.team)+' · '+E(p.pos)+tg+'</span></span>'
    +'<span class="sc-ov '+tier(p.ovr)+'">'+o[0]+'<small>.'+o[1]+'</small></span>'
    +'<span class="sc-st">'+(has('offR')?s3(p.offR,'進攻')+s3(p.defR,'防守'):s3(r.pts,'得分')+s3(r.reb,'籃板'))+'</span>'
    +'<span class="sc-tr">'+(fd?delta(fd[0],fd[2])+'<span class="sc-trl">'+fd[1]+'</span>':'')+'</span>'
    +eq(p,fo)
    +'<span class="sc-car"></span></button><div class="sc-body">'+(on?body(p):'')+'</div></article>';
}
function body(p){
  const r=RL[p.name]||{},v=vs&&vs!==p.name?byName(vs):null,rv=v?(RL[v.name]||{}):null,g=g5(p);
  const opts=[...P].sort((a,b)=>b.ovr-a.ovr).filter(x=>x.name!==p.name).map(x=>'<option value="'+E(x.name)+'"'+(v&&x.name===v.name?' selected':'')+'>'+E(x.name)+'（'+E(tm(x))+'）</option>').join('');
  const c1='<div><label class="sc-vs"><span>跟誰比</span><select class="sc-sel" aria-label="選一位球員比較"><option value="">不比較</option>'+opts+'</select></label>'
    +radar(p,v)+'<div class="sc-lg"><span><i></i>'+E(p.name)+'</span>'+(v?'<span><i class="v"></i>'+E(v.name)+'</span>':'')+'<span><i class="a"></i>聯盟平均</span></div></div>';
  let c2;
  if(v){
    const line=(n,a,b,bar)=>'<div class="l'+(a>=b?' win':'')+'">'+(bar?'<div class="bar"><i style="width:'+pct(a)+'%"></i></div>':'')+'<b>'+(bar?Math.round(a):a.toFixed(1))+'</b></div><div class="c">'+n+'</div><div class="r'+(b>a?' win':'')+'"><b>'+(bar?Math.round(b):b.toFixed(1))+'</b>'+(bar?'<div class="bar"><i style="width:'+pct(b)+'%"></i></div>':'')+'</div>';
    const head=[['ovr','總評']].concat(has('offR')?[['offR','進攻'],['defR','防守']]:[]);
    c2='<div><div class="sc-cmph"><b>'+E(p.name)+'</b><i>逐項比較</i><b>'+E(v.name)+'</b></div><div class="sc-cmp">'
      +head.map(([k,n])=>line(n,p[k],v[k],k!=='ovr')).join('')+'<div class="sepr"></div>'+AB.map(([k,n])=>line(n,p[k],v[k],true)).join('')+'</div></div>';
  }else{
    c2='<div><details class="sc-adv"><summary>進階數據<small>進攻 '+OFF.length+' 項・防守 '+DEF.length+' 項</small></summary>'+(has('offR')?'<h4>進攻<b>'+Math.round(p.offR)+'</b></h4>':'<h4>進攻</h4>')+OFF.map(a=>hbar(p,a)).join('')
      +(has('defR')?'<h4>防守<b>'+Math.round(p.defR)+'</b></h4>':'<h4>防守</h4>')+DEF.map(a=>hbar(p,a)).join('')+'</details></div>';
  }
  const st4=(x,lab)=>(lab||'')+'<div><b>'+f1(x.pts)+'</b>得分</div><div><b>'+f1(x.reb)+'</b>籃板</div><div><b>'+f1(x.ast)+'</b>助攻</div><div><b>'+pc(x.ts)+'</b>真實命中率</div>';
  const games=g.length?'<table class="sc-g5"><tr><th>日期</th><th>對手</th><th></th><th>分鐘</th><th>得分</th><th>籃板</th><th>助攻</th>'+(typeof g[0][17]==='number'?'<th>評分</th>':'')+'</tr>'
    +g.map(x=>'<tr><td>'+E(x[0])+'</td><td>'+E(x[1])+'</td><td class="'+(x[2]==='W'?'sc-up':'sc-down')+'">'+(x[2]==='W'?'勝':'敗')+'</td><td>'+E(x[3])+'</td><td>'+E(x[4])+'</td><td>'+E(x[5])+'</td><td>'+E(x[6])+'</td>'+(typeof x[17]==='number'?'<td class="gs">'+x[17].toFixed(1)+'</td>':'')+'</tr>').join('')+'</table>'
    :'<p class="sc-none">沒有近期出賽紀錄</p>';
  const c3='<div><h4>場均'+(r.gp?'<b>'+r.gp+' 場</b>':'')+'</h4>'
    +(v?'<div class="sc-stats two">'+st4(r,'<em class="me">'+E(sur(p.name))+'</em>')+st4(rv,'<em class="ot">'+E(sur(v.name))+'</em>')+'</div>':'<div class="sc-stats">'+st4(r)+'</div>')
    +'<h4>近 '+(g.length||5)+' 場</h4>'+games+'</div>';
  return c1+c2+c3;
}

function draw(){
  document.body.classList.toggle('sc-on',mode==='report');
  bar.querySelectorAll('[data-m]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.m===mode)));
  bar.querySelectorAll('[data-sty]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.sty===st.sort&&!st.asc)));
  const tt=st.rk?'新秀':st.team&&st.team!=='ALL'?st.team+' 球員':'球員';if(ttl.textContent!==tt)ttl.textContent=tt;ttl.hidden=mode!=='report';
  lead.hidden=!!String(st.q||'').trim();
  if(!lead.hidden)buildLead(st.rk?'ROOKIE':(st.team||'ALL'),st.pos||'ALL');
  if(mode!=='report')return;
  arr=list();
  const oi=open?arr.findIndex(p=>p.name===open):-1;
  if(oi<0)open=null;
  shown=Math.min(arr.length,Math.max(STEP,oi+1));
  listEl.innerHTML=arr.length?arr.slice(0,shown).map(row).join(''):'<div class="sc-empty">沒有符合條件的球員。放寬位置或球隊試試。</div>';
  document.getElementById('scCount').textContent='顯示 '+arr.length+' / '+P.length;
}
function grow(){
  if(mode!=='report'||shown>=arr.length)return;
  const a=arr.slice(shown,shown+STEP);
  listEl.insertAdjacentHTML('beforeend',a.map((p,i)=>row(p,shown+i)).join(''));
  shown+=a.length;
}
if('IntersectionObserver' in window)new IntersectionObserver(es=>{if(es.some(e=>e.isIntersecting))grow()},{rootMargin:'900px 0px'}).observe(more);
else addEventListener('scroll',()=>{if(more.getBoundingClientRect().top<innerHeight+900)grow()},{passive:true});

function setOpen(n,scroll){
  open=open===n&&!scroll?null:n;
  listEl.querySelectorAll('.sc-row').forEach(x=>{
    const on=x.dataset.n===open,b=x.querySelector('.sc-body');
    x.classList.toggle('open',on);x.querySelector('.sc-head').setAttribute('aria-expanded',String(on));
    if(on&&!b.firstChild)b.innerHTML=body(byName(open));
    if(!on&&b.firstChild)b.innerHTML='';
  });
  if(scroll){const el=listEl.querySelector('.sc-row.open');if(el)el.scrollIntoView({block:'start',behavior:matchMedia('(prefers-reduced-motion:reduce)').matches?'auto':'smooth'})}
}
function go(n){
  if(mode!=='report'){mode='report';try{localStorage.setItem('bbac.scout',mode)}catch(e){}}
  st.pos='ALL';if(st.rk&&!RK.has(n))st.rk=false;if(st.team!=='ALL'&&!P.some(p=>p.name===n&&tm(p)===st.team))st.team='ALL';st.q='';st.sort='ovr';st.asc=false;st.page=0;st.extra=0;
  const q=document.getElementById('q');if(q)q.value='';
  open=n;render();
  while(shown<arr.length&&!arr.slice(0,shown).some(p=>p.name===n))grow();
  setOpen(n,true);
}
bar.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b)return;
  if(b.dataset.sty){st.sort=b.dataset.sty;st.asc=false;st.page=0;st.extra=0;render();}
  else if(b.dataset.m){mode=b.dataset.m;try{localStorage.setItem('bbac.scout',mode)}catch(_){}
    render();if(mode==='table'){try{if(typeof lockCols==='function')lockCols();if(typeof fitTable==='function')fitTable()}catch(_){}}}
});
lead.addEventListener('click',e=>{const b=e.target.closest('[data-go]');if(b)go(b.dataset.go)});
listEl.addEventListener('click',e=>{const h=e.target.closest('.sc-head');if(h)setOpen(h.closest('.sc-row').dataset.n)});
listEl.addEventListener('change',e=>{if(!e.target.classList.contains('sc-sel'))return;vs=e.target.value;const r=e.target.closest('.sc-row');r.querySelector('.sc-body').innerHTML=body(byName(r.dataset.n));const s=r.querySelector('.sc-sel');if(s)s.focus()});

/* 位置、球隊、搜尋沿用原本的控制項：原本的 render() 跑完就重畫清單 */
const base=window.render;
window.render=function(){const r=base.apply(this,arguments);try{draw()}catch(e){console.error(e)}return r};
draw();
/* 賽程：還沒開打的場次點開看兩隊比較。只算目前能上場的輪替（排除傷兵），各項依預估上場分鐘加權平均；先發＝分鐘最多的五人 */
function gamesInit(){
  const host=document.getElementById('gamesHost'),root=host&&host.shadowRoot,gl=root&&root.querySelector('#gl');
  if(!gl||gl.dataset.sc)return;gl.dataset.sc='1';
  const opened=new Set();
  const team=a=>{const r=ROT[a];if(!r)return null;
    const ps=r.map(x=>({x,p:byName(x.name)})).filter(o=>o.p);const w=ps.reduce((t,o)=>t+o.x.min,0);if(!w)return null;
    const av=k=>ps.reduce((t,o)=>t+o.x.min*o.p[k],0)/w;
    const o={st:[...r].sort((a,b)=>b.min-a.min).slice(0,5).map(x=>({x,p:byName(x.name)})).sort((a,b)=>a.p&&b.p?posCmp(a.p,b.p):0).map(o=>o.x)};
    for(const k of ['ovr','offR','defR',...AB.map(a=>a[0])])if(has(k))o[k]=av(k);
    return o};
  const shot=(x,side)=>'<span class="cv-av" title="'+E(x.name)+'"><img alt="" loading="lazy" src="https://cdn.nba.com/headshots/nba/latest/260x190/'+x.pid+'.png" onerror="this.remove()"><b>'+E(sur(x.name))+'</b></span>';
  function panel(a,h){
    const A=team(a),H=team(h);if(!A||!H)return '<div class="cv"><p class="cv-none">這兩隊的輪替資料還沒算好。</p></div>';
    const line=(n,x,y,bar,dec)=>{const f=v=>dec?v.toFixed(1):String(Math.round(v)),fx=f(x),fy=f(y);x=+fx;y=+fy;return '<div class="l'+(x>y?' win':'')+'">'+(bar?'<div class="bar"><i style="width:'+pct(x)+'%"></i></div>':'')+'<b>'+fx+'</b></div><div class="c">'+n+'</div><div class="r'+(y>x?' win':'')+'"><b>'+fy+'</b>'+(bar?'<div class="bar"><i style="width:'+pct(y)+'%"></i></div>':'')+'</div>'};
    const head=[['ovr','總評',0,1]].concat(has('offR')?[['offR','進攻',1],['defR','防守',1]]:[]);
    return '<div class="cv"><div class="cv-st"><div class="cv-five a">'+A.st.map(shot).join('')+'</div><i>先發</i><div class="cv-five h">'+H.st.map(shot).join('')+'</div></div>'
      +'<div class="cv-cmp">'+head.map(([k,n,bar,dec])=>line(n,A[k],H[k],bar,dec)).join('')+'<div class="sepr"></div>'+AB.map(([k,n])=>line(n,A[k],H[k],1)).join('')+'</div></div>';
  }
  const info=gm=>{const a=gm.querySelector('.tm.away .nk'),h=gm.querySelector('.tm.home .nk');return a&&h?[a.textContent.trim(),h.textContent.trim()]:null};
  /* 卡片上直接攤開：近 10 場、主／客場戰績、連勝敗、頭號球星、傷兵 */
  const rec=(a,w)=>a.filter(x=>x).length+'-'+a.filter(x=>!x).length;
  const side=(ab,home)=>{const f=FORM&&FORM[ab];if(!f)return '';
    const all=f.map(x=>x[0]),l10=all.slice(-10),hm=f.filter(x=>x[1]===home).map(x=>x[0]);
    let n=0;for(let i=all.length-1;i>=0&&all[i]===all[all.length-1];i--)n++;
    const pool=(ROT[ab]||[]).map(x=>byName(x.name)).filter(Boolean),pp=pool.length?pool:P.filter(p=>tm(p)===ab),star=pp.sort((a,b)=>b.ovr-a.ovr)[0];
    const inj=INJT[ab]||[];
    return '<div class="cv-k '+(home?'h':'a')+'"><b class="ab">'+E(ab)+'</b><span class="pl">近 10 場 '+rec(l10)+'</span><span class="pl">'+(home?'主場 ':'客場 ')+rec(hm)+'</span>'
      +(all.length?'<span class="pl '+(all[all.length-1]?'w':'l')+'">'+n+(all[all.length-1]?' 連勝':' 連敗')+'</span>':'')
      +(star?'<span class="kv">頭號 <b>'+E(sur(star.name))+'</b> <b class="'+tier(star.ovr)+'">'+star.ovr.toFixed(1)+'</b></span>':'')
      +'<span class="kv"'+(inj.length?' title="'+E(inj.join('、'))+'"':'')+'>傷兵 <b'+(inj.length?' class="ij"':'')+'>'+(inj.length?inj.length+' 人':'無')+'</b></span></div>'};
  const key=t=>FORM?'<div class="cv-key">'+side(t[0],false)+side(t[1],true)+'</div>':'';
  const sched=gm=>!gm.querySelector('.sc')||[...gm.querySelectorAll('.sc')].every(x=>!x.textContent.trim()||x.classList.contains('pred'));
  const pred=gm=>!!gm.querySelector('.sc.pred');
  const gh0=gm=>gm.querySelector(':scope>.gh');
  function paint(){
    gl.querySelectorAll('.gm').forEach(gm=>{
      if(!sched(gm))return;
      gm.classList.add('cv-on');
      const t0=info(gm);if(gh0(gm)&&t0&&FORM&&!gm.querySelector(':scope>.cv-key'))gh0(gm).insertAdjacentHTML('afterend',key(t0));
      const gh=gm.querySelector('.gh'),p=pred(gm),on=p?!!gh&&gh.getAttribute('aria-expanded')==='true':opened.has(gm.dataset.id),cur=gm.querySelector(':scope>.cv');
      if(!p){gm.classList.toggle('open',on);if(gh&&gh.getAttribute('aria-expanded')!==String(on))gh.setAttribute('aria-expanded',String(on))}
      if(on&&!cur){const t=info(gm),k=gm.querySelector(':scope>.cv-key')||gh;if(t)(k||gm).insertAdjacentHTML(k?'afterend':'beforeend',panel(t[0],t[1]))}
      if(!on&&cur)cur.remove();
    });
  }
  gl.addEventListener('click',e=>{const h=e.target.closest('.gh');if(!h)return;const gm=h.closest('.gm');if(!gm||!sched(gm))return;
    if(pred(gm)){setTimeout(paint,0);return}
    const id=gm.dataset.id;opened.has(id)?opened.delete(id):opened.add(id);paint()});
  fetch('/games-data.json',{cache:'no-cache'}).then(r=>r.ok?r.json():null).then(d=>{if(!d||!d.games)return;const F={};
    for(const k of Object.keys(d.games).sort())for(const g of d.games[k]){if(!g.winner)continue;for(const [ab,h] of [[g.home,true],[g.away,false]])(F[ab]=F[ab]||[]).push([g.winner===ab,h]);}
    FORM=F;paint()}).catch(()=>{});
  new MutationObserver(paint).observe(gl,{childList:true,subtree:true,attributes:true,attributeFilter:['aria-expanded']});
  paint();
}

(function(){
  const season=((document.querySelector('.mbrand small')||{}).textContent||'').trim();
  fetch('/teams-data.json',{cache:'no-cache'}).then(r=>r.ok?r.json():null).then(d=>{
    if(!d||!d.teams||(season&&d.season&&d.season!==season))return;
    for(const t of Object.values(d.teams)){REC[t.abbr]=[t.W,t.L];if(t.today&&Array.isArray(t.today.rotation))ROT[t.abbr]=t.today.rotation;for(const x of t.injured||[])if(x.status==='Out'||x.status==='Day-To-Day')INJ[x.playerId]=x;
      INJT[t.abbr]=(t.injured||[]).filter(x=>x.status==='Out').map(x=>x.name);}
    leadKey=null;draw();gamesInit();
  }).catch(()=>{});
})();
if(mode==='table'){try{if(typeof lockCols==='function')lockCols();if(typeof fitTable==='function')fitTable()}catch(_){}}
})();
