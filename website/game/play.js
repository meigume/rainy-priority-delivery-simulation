"use strict";
const M=Match,$=s=>document.querySelector(s), app=$("#app"), dialog=$("dialog");
const reduce=matchMedia("(prefers-reduced-motion:reduce)").matches;
const online=location.protocol==="http:"&&location.pathname==="/game/";
let g,humans,me,phase,mode,votes,room,poll,pending=false,stop=()=>{},noticeTimer;
let selected=0,view="world",focus=0,review=false;
const button=(id,t,sub="",type="")=>`<button class="btn ${type}" data-a="${id}">${t}<span>${sub}</span></button>`;
const line=(a,b)=>`<div class="line"><span>${a}</span><b>${b}</b></div>`;
const num=n=>String(+n.toFixed(2));
const signed=n=>(n>0?"+":"")+num(n);
const diff=n=>n===0?"不变":(n>0?"快 ":"慢 ")+num(Math.abs(n))+" 分钟";
const mean=w=>w.stats.mean.toFixed(2);
const name=i=>M.names[i]+(i>=humans?" · 电脑":mode!=="pass"&&i===me?" · 你":"");
const clock=t=>{const s=18*3600+Math.round(t*60);return [Math.floor(s/3600)%24,Math.floor(s/60)%60,s%60].map(v=>String(v).padStart(2,"0")).join(":")};
const rules=`<h2>五块钱，值不值？</h2>
<p>20 位顾客同时密选，3 名骑手在大雨里拼单。共 5 回合，每人有 15 元，空位由电脑补齐。每回合重演同一场晚高峰，大家轮换订单。</p>
<p><b>申请优先</b>　派单时预计至少能快 1 分钟，且每笔已有的未申请订单预计最多被耽误 10 分钟，才会获准并扣 5 元。申请还会放弃之后的普通单保护。后续插单可能让你变慢，获准后不退款。</p>
<p><b>计分</b>　和全城都不申请时的同一单相比，每快 1 分钟得 1 分，每慢 1 分钟扣 1 分，每花 1 元再扣 1 分。五轮总分最高者获胜，可并列。余额不额外计分。</p>
<p><b>揭晓</b>　“只改我的选择”会固定其他 19 人的选择重新派单。全城均值包含所有订单，本游戏不设取消。模拟无法预测真实平台的配送结果。</p>`;
function show(html){$("article").innerHTML=html;dialog.showModal()}
function warn(msg){
  if(dialog.open)dialog.close();
  $("#notice").textContent=msg;$("#notice").hidden=false;
  clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>$("#notice").hidden=true,4200);
}
function animate(paint){
  let frame,prev=-100;
  function loop(t){if(t-prev>32){paint(t);prev=t}frame=requestAnimationFrame(loop)}
  loop(performance.now());stop=()=>cancelAnimationFrame(frame);
}
// 封面按像素绘制，远景楼群、近景店铺、骑手和雨丝分别运动。
function street(){
  const c=$("#street").getContext("2d"),ink="#08162b",sun="#ffc137",mint="#72f7e2";
  const rect=(x,y,w,h,col)=>{c.fillStyle=col;c.fillRect(Math.floor(x),Math.floor(y),w,h)};
  const poly=(pts,col)=>{
    c.fillStyle=col;c.beginPath();pts.forEach(([x,y])=>c.lineTo(x,y));c.closePath();c.fill();
  };
  function circle(x,y,r,col){for(let i=-r;i<=r;i++){const w=Math.floor(Math.sqrt(r*r-i*i));rect(x-w,y+i,2*w+1,1,col)}}
  function draw(ms){
    const t=reduce?0:ms/55;
    c.clearRect(0,0,320,210);
    const sky=c.createLinearGradient(0,16,0,155);
    sky.addColorStop(0,"#112648");sky.addColorStop(.7,"#35638d");sky.addColorStop(1,"#ff976c");
    rect(0,0,320,160,sky);
    for(let j=0;j<2;j++)for(let i=0;i<19;i++){
      const x=i*22-((t*(j+1)*.12)%22),y=68+j*27+((i*43)%37);
      rect(x,y,20,160-y,j?"#132e52":"#234573");rect(x+5,y-4,9,5,"#213f65");
      for(let a=0;a<4;a++)for(let b=0;b<9;b++)if((i+a+2*b)%3)rect(x+2+a*4,y+3+b*6,2,3,["#5d91b1","#f7be76","#376189","#57acbf"][(a*b+i)%4]);
    }
    rect(0,111,76,55,ink);rect(0,117,71,23,"#f48352");rect(0,119,69,19,"#982f46");
    c.font="bold 13px Microsoft YaHei, sans-serif";c.fillStyle="#fff4b8";c.fillText("夜 食 堂",8,133);
    for(let i=0;i<8;i++){rect(i*9,140,8,4,i%2?"#ffcb7a":"#fa785c");rect(i*9,146,7,14,i%3?"#f89b51":"#a9534a")}
    rect(265,96,55,67,ink);rect(270,108,50,18,"#118892");rect(272,110,48,14,"#104261");rect(269,127,51,2,mint);
    c.fillStyle=mint;c.fillText("便利店",275,122);
    for(let i=0;i<4;i++){rect(271+i*13,134,11,24,"#74bccc");rect(271+i*13,146,11,2,"#377798")}
    rect(0,162,320,48,"#10264a");rect(0,164,320,2,"#5180a0");
    for(let i=0;i<68;i++)rect((i*47+340-t*1.3%340)%340-18,168+i*7%42,5+i%18,1,["#1a4666","#246288","#407893","#d08662","#40969a"][i%5]);
    for(let i=0;i<5;i++)rect(i*90-(t*2%90),191,49,3,"#7795a5");
    rect(245,89,3,74,ink);rect(226,89,20,3,ink);rect(224,92,12,3,"#fff0b3");
    poly([[224,95],[235,95],[261,161],[199,161]],"#fff7b419");
    poly([[216,140],[309,123],[308,166],[212,146]],"#fff49142");
    rect(122,176,102,4,ink);
    for(const x of [138,207]){
      for(const [r,col] of [[15,ink],[11,"#53667b"],[8,"#162b40"],[4,"#95aeb0"]])circle(x,161,r,col);
      rect(x-1,158,3,7,"#ffefc2");
    }
    c.save();c.translate(0,Math.round(Math.sin(t*.56)*.8));
    // 尾箱、踏板、车头和大灯
    rect(106,107,42,37,ink);rect(109,110,36,29,sun);rect(108,114,38,3,"#e77b19");
    rect(119,122,17,3,ink);rect(122,127,11,4,ink);rect(103,140,14,5,"#ff5865");
    poly([[112,140],[161,139],[173,154],[187,154],[196,128],[208,130],[214,148],[200,149],[190,163],[149,162],[142,150],[109,150]],ink);
    poly([[116,143],[157,142],[169,155],[188,155],[198,132],[206,133],[210,144],[198,145],[188,159],[157,159],[145,146],[113,147]],sun);
    rect(143,133,30,8,ink);rect(199,131,17,12,ink);rect(205,134,10,7,"#fff7c0");rect(193,124,11,5,ink);
    // 雨衣、头盔、护目镜
    poly([[146,132],[149,111],[165,99],[181,108],[188,119],[199,122],[197,130],[180,128],[174,123],[172,137],[145,137]],ink);
    poly([[149,132],[154,112],[165,105],[178,110],[186,122],[195,124],[195,127],[180,125],[169,116],[168,130]],sun);
    rect(154,114,9,4,"#fff7ca");rect(149,130,21,4,"#ea761b");rect(168,133,13,17,ink);rect(173,138,5,11,"#39527a");rect(170,149,16,5,ink);
    circle(174,93,17,ink);circle(174,92,14,sun);rect(161,91,36,5,ink);rect(178,94,14,11,ink);rect(180,95,9,5,mint);
    rect(163,84,6,3,"#fffbc9");rect(160,94,12,6,"#f18a23");rect(182,101,7,3,"#f6b284");
    c.restore();
    for(let i=0;i<125;i++){
      const y=(i*53+t*(2+i%4))%212,x=((i*73-y*.38+360)%330);
      rect(x,y,1,3,"#bbf8ff4a");rect(x-1,y+3,1,2,"#bbf8ff4a");
    }
  }
  if(reduce)draw(0);else animate(draw);
}
function cover(html){
  app.innerHTML=`<div class="layout"><section class="night"><canvas id="street" width="320" height="210" aria-hidden="true"></canvas>
    <div class="title"><div class="eyebrow">雨城　/　18:00　/　大雨</div>
    <h1>全城都在<em>加价</em></h1><p>别人都在抢优先，你会多花 5 元吗？</p></div>
    <div class="strip"><span><b>20</b> 位顾客</span><span><b>3</b> 名骑手</span><span><b>5</b> 回合</span></div></section>
    <section class="ticket">${html}</section></div>`;
  street();
}
function menu(){
  phase="menu";mode="";room=null;g=null;reset();
  cover(`<div class="tag">晚高峰特别场　/　约 5 分钟</div><h2>今晚，怎么开局？</h2>
  <p class="note">每人 15 元，秘密选择是否加价。所有人选完才派单，最后看谁省下的时间最值钱。</p>
  <hr>${button("solo","单人开局","挑战 19 位电脑 →")}
  ${button("pass","同屏多人","轮流密选 →","light")}
  ${button("net","局域网房间","各用一台设备 →","green")}
  <small>2–20 人都能玩，空位自动补齐。</small>`);
}
function reset(){
  stop();stop=()=>{};$("#exit").hidden=phase==="menu";
  $("#status").textContent=g&&phase!=="lobby"?`第 ${Math.min(5,g.history.length+(phase==="result"?0:1))} / 5 轮`:"";
}
function net(){
  show(online?`<h2>同一局域网对战</h2><p>大家用浏览器打开同一个游戏地址。</p>${button("create","创建房间","→")}<hr><input id="code" placeholder="6 位房间号" maxlength="6" inputmode="numeric" aria-label="房间号">${button("join","加入房间","→","green")}`:
  `<h2>各用一台设备</h2><p>电脑需要 Node.js 22 或更新版本。解压联机包，双击「启动局域网游戏.cmd」，也可在解压目录运行</p><code>node game-server.cjs --lan</code><p>所有人连到同一个可信 Wi-Fi，打开终端显示的网址。房主创建房间，其他人输入房间号加入。游戏结束后按 Ctrl+C 停止服务。</p>${button("pass","改玩同屏多人","免安装 →","light")}`);
}
function setup(){
  show(`<h2>同屏轮流密选</h2><p>每个人选完后，屏幕会隐藏选择。请按座位顺序传递设备，所有人完成后一起揭晓。</p>
    <label>真人数量　<select id="count">${M.seats(i=>i?`<option>${i+1}</option>`:"").join("")}</select></label>${button("local","开始游戏","→")}`);
}
function start(n){
  humans=n;mode=n===1?"solo":"pass";me=0;votes=[];
  g=M.create(crypto.getRandomValues(new Uint32Array(1))[0]);phase=n===1?"vote":"handoff";render();
}
function submit(value){
  if(phase!=="vote"||value&&g.money[me]<5)return;
  if(room)return api("vote",value);
  votes.push(value);
  if(votes.length<humans){me++;phase="handoff"}
  else{
    g.settle(M.seats(i=>i<humans?votes[i]:g.bot(i)));
    me=0;phase="result";selected=g.history.length-1;focus=0;view="world";review=false;
  }
  render();
}

