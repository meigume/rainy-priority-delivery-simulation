(function () {
  "use strict";

  window.Arcade = window.Arcade || {};
  window.Arcade.platform = function ({root, seed, city, button, stats, rng, again}) {
    const initial = {
      day: 1, cash: 4200, customers: 3200, riders: 12, trust: 68, morale: 66,
      price: 8, priorityFee: 5, limit: 40, subsidy: 3, riderPay: 34, capacity: 3,
      refund: 25, dispatch: "dynamic", zoneLimit: 0, history: [], log: [],
      shocks: [], score: null, finished: false
    };
    let s = clone(initial);
    const weatherNames = ["晴", "阴", "小雨", "大雨", "暴雨"];
    const events = [
      {name:"写字楼午高峰", demand:1.12, supply:0, note:"午间订单集中，需求增加 12%。"},
      {name:"骑手社群传播", demand:1, supply:2, note:"平台口碑带来骑手报名。"},
      {name:"商圈促销", demand:1.18, supply:0, note:"合作商圈促销拉高订单量。"},
      {name:"道路施工", demand:1.04, supply:-1, note:"道路施工降低运力。"},
      {name:"平静的一天", demand:1, supply:0, note:"没有显著突发变化。"},
      {name:"附近平台加价", demand:.94, supply:-1, note:"竞争平台短时加价，骑手流失。"}
    ];
    let dayWeather = 0, dayEvent = events[4], lastReport = null;

    function clone(value) { return JSON.parse(JSON.stringify(value)); }
    function fmt(n) { return Math.round(n).toLocaleString("zh-CN"); }
    function money(n) { return (n < 0 ? "−" : "") + "¥" + fmt(Math.abs(n)); }
    function clamp(n, lo, hi) { return Math.max(lo, Math.min(hi, n)); }
    function settings() {
      return [
        ["基础配送费", s.price, 3, 16, 1], ["优先费", s.priorityFee, 0, 12, 1],
        ["优先单限额", s.limit, 0, 120, 10], ["雨天补贴", s.subsidy, 0, 12, 1],
        ["骑手基础报酬", s.riderPay, 20, 60, 2],
        ["拼单上限", s.capacity, 1, 4, 1], ["超时退款比例", s.refund, 0, 100, 5],
        ["远区限单强度", s.zoneLimit, 0, 40, 5]
      ];
    }
    function dayRandom(day) { return rng((seed ^ Math.imul(day, 0x9e3779b1)) >>> 0); }
    function environment(day) {
      const draw=dayRandom(day);
      return {weather:clamp(Math.floor(draw()*5)+(day%9===0?1:0),0,4),event:events[Math.floor(draw()*events.length)],jitter:draw()};
    }
    function render() {
      const forecast=environment(s.day);
      dayWeather=forecast.weather;dayEvent=forecast.event;
      const rain = dayWeather;
      const mapPoints = [
        {x:2,y:3,label:"北区",color:"#74d5c2"},{x:6,y:2,label:"商圈",color:"#f6c66b"},
        {x:10,y:4,label:"东区",color:"#f28d8d"},{x:4,y:8,label:"南区",color:"#93a9ff"},
        {x:9,y:8,label:"站点",color:"#d9a7ff"}
      ];
      const map = city({points:mapPoints,lines:[{path:[[2,3],[6,2],[10,4],[9,8],[4,8],[2,3]],color:"#45627c"}],rain});
      const settingsHtml = settings().map(([label,val,min,max,step]) => `<label class="row platform-control"><span>${label}</span><strong>${settingLabel(label,val)}</strong><input type="range" data-setting="${label}" min="${min}" max="${max}" step="${step}" value="${val}"></label>`).join("");
      const sh = s.shocks.length ? `<p class="muted">已发生：${s.shocks.slice(-3).map(x=>esc(x)).join(" · ")}</p>` : "";
      const rows = s.log.slice(-6).reverse().map(x=>`<tr><td>第${x.day}天</td><td>${weatherNames[x.weather]}</td><td>${x.orders}</td><td>${money(x.revenue)}</td><td>${money(x.refunds)}</td><td>${money(x.profit)}</td><td>${x.retention}%</td></tr>`).join("");
      const report = lastReport ? `<section class="ticket stack"><h3>第${lastReport.day}天结算</h3><p>${lastReport.event}；${weatherNames[lastReport.weather]}。${lastReport.note}</p><p>完成 ${lastReport.delivered}/${lastReport.orders} 单，准时 ${lastReport.onTime}%；成交 ${money(lastReport.revenue)}，总成本 ${money(lastReport.cost)}，退款 ${money(lastReport.refunds)}，日利润 <strong>${money(lastReport.profit)}</strong>。</p><p>骑手报酬 ${money(lastReport.wages)}，雨天补贴 ${money(lastReport.subsidyCost)}，平台运营 ${money(lastReport.platformCost)}；顾客 ${fmt(lastReport.customers)}（留存 ${lastReport.retention}%），在线骑手 ${lastReport.riders} 人。</p></section>` : "";
      const actions = s.finished ? `${button("rewind","回退重做关键日","plain")}` : `${button("advance1","经营 1 天")}${button("advance5","快进 5 天","secondary")}${button("advanceEnd","快进到结局","secondary")}${s.history.length?button("rewind","回退重做关键日","plain"):""}`;
      const finishTop = s.score ? `<section class="ticket stack"><h3>30天经营总评：${s.score.grade}</h3><p>累计利润 ${money(s.score.profit)}；期末顾客 ${fmt(s.customers)}；期末在线骑手 ${s.riders} 人；顾客信任 ${s.trust}，骑手满意度 ${s.morale}。</p><p>${s.score.note}</p></section>` : "";
      root.innerHTML = `<div class="stack">
        <header class="row"><div><span class="kicker">平台经营 · 合成模拟</span><h2>平台老板模拟器</h2><p class="muted">第 ${Math.min(s.day,30)} / 30 天${s.finished?" · 经营结束":` · ${weatherNames[rain]} · ${dayEvent.name}`}</p></div><div class="actions">${actions}</div></header>
        ${finishTop || '<p class="muted">30 天后，现金不为负、顾客不少于 3,000、信任至少 55、骑手满意度至少 50 即获最高评级。每份已送达订单另收商家 3 元佣金。</p>'}
        ${stats([["现金",money(s.cash)],["顾客",fmt(s.customers)],["活跃骑手",s.riders+" 人"],["顾客信任",s.trust+" / 100"],["骑手满意度",s.morale+" / 100"]])}
        <div class="split"><section class="panel stack"><div class="row"><h3>今日经营决策</h3><button class="platform-action" data-action="dispatch">派单策略：${dispatchName(s.dispatch)} ▾</button></div><div class="platform-controls">${settingsHtml}</div><div class="actions"><button class="platform-action" data-action="setDispatch" data-value="dynamic">动态优先</button><button class="platform-action" data-action="setDispatch" data-value="protect">保护普通单</button><button class="platform-action" data-action="setDispatch" data-value="quota">优先配额</button><button class="platform-action" data-action="setDispatch" data-value="normal">关闭优先</button></div><small class="muted">价格、骑手报酬以元计，补贴以元/单计；优先单限额可设为0。远区限单是简化假设：按强度均匀削减远距离订单预测量，地图没有真实区域数据。关闭优先后订单按引擎普通派单规则处理。</small></section>
        <section class="panel stack"><h3>城市与经营状态</h3>${map}<p>天气影响配送速度，雨天补贴只在雨天支付。当前突发事件：<strong>${dayEvent.name}</strong></p>${sh}<p class="muted">合成假设：只有已送达订单收基础配送费；已送达的优先订单另收优先费。超过40分钟的已送达订单按比例退款，取消订单不收费。骑手报酬按引擎累计活跃分钟折算时薪。</p></section></div>
        ${report}<section class="panel stack"><div class="row"><h3>最近结算</h3><button class="platform-action" data-action="again">重新开局</button></div><div class="table-scroll"><table><thead><tr><th>日期</th><th>天气</th><th>订单</th><th>含佣金收入</th><th>退款</th><th>利润</th><th>留存</th></tr></thead><tbody>${rows||"<tr><td colspan=7>开始经营后显示逐日结果。</td></tr>"}</tbody></table></div></section>
      </div>`;
      if(s.finished) root.querySelector(".split").remove();
      root.querySelectorAll("input[data-setting]").forEach(el=>el.addEventListener("input",()=>{setSetting(el.dataset.setting,+el.value);const value=el.closest("label").querySelector("strong");value.textContent=settingLabel(el.dataset.setting,+el.value);}));
    }
    function setSetting(label,v) {
      const keys={"基础配送费":"price","优先费":"priorityFee","优先单限额":"limit","雨天补贴":"subsidy","骑手基础报酬":"riderPay","拼单上限":"capacity","超时退款比例":"refund","远区限单强度":"zoneLimit"};
      s[keys[label]]=v;
    }
    function settingLabel(label,v) { return `${v}${label.includes("比例")||label.includes("强度")?"%":label==="骑手基础报酬"?"元/时":label==="拼单上限"||label==="优先单限额"?"单":"元"}`; }
    function dispatchName(v) { return ({dynamic:"动态优先",protect:"保护普通单",quota:"优先配额",normal:"关闭优先"})[v]; }
    function esc(x) { return String(x).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]); }
    function play(n) {
      if(s.finished) return;
      for(let k=0;k<n&&!s.finished;k++) runDay();
      render();
    }
    function runDay() {
      const before=clone({...s,history:undefined});
      s.history.push(before);
      const env=environment(s.day);
      dayWeather=env.weather; dayEvent=env.event;
      const pressure=dayEvent.demand*(1+s.customers/16000);
      let orders=clamp(Math.round((s.customers/55+20)*pressure*(1-s.zoneLimit/160)*(0.9+env.jitter*.2)),10,120);
      const rain=dayWeather;
      const priorityShare=clamp(.48-s.priorityFee*.035+(rain>1?.04:0),.04,.68);
      const priorityOrders=Math.min(s.limit,Math.round(orders*priorityShare));
      const requests=Array(orders).fill(false);
      if(priorityOrders>0) for(let i=0;i<priorityOrders;i++) requests[Math.floor((i+.5)*orders/priorityOrders)]=true;
      const engPolicy=s.dispatch==="normal"?"normal":s.dispatch;
      const result=window.Delivery.simulate({seed:(seed+Math.imul(s.day,7919))>>>0,rain,riders:clamp(s.riders+dayEvent.supply,2,24),orders,share:Math.round(priorityShare*100),price:s.priorityFee,capacity:s.capacity,patience:clamp(42+Math.round(s.trust/4),20,90),policy:engPolicy,budget:3,requests:engPolicy==="normal"?undefined:requests});
      const delivered=result.stats.delivered, cancelled=result.stats.cancelled;
      const late=result.orders.filter(o=>o.delivered!==null&&o.delivered-o.arrival>40);
      const onTime=delivered?Math.round(100*(delivered-late.length)/delivered):0;
      const collectedBase=delivered*s.price;
      const collectedPriority=result.orders.filter(o=>o.delivered!==null&&o.accepted).length*s.priorityFee;
      const revenue=collectedBase+collectedPriority+3*delivered;
      const refunds=Math.round(late.reduce((sum,o)=>sum+s.price+(o.accepted?s.priorityFee:0),0)*s.refund/100);
      const wages=Math.round(result.stats.active/60*s.riderPay);
      const subsidyCost=rain>=2?Math.round(delivered*s.subsidy):0;
      const platformCost=Math.round(delivered*1+25);
      const cost=refunds+wages+subsidyCost+platformCost;
      const profit=revenue-cost;
      const retention=clamp(98.5+(onTime-75)*.035-(s.price-8)*.22+(s.trust-68)*.012,94,99.5);
      const newCustomers=Math.round(22+delivered*.16+(dayEvent.demand-1)*30);
      s.customers=clamp(Math.round(s.customers*retention/100+newCustomers),350,12000);
      s.cash+=profit;
      s.trust=clamp(Math.round(s.trust+(onTime-70)*.12-(s.refund<20?2:0)+(s.price<=8?1:0)),0,100);
      s.morale=clamp(Math.round(s.morale+(s.riderPay-34)*.16+(rain>=2?s.subsidy*.12:0)+(profit<0?-1:0)),0,100);
      s.riders=clamp(Math.round(s.riders+(s.riderPay>=38?1:s.riderPay<28?-1:0)+(s.morale>78?1:0)+(s.morale<35?-2:0)+dayEvent.supply),2,24);
      const item={day:s.day,weather:rain,event:dayEvent.name,note:dayEvent.note,orders,delivered,cancelled,onTime,revenue,cost,refunds,wages,subsidyCost,platformCost,profit,retention:Math.round(retention*10)/10,customers:s.customers,riders:s.riders,morale:s.morale};
      s.log.push(item); lastReport=item;
      if(dayEvent.name!=="平静的一天") s.shocks.push(dayEvent.name);
      if(s.day===30) {s.finished=true;finish();} else s.day++;
    }
    function finish() {
      const total=s.log.reduce((a,x)=>a+x.profit,0);
      const objective=(s.cash>=0?1:0)+(s.customers>=3000?1:0)+(s.trust>=55?1:0)+(s.morale>=50?1:0);
      s.score={profit:total,grade:objective===4?"卓越":objective===3?"稳健":objective===2?"承压":"危机",note:`四项目标达成 ${objective}/4：现金不为负、顾客不少于3,000、信任不低于55、骑手满意度不低于50。`};
    }
    function rewind() {
      if(!s.history.length) return;
      const history=s.history.slice(0,-1);
      const prev=s.history[s.history.length-1];
      s={...clone(prev),history};
      lastReport=s.log.length?s.log[s.log.length-1]:null;
      const env=environment(s.day); dayWeather=env.weather; dayEvent=env.event;
      render();
    }
    function click(e) {
      const el=e.target.closest("[data-action]"); if(!el||!root.contains(el)) return;
      const a=el.dataset.action;
      if(a==="advance1") play(1); else if(a==="advance5") play(5); else if(a==="advanceEnd") play(30);
      else if(a==="rewind") rewind(); else if(a==="again") again();
      else if(a==="setDispatch") {s.dispatch=el.dataset.value;render();}
      else if(a==="dispatch") {const vals=["dynamic","protect","quota","normal"];s.dispatch=vals[(vals.indexOf(s.dispatch)+1)%vals.length];render();}
    }
    root.addEventListener("click",click);
    const preview=environment(s.day);
    dayWeather=preview.weather; dayEvent=preview.event; render();
    return function cleanup() { root.removeEventListener("click",click); };
  };
})();
