// R36–R38 共用引擎。时钟单位为 15 秒，一格街道为 250 米。
(function (root) {
  "use strict";
  const policies = ["normal", "priority", "protect", "quota", "dynamic", "refund"];
  const defaults = {seed:42, rain:2, riders:8, orders:60, share:30, price:5,
    capacity:3, patience:60, policy:"priority", longTail:false, refuse:false, focus:null, budget:2};
  const distance = (a,b) => Math.abs(a[0]-b[0])+Math.abs(a[1]-b[1]);
  function input(options) {
    const c = {...defaults,...options};
    const limits = {seed:[0,4294967295],rain:[0,4],riders:[2,24],orders:[10,120],
      share:[0,100],price:[0,30],capacity:[1,4],patience:[0,120],budget:[0,10]};
    for(const [key,[lo,hi]] of Object.entries(limits)) {
      if(!Number.isInteger(c[key]) || c[key]<lo || c[key]>hi) throw RangeError(key);
    }
    if(!policies.includes(c.policy) || ![null,true,false].includes(c.focus) ||
       typeof c.longTail!=="boolean" || typeof c.refuse!=="boolean") throw RangeError("参数错误");
    return c;
  }
  // 每个样本先生成全部外生变量。不同规则不会消耗不同数量的随机数。
  function generate(c) {
    let state=c.seed;
    function rand() {
      state=(Math.imul(1664525,state)+1013904223)>>>0;
      return state/4294967296;
    }
    const point=()=>[Math.floor(rand()*13),Math.floor(rand()*11)];
    const initial=Array.from({length:24},point);
    const orders=Array.from({length:c.orders},()=>{
      const from=point(), to=point();
      if(!distance(from,to)) to[0]=(to[0]+1)%13;
      const at=Math.floor(360*rand()), u=rand(), label=rand();
      // 两种备餐分布期望均为 6 分钟（离散取整有微小误差）。
      const prep=c.longTail ? Math.round(8-16*Math.log(1-u)) : 12+Math.round(24*u);
      return {from,to,at,arrival:at/4,ready:at+prep,applicant:label<c.share/100,
        rider:null, assigned:null, pickup:null, delivered:null, cancelled:null, accepted:false, gain:0};
    }).sort((a,b)=>a.at-b.at);
    orders.forEach((o,id)=>{o.id=id;});
    // 游戏按到达顺序提交全体选择，不改变原模拟的随机数序列。
    if(c.requests!==undefined) {
      if(c.focus!==null || c.policy==="refund" || !Array.isArray(c.requests) || c.requests.length!==orders.length ||
         orders.some(o=>typeof c.requests[o.id]!=="boolean")) throw RangeError("订单选择无效");
      orders.forEach(o=>{o.applicant=c.requests[o.id];});
    }
    if(c.focus!==null) orders[Math.floor(c.orders/2)].applicant=c.focus;
    return {initial,orders};
  }

  function simulate(options={},baseline=null) {
    const c=input(options), {initial,orders}=generate(c);
    const step=3+c.rain;
    const riders=initial.slice(0,c.riders).map((pos,id)=>({
      id,pos, next:null, due:0, route:[], load:0, active:0, blocks:0, path:[[0,...pos]]
    }));
    const pending=[];
    let cursor=0, finished=0, t=0, refused=0;
    // 正数是取餐，负数是送达。沿街道行驶时只能在下一个路口改道。
    const orderOf=s=>orders[Math.abs(s)-1];
    const dest=s=>s>0?orderOf(s).from:orderOf(s).to;
    function forecast(r,route) {
      let time=r.next?r.due:t, pos=r.next||r.pos, load=r.load, total=0, blocks=0;
      const eta={};
      for(const s of route) {
        const o=orderOf(s), p=dest(s), d=distance(pos,p);
        time+=step*d;
        blocks+=d;
        pos=p;
        if(s>0) {
          if(++load>c.capacity) return null;
          time=Math.max(time,o.at+24);
        } else {
          load--;
          eta[o.id]=time;
          total+=time;
        }
      }
      return {total,eta,blocks};
    }
    function assign(o) {
      const choices=[], old=riders.map(r=>forecast(r,r.route));
      let normal=null, blocked=false;
      for(const r of riders) {
        // 每人最多排 5 笔未完成订单，多余订单在公共队列按到达次序等候。
        if((r.route.length+r.load)/2>=5) continue;
        const before=old[r.id];
        const quota=r.route.some(s=>s<0 && orderOf(s).accepted);
        for(let i=0;i<=r.route.length;i++) {
          const inserted=r.route.slice();
          inserted.splice(i,0,o.id+1);
          for(let j=i+1;j<=inserted.length;j++) {
            const route=inserted.slice();
            route.splice(j,0,-o.id-1);
            const f=forecast(r,route);
            if(!f) continue;
            // 把旧路线延长超过 2 公里的额外任务可拒绝，空闲骑手照常接单。
            if(c.refuse && r.route.length && f.blocks-before.blocks>8) {
              blocked=true;
              continue;
            }
            const q={r,route,eta:f.eta,cost:f.total-before.total,quota};
            if(!normal || q.cost<normal.cost) normal=q;
            if(o.applicant && c.policy!=="normal") choices.push(q);
          }
        }
      }
      if(blocked) refused++;
      if(!normal) return false;
      let best=null;
      const strict=c.policy==="dynamic", protect=c.policy==="protect";
      const open=!strict || riders.some(r=>!r.next && !r.route.length);
      for(const q of choices) {
        if(!open) break;
        if(c.policy==="quota" && q.quota) continue;
        if(normal.eta[o.id]-q.eta[o.id]<(strict?12:4)) continue;
        // 候选和普通方案可能分配给不同骑手，两条旧路线都要核对。
        let ok=true;
        for(const r of q.r===normal.r?[q.r]:[q.r,normal.r]) {
          const ref=r===normal.r?normal.eta:old[r.id].eta;
          const alt=r===q.r?q.eta:old[r.id].eta;
          for(const s of r.route) {
            if(s>0) continue;
            const prev=orderOf(s);
            if((protect||!prev.applicant) && alt[prev.id]-ref[prev.id]>4*c.budget) ok=false;
          }
        }
        if(ok && (!best || q.cost<best.cost)) best=q;
      }
      const chosen=best||normal;
      o.accepted=!!best;
      o.gain=(normal.eta[o.id]-chosen.eta[o.id])/4;
      o.rider=chosen.r.id;
      o.assigned=t/4;
      chosen.r.route=chosen.route;
      return true;
    }
    function mark(r) {
      const last=r.path.at(-1);
      if(last[0]!==t/4) r.path.push([t/4,...r.pos]);
    }
    function service(r) {
      while(!r.next && r.route.length && !distance(r.pos,dest(r.route[0]))) {
        const s=r.route[0], o=orderOf(s);
        if(s>0 && o.ready>t) break;
        r.route.shift();
        if(s>0) {
          r.load++;
          o.pickup=t/4;
        } else {
          r.load--;
          o.delivered=t/4;
          finished++;
        }
        if(r.load<0 || r.load>c.capacity) throw Error("载量错误");
      }
    }
    for(;finished<c.orders || riders.some(r=>r.next);t++) {
      if(t>60000) throw Error("未能排空订单");
      for(const r of riders) {
        if(r.next && r.due===t) {
          r.pos=r.next;
          r.next=null;
          r.blocks++;
          mark(r);
        }
        service(r);
      }
      while(cursor<orders.length && orders[cursor].at===t) pending.push(orders[cursor++]);
      if(c.patience) {
        for(const o of orders) {
          if(o.at+4*c.patience!==t || o.pickup!==null) continue;
          if(o.rider===null) pending.splice(pending.indexOf(o),1);
          else {
            const r=riders[o.rider];
            r.route=r.route.filter(s=>orderOf(s)!==o);
          }
          o.cancelled=t/4;
          finished++;
        }
      }
      while(pending.length && assign(pending[0])) pending.shift();
      for(const r of riders) {
        service(r);
        if(!r.next && r.route.length) {
          const p=dest(r.route[0]), a=r.pos, axis=p[0]!==a[0]?0:1;
          if(p[axis]!==a[axis]) {
            mark(r);
            r.next=a.slice();
            r.next[axis]+=Math.sign(p[axis]-a[axis]);
            r.due=t+step;
          }
        }
        if(r.next || r.route.length) r.active++;
      }
    }
    const done=orders.filter(o=>o.delivered!==null);
    const elapsed=done.map(o=>o.delivered-o.arrival).sort((a,b)=>a-b);
    const accepted=orders.filter(o=>o.accepted);
    if(c.policy==="refund") {
      if(!baseline) baseline=simulate({...c,policy:"normal"});
      if(baseline.config.policy!=="normal" || Object.keys(defaults).some(k=>
        k!=="policy" && k!=="price" && c[k]!==baseline.config[k])) throw Error("退款基准不匹配");
    }
    const returns=accepted.filter(o=>{
      if(o.cancelled!==null) return true;
      if(c.policy!=="refund") return false;
      const b=baseline.orders[o.id];
      return b.delivered===null || b.delivered-o.delivered<1;
    });
    const fees=accepted.length*c.price, refunds=returns.length*c.price;
    const stats={mean:elapsed.length?elapsed.reduce((a,b)=>a+b,0)/elapsed.length:null,
      p95:elapsed.length?elapsed[Math.ceil(.95*elapsed.length)-1]:null,
      km:riders.reduce((v,r)=>v+r.blocks,0)/4, active:riders.reduce((v,r)=>v+r.active,0)/4,
      accepted:accepted.length, delivered:done.length, cancelled:c.orders-done.length,
      fees,refunds,net:fees-refunds,refused};
    return {config:c,orders,riders,end:(t-1)/4,stats};
  }
  const api={simulate,defaults,policies};
  if(typeof module!=="undefined" && module.exports) module.exports=api;
  else root.Delivery=api;
})(globalThis);
