"use strict";
(() => {
  const occasions=[
    ["线上面试","想在开场前吃完这份鸡排饭。"],["午休倒计时","下午第一节有课，面条不能放太久。"],
    ["赶末班车","带着行李等晚饭，司机可不会等你。"],["周末在家","今晚没有安排，先省下预算也不错。"],
    ["球赛开场","想在开赛前拿到披萨，免得错过进球。"],["朋友来访","大家都到了，只差最后一份炒饭。"],
    ["会议间隙","两场会议之间只剩一小段用餐时间。"],["夜班之前","出门后就没法接收这份外卖了。"],
    ["电影之夜","汤面送得晚，电影就要晚点开场。"],["最后一顿","今晚要赶火车，手里的钱还够吗？"]
  ];
  const wait=o=>o.delivered-o.arrival;
  const fee=o=>o.accepted?5:0;
  const mins=x=>Number(x.toFixed(2))+" 分";
  const signed=x=>x>0?"+"+x:String(x);
  function pair(seed,day){
    const config={seed:(seed+Math.imul(7619,day))>>>0,rain:[3,2,4,1,2,3,3,4,2,4][day],
      orders:26,riders:[4,4,3,5,3,4,4,3,4,3][day],share:[45,20,65,30,55,60,35,50,35,70][day],
      patience:0,price:5,policy:"priority",budget:8};
    const a=Delivery.simulate({...config,focus:false}),b=Delivery.simulate({...config,focus:true});
    const base=Delivery.simulate({...config,share:0,focus:false});
    const id=13, o=base.orders[id],km=(Math.abs(o.from[0]-o.to[0])+Math.abs(o.from[1]-o.to[1]))/4;
    const due=Math.max(14,Math.round(wait(o)+[1,-3,0,14,4,-2,0,2,6,-1][day]));
    const points=order=>100-Math.round(wait(order)*4)/4-fee(order)-(wait(order)>due?18:0);
    return {a,b,id,base,km,due,points,config};
  }
  function game({root,seed,city,button,stats,again}){
    const history=[];
    let open=false,day=0;
    const spent=()=>history.reduce((s,h)=>s+h.fee,0);
    const total=()=>history.reduce((s,h)=>s+h.score,0);
    const data=occasions.map((_,i)=>pair(seed,i));
    function line(world,id){
      const o=world.orders[id],r=world.riders[o.rider];
      const path=r.path.filter(([t])=>t>=o.assigned&&t<=o.delivered).map(([,x,y])=>[x,y]);
      return {path,color:"#ffcb52"};
    }
    function play(yes){
      if(open||day>=10||yes&&spent()>25)return;
      const d=data[day],o=(yes?d.b:d.a).orders[d.id],alt=(yes?d.a:d.b).orders[d.id];
      const effect=d.b.orders.reduce((s,b,i)=>s+(i===d.id?0:wait(b)-wait(d.a.orders[i])),0);
      history.push({yes,fee:fee(o),score:d.points(o),alt:d.points(alt),ok:wait(o)<=d.due,effect});
      open=true;render();
    }
    function render(){
      if(day===10){
        const noBuy=data.reduce((s,d)=>s+d.points(d.a.orders[d.id]),0);
        root.innerHTML=`<section class="ticket stack"><span class="kicker">十天挑战完成</span>
        <h2>${history.filter(h=>h.ok).length} 次按时吃上饭 · ${total()} 分</h2>
        <p>一共花了 ¥${spent()}，比十天全选普通配送${signed(total()-noBuy)} 分。剩余预算不加分。</p>
        <div class="table-scroll"><table><thead><tr><th>情境</th><th>方案</th><th>实付</th><th>得分</th><th>重选</th></tr></thead><tbody>
        ${history.map((h,i)=>`<tr><td>${occasions[i][0]}</td><td>${h.yes?"申请":"普通"}</td><td>¥${h.fee}</td><td>${h.score}</td><td>${button("back-"+i,"从这里开始","plain")}</td></tr>`).join("")}</tbody></table></div>
        <div class="actions">${button("again","再玩十天")}</div></section>`;
        return;
      }
      const d=data[day],o=d.base.orders[d.id],h=history[day],world=open?(h.yes?d.b:d.a):d.base;
      const item=world.orders[d.id],a=d.a.orders[d.id],b=d.b.orders[d.id];
      const diff=wait(a)-wait(b);
      const points=[{x:o.from[0],y:o.from[1],label:"店",color:"#ffe279"},{x:o.to[0],y:o.to[1],label:"家",color:"#6ef0d6"}];
      const values=stats([["挑战进度",(day+1)+" / 10"],["剩余预算","¥"+(30-spent())],["按时送达",history.filter(v=>v.ok).length+" 单"],["累计得分",total()]]);
      const compare=(t,v)=>`<div class="row"><span>${t}</span><strong>${mins(wait(v))}　¥${fee(v)}</strong></div>`;
      root.innerHTML=`${values}<div class="split"><section class="panel stack"><div class="row"><h2>${occasions[day][0]}</h2><span class="kicker">${["晴","小雨","中雨","大雨","暴雨"][d.config.rain]} · ${d.config.riders} 名骑手</span></div>
      <p>${occasions[day][1]} 你希望在 <strong>${d.due} 分钟</strong>内收到餐。</p>
      ${city({points,lines:open?[line(world,d.id)]:[{path:[o.from,[o.to[0],o.from[1]],o.to],color:"#70b6d8"}],rain:d.config.rain})}
      <small>${open?"黄线是负责此单的骑手接单后的行驶轨迹。":"蓝线表示店到家的最短街道路线。"} 店家距离 ${d.km} 公里，其他顾客申请概率为 ${d.config.share}%。</small></section>
      <section class="ticket stack">${open?`<span class="kicker">${h.yes?(h.fee?"优先获准":"申请未获准"):"普通配送"} · ${h.ok?"赶上了":"迟到了"}</span>
      <h2>等了 ${mins(wait(item))}钟</h2><p>本日 ${h.score} 分，${h.fee?"已扣 5 元":"未扣费"}。</p><hr>
      ${compare("普通配送",a)}${compare("申请优先",b)}
      <p>固定其他 25 人的选择，申请优先使你${diff===0?"等得一样久":(diff>0?"少等 ":"多等 ")+mins(Math.abs(diff))+"钟"}。其余顾客合计${h.effect===0?"等待不变":(h.effect>0?"多等 ":"少等 ")+mins(Math.abs(h.effect))+"钟"}。</p>
      <small>${b.accepted?"获准时预计提速，之后的插单仍可能改变结果。":"即使没获准，申请也会放弃对普通旧单的延误保护。"}${!h.yes&&spent()>25?"余额不足，申请结果仅作假设比较。":""}</small>
      <div class="actions">${button("next",day===9?"看十天成绩":"下一天 →")}${button("back-"+day,"重选","plain")}</div>`:
      `<span class="kicker">第 ${day+1} 天 · 结账</span><h2>值得多花 5 元吗？</h2>
      <p>如果全城都不申请，你的餐要等 <b>${mins(wait(o))}钟</b>。其他人也可能加价，实际时间会变。</p>
      <hr>${button("ordinary","普通配送 · 不花钱","secondary")}
      ${spent()<=25?button("priority","申请优先 · 获准扣 ¥5"):"<small>30 元已花完，只能选普通。</small>"}
      <small>每天从 100 分起算，每等 1 分钟和每花 1 元各扣 1 分。错过用餐时间再扣 18 分。十天得分越高越好，申请不保证提前。</small>`}</section></div>`;
    }
    root.onclick=e=>{
      const a=e.target.closest("button")?.dataset.action;if(!a)return;
      if(a==="again")return again();
      if(a==="next"&&open){day++;open=false;render()}
      if(a.startsWith("back-")){day=Number(a.slice(5));history.length=day;open=false;render()}
      if(a==="ordinary"||a==="priority")play(a==="priority");
      scrollTo(0,0);
    };
    render();return ()=>{root.onclick=null};
  }
  if(typeof module==="object")module.exports={pair};else window.Arcade.customer=game;
})();