// 路口坐标来自原模型，时间使用模拟分钟。
function drawMap(world,id,replay){
  const canvas=$("#map"),c=canvas.getContext("2d");
  c.scale(2,2);const x=a=>42+a*41,y=b=>27+b*30;
  const o=world.orders[id],path=world.riders[o.rider].path;
  const pos=(p,t)=>{
    const j=p.findIndex(a=>a[0]>t);
    if(j<0)return p.at(-1).slice(1);
    if(!j)return p[0].slice(1);
    const [a,l,m]=p[j-1],[b,r,n]=p[j],k=(t-a)/(b-a);
    return [l+(r-l)*k,m+(n-m)*k];
  };
  function dot(a,b,r,col){
    c.fillStyle=col;c.beginPath();c.arc(x(a),y(b),r,0,2*Math.PI);c.fill();
  }
  function icon(p,col,label){
    dot(...p,16,"#07162b");dot(...p,13,col);c.fillStyle="#08172b";c.font="900 16px Microsoft YaHei,sans-serif";
    c.textAlign="center";c.fillText(label,x(p[0]),y(p[1])+6);
  }
  function draw(t){
    c.fillStyle="#142d4a";c.fillRect(0,0,576,354);
    for(let i=0;i<12;i++)for(let j=0;j<10;j++){
      const u=x(i)+5,v=y(j)+5;
      c.fillStyle=(i*5+j)%8===1?"#174c50":"#0a1e36";c.fillRect(u,v,31,20);
      c.fillStyle=(i+j)%4?"#234566":"#275371";c.fillRect(u+2,v+1,25,13);
      c.fillStyle=(i*4+j)%6?"#497398":"#e8bf68";c.fillRect(u+5,v+3,5,3);c.fillRect(u+14,v+3,7,3);
    }
    for(const a of world.orders)if(!replay||a.arrival<=t&&a.delivered>t)dot(...a.to,3,"#92bfe0");
    c.strokeStyle="#ffcb48";c.lineWidth=4;c.lineJoin="round";c.beginPath();
    if(replay){
      const start=Math.min(t,o.assigned);
      const point=pos(path,start);c.moveTo(x(point[0]),y(point[1]));
      for(const [at,a,b] of path)if(at>start&&at<t)c.lineTo(x(a),y(b));
      const end=pos(path,t);c.lineTo(x(end[0]),y(end[1]));
    }else{
      c.setLineDash([6,6]);c.moveTo(x(o.from[0]),y(o.from[1]));c.lineTo(x(o.to[0]),y(o.from[1]));c.lineTo(x(o.to[0]),y(o.to[1]));
    }
    c.stroke();c.setLineDash([]);
    icon(o.from,"#ffcb48","店");icon(o.to,"#6bf2d3","家");
    for(const r of world.riders){
      const p=pos(r.path,t),on=replay&&r.id===o.rider&&t>=o.assigned;
      dot(...p,on?9:6,"#07162b");dot(...p,on?7:4,on?"#ff815b":"white");
    }
    if(replay){
      $("#timer").textContent=clock(t);
      $("#state").textContent=t>=o.delivered?"已送达":t>=o.pickup?"正在送餐":t>=o.assigned?"骑手取餐中":"等待派单";
      $("#seek").value=t;
    }
  }
  if(!replay){draw(0);return}
  const seek=$("#seek"),play=$("#play"),duration=M.wait(o);
  seek.min=o.arrival;seek.max=o.delivered;
  let t=reduce?o.delivered:o.arrival, playing=!reduce,prev=performance.now();
  function toggle(on){playing=on;play.textContent=on?"暂停":t>=o.delivered?"重播":"播放"}
  toggle(playing);draw(t);
  play.onclick=()=>{if(t>=o.delivered)t=o.arrival;toggle(!playing)};
  seek.oninput=()=>{t=Number(seek.value);toggle(false);draw(t)};
  animate(now=>{
    if(playing){t=Math.min(o.delivered,t+(now-prev)*duration/8500);draw(t);if(t>=o.delivered)toggle(false)}
    prev=now;
  });
}
const mapCanvas='<canvas id="map" width="1152" height="708" aria-label="配送路线地图"></canvas>';
function decision(){
  const n=g.history.length,id=g.ids(n)[me],o=g.base.orders[id],prev=g.history.at(-1);
  const km=(Math.abs(o.to[0]-o.from[0])+Math.abs(o.to[1]-o.from[1]))*.25;
  const food=["牛肉面","照烧鸡饭","番茄米线","虾仁炒饭","热汤馄饨","咖喱猪排饭"][id%6];
  app.innerHTML=`<div class="layout"><section class="board">
    <div class="line"><h3>雨城 · 晚高峰</h3><span class="eyebrow">下单 ${clock(o.arrival)}</span></div>${mapCanvas}
    <div class="legend"><b>店　${food}</b><span>家　相距 ${km} 公里</span>白点　骑手初始位置</div>
    <p class="sub">虚线是最短路径。骑手会拼单，结算后可以查看实际路线。</p></section>
    <section class="ticket"><div class="line"><b class="tag">${me+1} 号 · ${M.names[me]}</b><small>余额 ¥${g.money[me]}　总分 ${num(g.scores[me])}</small></div>
    <h2>这单加不加价？</h2><p class="note">若全城都选普通配送，你的这份${food}要等</p>
    <div><b class="number">${num(M.wait(o))}</b> 分钟</div>
    <small>${prev?`上一轮有 ${prev.n} 人申请，${prev.world.stats.accepted} 人获准。`:"其他 19 人也在选择，提交后不能更改。"}</small><hr>
    ${button("no","普通配送","不花钱","light")}
    <button data-a="yes" class="btn" ${g.money[me]<5?"disabled":""}>申请优先<span>${g.money[me]<5?"余额不足":"获准扣 ¥5"}</span></button>
    <small>比全普通每快 1 分钟得 1 分，每慢 1 分钟扣 1 分。获准再扣 5 分，未获准免费。申请会失去普通单保护。</small></section></div>`;
  drawMap(g.base,id,false);
}
function table(head,rows){
  return `<div class="scroll"><table><thead><tr>${head.map(t=>`<th>${t}</th>`).join("")}</tr></thead><tbody>${rows.map(([cls,...r])=>`<tr class="${cls}">${r.map(t=>`<td>${t}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}
const choice=o=>o.accepted?"优先 · 扣 ¥5":o.applicant?"申请未获准":"普通配送";
function result(){
  const h=g.history[selected],row=h.rows[focus],ord=row.order,alt=g.compare(selected,focus);
  if(view==="flip"&&!alt)view="world";
  const world={world:h.world,base:g.base,all:g.all,flip:alt?.world}[view];
  const current=world.orders[row.id],last=g.history.length===5,final=last&&selected===4;
  const ranking=h.rows.slice().sort((a,b)=>b.total-a.total);
  const winners=ranking.filter(r=>r.total===ranking[0].total).map(r=>name(r.i));
  const options=h.rows.map(r=>`<option value="${r.i}" ${r.i===focus?"selected":""}>${r.i+1} 号 · ${name(r.i)}</option>`).join("");
  const impact=alt?alt.impact===0?"其余 19 人合计等待不变。":`其余 19 人合计${alt.impact>0?"多":"少"}等 ${num(Math.abs(alt.impact))} 分钟。`:"";
  const net=room&&me!==0;
  const action=last?button("again","返回大厅","→"):net?'<b class="good">等待房主开始下一轮</b>':button("next","下一回合","→");
  app.innerHTML=`<div class="layout"><section class="board">
    <div class="line"><h3>第 ${selected+1} 轮 · 配送回放</h3><span class="eyebrow" id="state"></span></div>
    <div class="tabs">${[["world","实际"],["flip","只改此单"],["base","全城普通"],["all","全城申请"]].filter(([k])=>k!=="flip"||alt).map(([k,v])=>`<button class="${view===k?"on":""}" data-a="map-${k}">${v}</button>`).join("")}</div>
    ${mapCanvas}
    <div class="bar"><button id="play">暂停</button><input aria-label="回放进度" id="seek" type="range" step="0.01"><output id="timer"></output></div>
    <div class="legend"><b>${choice(current)} · ${num(M.wait(current))} 分钟</b><span>全城平均 ${mean(world)} 分钟</span></div>
    <small>橙点是负责此单的骑手，黄线是接单后的行驶轨迹。</small></section>
    <section class="ticket"><div class="line"><b class="tag">第 ${selected+1} 轮账单</b><select id="focus" aria-label="切换顾客">${options}</select></div>
    <div class="line"><h2>等了 ${num(M.wait(ord))} 分钟</h2><b class="${row.gain<0?"bad":"good"}">${signed(row.gain)} 分</b></div>
    <p class="note">${choice(ord)} · 余额 ¥${row.left} · 累计 ${num(row.total)} 分</p>
    <div class="data">${line("全城都普通时",num(M.wait(g.base.orders[row.id]))+" 分钟")}${line("本单比全普通",diff(row.delta))}
    ${alt?line("只改此单后",num(M.wait(alt.alt))+" 分钟"):""}</div>
    <p>${alt?`和${ord.applicant?"不申请":"申请"}相比，这次选择让本单<b>${diff(alt.saved)}</b>，得分差为 ${signed(alt.benefit)} 分。${impact}`:"本轮开始时余额不足，只能选普通配送。"}</p>
    <hr><b>${h.n} 人申请　${h.world.stats.accepted} 人获准　共付 ¥${h.world.stats.net}</b>
    <small>全城平均比全普通${diff(g.base.stats.mean-h.world.stats.mean)}。${room?.autos[selected]?.length?`本轮电脑代选座位 ${room.autos[selected].map(i=>i+1).join("、")}。`:""}</small>
    ${action}</section></div>
    <section class="block"><h3>本轮选择 <small>　黄色为申请优先，浅色文字标注电脑</small></h3><div class="grid">${h.rows.map(r=>`<div class="seat ${r.order.applicant?"yes":""} ${r.i>=humans?"cpu":""}">${M.names[r.i]}${r.fee?" ✓":""}</div>`).join("")}</div><small>✓ 获准并付费。切换账单中的顾客可以查看每份订单。</small></section>
    <section class="block"><h3>五轮记录　<small>点回合查看当时的订单</small></h3>${table(["回合","申请","获准","全城均时 / 分","全普通 / 分","全申请 / 分"],g.history.map((r,i)=>[i===selected?"me":"",`<button class="link" data-a="round-${i}">第 ${i+1} 轮</button>`,r.n,r.world.stats.accepted,mean(r.world),mean(g.base),mean(g.all)]))}</section>
    <section class="block"><h3>${final?"最终排名":"第 "+(selected+1)+" 轮后排名"}</h3>
    ${table(["名次","顾客","选择","等待 / 分","本轮得分","累计得分"],ranking.map(r=>[r.i===focus?"me":"",1+ranking.findIndex(a=>a.total===r.total),name(r.i),choice(r.order),num(M.wait(r.order)),signed(r.gain),num(r.total)]))}</section>`;
  drawMap(world,row.id,true);
  $("#focus").onchange=e=>{focus=Number(e.target.value);view="world";render(false)};
  if(final&&!review){
    review=true;
    const total=g.history.reduce((s,r)=>s+r.world.stats.net,0);
    const avg=g.history.reduce((s,r)=>s+r.world.stats.mean,0)/5;
    show(`<div class="tag">雨城　/　五轮结束</div><h2>${winners.length>1?"并列":""}冠军 · ${winners.join("、")}</h2>
    <div class="data">${line("冠军分数",num(ranking[0].total))}${line(mode==="pass"?"真人最高分":"你的总分",num(mode==="pass"?Math.max(...g.scores.slice(0,humans)):g.scores[me]))}${line("全城累计加价","¥"+total)}${line("每单平均等待",avg.toFixed(2)+" 分钟")}</div>
    <p>和五轮都不申请相比，全城每单平均${diff(g.base.stats.mean-avg)}。这只代表本局的订单和选择。</p>${button("dismiss","复盘本局","→")}`);
  }
}

function render(top=true){
  reset();
  if(top)scrollTo(0,0);
  if(phase==="handoff")cover(`<div class="tag">私密选择 · ${me+1} / ${humans}</div><h2>请交给 ${me+1} 号 · ${M.names[me]}</h2><p>确认只有你在看屏幕，再打开自己的订单。</p>${button("ready","查看我的订单","→")}`);
  if(phase==="vote")decision();
  if(phase==="result")result();
  if(phase==="lobby")cover(`<div class="tag">局域网房间 · ${me===0?"你是房主":"已加入"}</div><h2>房间号</h2><b class="number big">${room.code}</b>
    <p>请朋友打开 <b>${location.origin}</b>，选择局域网房间，输入上面的房间号。</p>
    <hr><p>你是 ${me+1} 号 · ${M.names[me]}　已有 ${humans} 人入座</p>
    <small>${20-humans} 个空位由电脑补齐。开始后不再接受新玩家。</small>
    ${me===0?button("begin","开始对局","→"):"等待房主开始…" }`);
  if(phase==="locked")cover(`<div class="tag">${me+1} 号 · ${M.names[me]}</div><h2>选择已锁定</h2>
    <p>已提交 ${room.done} / ${humans} 人，全部提交后一起揭晓。</p>
    ${me===0?(room.remaining?`<small>再等 ${room.remaining} 秒，房主可让电脑代替未提交的人选择。</small>`:button("auto","电脑代选未提交座位","本轮","light")):"<small>请留在此页面，等待其他人选择。</small>"}`);
}
function leave(){
  clearTimeout(poll);
  if(online)sessionStorage.removeItem("rain-seat");
  menu();
}
function schedule(){
  clearTimeout(poll);
  if(room&&!(phase==="result"&&g.history.length===5))poll=setTimeout(()=>api("poll"),1200);
}
async function api(action,vote){
  if(pending){
    if(action!=="poll")warn("正在同步，请稍后再试");
    return;
  }
  const code=action==="join"?$("#code").value.trim():room?.code;
  if(action==="join"&&!/^\d{6}$/.test(code))return warn("请输入六位房间号");
  const previous=room;
  pending=true;clearTimeout(poll);
  try{
    const response=await fetch("/api",{method:"POST",headers:{"Content-Type":"application/json"},
      body:JSON.stringify({action,code,token:room?.token,round:g?.history.length,vote}),signal:AbortSignal.timeout(5000)});
    const state=await response.json();
    if(previous!==room)return;
    if(state.error){
      if(/房间不存在|座位已失效/.test(state.error)&&room){dialog.close();leave()}
      warn(state.error);return;
    }
    if(state.closed){leave();return}
    if(!g){
      g=M.create(state.seed);mode="lan";me=state.me;
      sessionStorage.setItem("rain-seat",JSON.stringify({code:state.code,token:state.token}));
      dialog.close();
    }
    const count=g.history.length;
    for(const row of state.history.slice(count))g.settle(row);
    const next=state.phase==="vote"&&state.locked?"locked":state.phase;
    const change=phase!==next||count!==g.history.length||humans!==state.humans||
      next==="locked"&&(room.done!==state.done||room.remaining!==state.remaining&&me===0);
    room=state;humans=state.humans;
    if(change){
      if(next==="result"){dialog.close();selected=g.history.length-1;focus=me;view="world";review=false}
      phase=next;render();
    }
  }catch(err){
    if(previous!==room)return;
    if(!g&&room){leave()}
    warn("同步失败，请检查房间服务与网络连接。");
    console.error(err);
  }finally{pending=false;schedule()}
}
function end(){
  if(room&&me===0&&g.history.length<5)return api("close");
  leave();
}
document.addEventListener("click",e=>{
  const b=e.target.closest("[data-a]");if(!b||b.disabled)return;
  const a=b.dataset.a;
  if(a==="rules")return show(rules);
  if(a==="dismiss")return dialog.close();
  if(a==="exit")return show(`<h2>退出本局？</h2><p>${room&&me===0&&g.history.length<5?"房主退出会关闭所有人的房间。":room?"退出后无法恢复座位。":"当前游戏记录将丢失。"}</p>${button("again","确认退出","→")}${button("dismiss","继续游戏","","light")}`);
  if(a==="again"){dialog.close();return end()}
  if(a==="solo")return start(1);
  if(a==="pass"){dialog.close();return setup()}
  if(a==="local"){const n=Number($("#count").value);dialog.close();return start(n)}
  if(a==="net")return net();
  if(["create","join","auto"].includes(a))return api(a);
  if(a==="begin")return api("start");
  if(a==="ready"){phase="vote";return render()}
  if(["yes","no"].includes(a))return submit(a==="yes");
  if(a==="next"){
    if(room)return api("next");
    votes=[];me=0;phase=mode==="pass"?"handoff":"vote";return render();
  }
  if(a.startsWith("map-")){view=a.slice(4);return render(false)}
  if(a.startsWith("round-")){selected=Number(a.slice(6));view="world";render()}
});
menu();
if(online&&sessionStorage.getItem("rain-seat")){
  room=JSON.parse(sessionStorage.getItem("rain-seat"));api("poll");
}
