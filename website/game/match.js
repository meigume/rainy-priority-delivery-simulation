// 同一批外卖反复演算。座位号固定，每回合重新抽取一份订单。
(function(root){
  "use strict";
  const engine=typeof module==="object"?require("../engine.js"):root.Delivery;
  const size=20, rounds=5, price=5, cash=15;
  const names="小满 阿柚 栗子 海盐 松饼 北北 豆花 柚茶 云朵 阿布 青柠 方糖 桃酥 月白 萝卜 阿团 桂圆 甜橙 糯米 小麦".split(" ");
  const seats=fn=>Array.from({length:size},(_,i)=>fn(i));
  const count=a=>a.filter(Boolean).length;
  const wait=o=>o.delivered-o.arrival;
  function random(seed){
    let n=seed>>>0;
    return ()=>{n=(Math.imul(1664525,n)+1013904223)>>>0;return n/4294967296};
  }
  function create(seed){
    if(!Number.isSafeInteger(seed)||seed<0||seed>4294967295)throw Error("无效城市编号");
    const rng=random(seed^0xb21fa1), order=seats(i=>i);
    for(let i=size-1;i>0;i--){
      const j=Math.floor(rng()*(i+1));
      [order[i],order[j]]=[order[j],order[i]];
    }
    const config={seed,rain:3,riders:3,orders:size,patience:0,price,policy:"priority",budget:10};
    const simulate=requests=>engine.simulate({...config,requests});
    const base=simulate(seats(()=>false)), all=simulate(seats(()=>true));
    const history=[], scores=seats(()=>0), money=seats(()=>cash);
    const ids=round=>seats(i=>order[(i+round*7)%size]);
    function bot(i){
      if(money[i]<price)return false;
      const last=history.at(-1), mood=[.18,.36,.57,.77][i%4];
      const threshold=mood+(last?(last.n/size-.4)*.55:0);
      return random((seed^Math.imul(i+1,2654435761)^Math.imul(history.length+1,1779033703))>>>0)()<threshold;
    }
    function settle(votes){
      const round=history.length;
      if(round>=rounds||!Array.isArray(votes)||votes.length!==size||
        money.some((m,i)=>typeof votes[i]!=="boolean"||(votes[i]&&m<price)))throw Error("本轮选择无效");
      const map=ids(round), mask=seats(()=>false);
      map.forEach((id,i)=>mask[id]=votes[i]);
      const world=simulate(mask);
      const rows=map.map((id,i)=>{
        const order=world.orders[id], fee=order.accepted?price:0;
        const delta=wait(base.orders[id])-wait(order), gain=delta-fee;
        scores[i]+=gain; money[i]-=fee;
        return {i,id,order,fee,delta,gain,total:scores[i],left:money[i]};
      });
      const result={round,rows,votes:votes.slice(),mask,world,n:count(votes)};
      history.push(result);
      return result;
    }
    function compare(round,i){
      const h=history[round], row=h.rows[i], id=row.id;
      if(!row.order.applicant&&row.left<price)return null;
      const other=simulate(h.mask.map((v,j)=>j===id?!v:v));
      const alt=other.orders[id], saved=wait(alt)-wait(row.order);
      const impact=h.world.orders.reduce((sum,o,j)=>sum+(id===j?0:wait(o)-wait(other.orders[j])),0);
      return {world:other,alt,saved,impact,benefit:saved+(alt.accepted?price:0)-row.fee};
    }
    return {seed,history,scores,money,ids,bot,settle,compare,base,all};
  }
  const api={create,names,size,rounds,price,cash,seats,count,wait};
  if(typeof module==="object")module.exports=api;else root.Match=api;
})(globalThis);
