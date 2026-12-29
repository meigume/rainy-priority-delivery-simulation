"use strict";
(()=>{
  const places=["老城","河湾","学城"];
  const events=[
    ["17:30","晚高峰开始","商圈来单增多。留些预算，雷雨将在下一轮抵达。",1,1,0],
    ["17:45","暴雨抵达","地面湿滑。全城降速，运力下降。",3,1.1,0],
    ["18:00","订单激增","晚餐需求达到平峰的 140%，河湾尤其拥挤。",3,1.4,0],
    ["18:15","河湾下穿通道封闭","积水路段禁止通行，河湾的订单只能绕路。",4,1.4,1],
    ["18:30","四名骑手下线","部分骑手结束工作。无需冒险，备用站点仍可支援。",4,1.25,1],
    ["18:45","退款高峰","上一小时的积压正集中到期。优先关注等待过久的老单。",3,1.1,1],
    ["19:00","积水消退","通道恢复，部分骑手归队，仍要控制排队时间。",2,.9,0],
    ["19:15","最后一波","本轮结束后停止接单，再安排半小时安全清场。",1,.75,0]
  ];
  function start(){return {turn:0,budget:560,queues:[[],[],[]],demand:0,blocked:0,served:0,cancel:0,late:0,prior:0,log:[]}}
  const waiting=s=>s.queues.reduce((a,q)=>a+q.length,0);
  function outlook(seed,t){
    const event=events[t]||["收尾","停止接单","",1,0,0];
    const [,,,rain,ratio,closed]=event;
    const riders=t===4||t===5?[5,4,4]:t===6?[6,5,5]:[6,6,5];
    const need=[6,7,5].map((b,i)=>Math.round(b*ratio*(.88+((Math.imul(seed+79*t+13*i,2654435761)>>>0)/4294967296)*.24)));
    const cap=riders.map((n,i)=>Math.max(1,Math.floor(n*(1.6-.17*rain)*(closed&&i===1?.57:1))));
    return {event,rain,closed,need,cap};
  }
  const costs={aid:90,notice:35,pause:0,limit:0,normal:0};
  function advance(prev,seed,action,zone){
    if(prev.turn>=8||!Object.hasOwn(costs,action)||costs[action]>prev.budget||!Number.isInteger(zone)||zone<0||zone>2)throw Error("调度指令无效");
    const s=structuredClone(prev);
    s.budget-=costs[action];
    function tick(cleanup){
      const {need,cap}=outlook(seed,s.turn);
      const delivered=s.served,refund=s.cancel,decline=s.blocked;
      s.queues.forEach((q,i)=>{
        const cut=!cleanup&&action==="limit"&&i===zone?Math.ceil(need[i]/2):0;
        s.blocked+=cut;s.demand+=need[i];
        const incoming=need[i]-cut;
        for(let j=0;j<incoming;j++){
          q.push({at:s.turn,priority:action!=="pause"&&j%4===0,tolerance:action==="notice"?4:3});
        }
        const boost=!cleanup&&action==="aid"&&zone===i?6:0;
        const clear=cleanup||action==="pause";
        q.sort((a,b)=>clear?a.at-b.at:Number(b.priority)-Number(a.priority)||a.at-b.at);
        for(const o of q.splice(0,cap[i]+boost)){
          s.served++;
          if(o.priority)s.prior++;
          if(s.turn-o.at>=2)s.late++;
        }
        s.queues[i]=q.filter(o=>{
          if(s.turn-o.at+1<o.tolerance)return true;
          s.cancel++;return false;
        });
      });
      s.turn++;
      s.log.push({served:s.served-delivered,cancel:s.cancel-refund,blocked:s.blocked-decline,waiting:waiting(s)});
    }
    tick(false);
    if(s.turn===8){
      tick(true);tick(true);
      s.cancel+=waiting(s);s.queues=[[],[],[]];
      s.log.at(-1).cancel+=s.log.at(-1).waiting;s.log.at(-1).waiting=0;
    }
    if(s.served+s.cancel+s.blocked+waiting(s)!==s.demand)throw Error("订单总数不一致");
    return s;
  }
  const score=s=>s.served*4-s.cancel*5-s.blocked*3-s.late*2+Math.floor(s.budget/20)+s.prior;
  function game({root,seed,city,button,stats,again}){
    let s=start(),history=[],seconds=40,timed=true,zone=1;
    const last=()=>s.log.at(-1);
    function run(a){
      if(s.turn>=8||s.budget<costs[a])return;
      history.push({s,zone});s=advance(s,seed,a,zone);seconds=40;draw();scrollTo(0,0);
    }
    function draw(){
      if(s.turn>=8){
        let other=start();
        while(other.turn<8)other=advance(other,seed,"normal",0);
        const values=(v)=>[v.served,v.late,v.blocked,v.cancel,560-v.budget,score(v)].map(n=>`<td>${n}</td>`).join("");
        root.innerHTML=`<div class="stack"><section class="ticket stack">
        <span class="kicker">20:00 · 停雨清场</span><h2>${s.demand} 份需求，送达 ${s.served} 单</h2>
        <p>本次得分 ${score(s)}，比全程维持原调度${score(s)===score(other)?"不多不少":(score(s)>score(other)?"多":"少")+Math.abs(score(s)-score(other))+" 分"}。所有方案都执行封路与降速。</p>
        <div class="table-scroll"><table><thead><tr><th>调度</th><th>送达</th><th>迟到</th><th>限单</th><th>退款</th><th>支出</th><th>总分</th></tr></thead><tbody>
        <tr><td>你的方案</td>${values(s)}</tr><tr><td>不干预</td>${values(other)}</tr></tbody></table></div>
        <small>送达每单 4 分，其中优先单额外 1 分，迟到扣 2 分。退款每单扣 5 分，被限单的需求每单扣 3 分。每剩 20 元加 1 分。</small>
        <div class="actions">${button("again","新一场暴雨")}${button("rewind","回到最后一轮","plain")}</div></section>
        <section class="panel stack"><h3>晚高峰时间线</h3><div class="table-scroll"><table><thead><tr><th>时间</th><th>本轮送达</th><th>积压</th><th>退款</th><th>重选</th></tr></thead><tbody>
        ${s.log.map((r,i)=>`<tr><td>${events[i]?.[0]||"收尾"}</td><td>${r.served}</td><td>${r.waiting}</td><td>${r.cancel}</td><td>${i<8?button("back-"+i,"从这轮开始","plain"):""}</td></tr>`).join("")}</tbody></table></div></section></div>`;
        return;
      }
      const {event,rain,closed,need,cap}=outlook(seed,s.turn);
      const points=places.map((name,i)=>({x:[2,6,10][i],y:[3,7,3][i],label:name,color:zone===i?"#ffcc52":"#83eed8"}));
      if(closed)points.push({x:6,y:4,label:"封路",color:"#ff9581"});
      const action=(a,t,desc)=>`<div class="stack" style="gap:5px"><button data-action="${a}" class="${a==="normal"?"plain":a==="aid"?"primary":"secondary"}" ${costs[a]>s.budget?"disabled":""}>${t}</button><small>${desc}</small></div>`;
      root.innerHTML=`<div class="stack">${stats([["应急金","¥"+s.budget],["积压",waiting(s)+" 单"],["累计送达",s.served],["限单",s.blocked],["退款",s.cancel]])}
      <div class="split"><section class="panel stack"><div class="row"><span class="kicker">${event[0]}　/　第 ${s.turn+1} 轮</span>${button("timer",timed?"暂停计时":"恢复计时","plain")}</div><h2>${event[1]}</h2>
      <p>${event[2]}</p>${city({points,lines:[{path:closed?[[2,3],[2,7],[6,7],[10,7],[10,3]]:[[2,3],[6,3],[6,7],[6,3],[10,3]],color:closed?"#ffae75":"#6bf3d8"}],rain})}
      <div class="table-scroll"><table><thead><tr><th>片区</th><th>积压</th><th>新单</th><th>运力</th><th>本轮到期</th></tr></thead><tbody>${places.map((p,i)=>`<tr><td>${p}</td><td>${s.queues[i].length}</td><td>${need[i]}</td><td>${cap[i]}</td><td>${s.queues[i].filter(o=>s.turn-o.at+1>=o.tolerance).length}</td></tr>`).join("")}</tbody></table></div>
      <small>${last()?`上轮送达 ${last().served} 单，退款 ${last().cancel} 单。`:""}每轮 15 分钟。默认优先订单先送，等到第 3 轮送到算迟到，仍未送到则退款。封路和降速自动执行。</small></section>
      <section class="ticket stack"><div class="row"><h3>选择一项调度</h3><b id="stormtime">${timed?seconds+" 秒":"已暂停"}</b></div>
      <div class="actions">${places.map((p,i)=>button("zone-"+i,p,i===zone?"primary":"plain")).join("")}</div>
      ${action("aid","增援"+places[zone]+" · ¥90","增开临时取餐点，本轮所选片区多送 6 单。")}
      ${action("limit",places[zone]+"限单 · 免费","本轮拒接该区约一半新单。每拒接一单扣 3 分，退款扣 5 分。")}
      <hr>${action("notice","全城延时提醒 · ¥35","提前告知风险，本轮新单的退款时间推迟一轮。")}
      ${action("pause","全城暂停优先 · 免费","本轮按下单时间配送，新单不售优先。优先单送达的额外 1 分也会减少。")}
      ${action("normal","维持原调度 →","倒计时结束将自动执行。送达得 4 分，迟到扣 2 分，余款每 20 元加 1 分。")}
      ${history.length?button("rewind","撤回上一轮","plain"):""}</section></div></div>`;
    }
    root.onclick=e=>{
      const a=e.target.closest("button")?.dataset.action;
      if(!a)return;
      if(a==="again")return again();
      if(a==="timer"){timed=!timed;draw();return}
      if(a.startsWith("zone-")){zone=Number(a.slice(5));draw();return}
      if(a==="rewind"||a.startsWith("back-")){
        const i=a==="rewind"?history.length-1:Number(a.slice(5));
        ({s,zone}=history[i]);history.length=i;seconds=40;draw();scrollTo(0,0);return;
      }
      if(Object.hasOwn(costs,a))run(a);
    };
    const clock=setInterval(()=>{
      if(!timed||s.turn>=8||document.hidden)return;
      if(--seconds<=0)run("normal");
      else root.querySelector("#stormtime").textContent=seconds+" 秒";
    },1000);
    draw();return ()=>{clearInterval(clock);root.onclick=null};
  }
  if(typeof module==="object")module.exports={start,advance,outlook,score,waiting};else window.Arcade.storm=game;
})();
