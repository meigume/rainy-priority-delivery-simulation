"use strict";
const assert=require("node:assert/strict");
const {simulate,policies}=require("../website/engine.js");
const mean=a=>a.length?a.reduce((x,y)=>x+y,0)/a.length:null;
const delta=(x,y)=>x===null||y===null?null:x-y;
const main={rain:2,riders:8,orders:60,price:5,share:30,capacity:3,patience:0};
function checked(config,base) {
  const w=simulate(config,base);
  const s=w.stats;
  assert.equal(s.delivered+s.cancelled,w.orders.length);
  assert.equal(s.fees,s.accepted*w.config.price);
  assert.ok(s.net>=0 && s.net===s.fees-s.refunds);
  for(const o of w.orders) {
    assert.equal(o.delivered===null,o.cancelled!==null);
    if(o.cancelled!==null) {
      assert.equal(o.pickup,null);
      assert.equal(o.cancelled,o.arrival+config.patience);
    } else {
      assert.ok(o.pickup>=o.ready/4 && o.delivered>o.pickup);
    }
    if(o.accepted) assert.ok(o.applicant && o.gain>=(w.config.policy==="dynamic"?3:1));
    if(base) {
      const b=base.orders[o.id];
      for(const key of ["at","ready","applicant"]) assert.equal(b[key],o[key]);
      assert.deepEqual(b.from,o.from);
      assert.deepEqual(b.to,o.to);
    }
  }
  for(const r of w.riders) {
    assert.equal(r.load,0);
    assert.equal(r.route.length,0);
    assert.ok(r.active<=w.end*4);
  }
  return w;
}

// 同一笔订单改变申请选择，其余订单共用原来的随机数和位置。
function personal(seed) {
  const focus=Math.floor(main.orders/2);
  const run=(share,choice)=>checked({...main,seed,share,focus:choice}).orders[focus];
  const a=run(0,false), d=run(0,true);
  return Array.from({length:11},(_,i)=>{
    const share=i*10, b=run(share,false), c=run(share,true);
    for(const o of [b,c,d]) {
      assert.deepEqual(o.from,a.from);
      assert.deepEqual(o.to,a.to);
      assert.equal(o.at,a.at);
    }
    const [A,B,C,D]=[a,b,c,d].map(o=>o.delivered-o.arrival);
    assert.equal((A-B)+(B-C),A-C);
    return {seed,share,focus,A,B,C,D,alone:A-D,others:A-B,private:B-C,total:A-C,
      accepted:+c.accepted,conflict:+(B>C && C>A)};
  });
}

function compare(config,policy,base) {
  const w=policy==="normal"?base:checked({...config,policy},base);
  const s=w.stats, b=base.stats;
  const pair=w.orders.filter(o=>o.delivered!==null && base.orders[o.id].delivered!==null);
  const diff=o=>o.delivered-base.orders[o.id].delivered;
  const loss=(world,penalty)=>mean(world.orders.map(o=>o.delivered===null?penalty:o.delivered-o.arrival));
  const accepted=pair.filter(o=>o.accepted);
  const {seed,rain,riders,orders}=config;
  return {seed,policy,rain,riders,orders,patience:config.patience,
    long_tail:+!!config.longTail,refuse:+!!config.refuse,
    mean:s.mean,base_mean:b.mean,mean_delta:delta(s.mean,b.mean),p95_delta:delta(s.p95,b.p95),
    common:pair.length,common_delta:mean(pair.map(diff)),
    ordinary_delta:mean(pair.filter(o=>!o.applicant).map(diff)),
    applicant_delta:mean(pair.filter(o=>o.applicant).map(diff)),
    applicants:w.orders.filter(o=>o.applicant).length,accepted:s.accepted,
    accepted_common:accepted.length,accepted_delta:mean(accepted.map(diff)),
    faster:accepted.filter(o=>diff(o)<0).length,
    active_delta:s.active-b.active,km_delta:s.km-b.km,fees:s.fees,refunds:s.refunds,net:s.net,
    cancelled:s.cancelled,base_cancelled:b.cancelled,
    loss60_delta:loss(w,60)-loss(base,60),loss120_delta:loss(w,120)-loss(base,120)};
}
function study() {
  const tables={personal:[],policies:[],stress:[],sensitivity:[]};
  for(let seed=1;seed<=30;seed++) {
    tables.personal.push(...personal(seed));
    const c={...main,seed};
    const b=checked({...c,policy:"normal"});
    for(const p of policies) tables.policies.push(compare(c,p,b));
    // 事后检查 2 分钟门槛下的零获准现象，不改变主实验的门槛。
    for(const budget of [0,1,2,3,5,10]) {
      for(const p of ["priority","protect"])
        tables.sensitivity.push({budget,...compare({...c,budget},p,b)});
    }
    function stress(scenario,options) {
      const config={...c,...options};
      const base=checked({...config,policy:"normal"});
      tables.stress.push({scenario,...compare(config,"priority",base)});
    }
    for(let rain=0;rain<=4;rain++)
      for(const riders of [6,8,10,12,14]) stress("grid",{rain,riders});
    stress("patience",{patience:20});
    stress("prep",{longTail:true});
    stress("refusal",{refuse:true});
    stress("demand",{orders:90});
    stress("supply",{riders:6});
    stress("combined",{orders:90,riders:6,rain:4,patience:30,longTail:true,refuse:true});
  }
  return tables;
}
if(require.main===module) process.stdout.write(JSON.stringify(study()));
module.exports={checked,compare,personal};

