"use strict";
const test=require("node:test"),assert=require("node:assert/strict");
const M=require("../website/game/match.js"),engine=require("../website/engine.js");
const server=require("../game-server.cjs");

test("随机分配与逐单选择可相互复算，错误选择被拒绝",()=>{
  for(const seed of [0,42,328,4294967295]){
    const a=engine.simulate({seed}),requests=a.orders.map(o=>o.applicant);
    const b=engine.simulate({seed,share:0,requests});
    assert.deepEqual(b.orders,a.orders);assert.deepEqual(b.riders,a.riders);
    assert.throws(()=>engine.simulate({requests:requests.slice(1)}));
    assert.throws(()=>engine.simulate({requests:new Array(60)}));
    assert.throws(()=>engine.simulate({requests,focus:false}));
    assert.throws(()=>engine.simulate({requests,policy:"refund"}));
  }
});
test("全普通、全申请、个人翻转、预算和总时间逐笔核对",()=>{
  for(const seed of [4,27,92,3201,4294967295]){
    const g=M.create(seed);
    const first=g.settle(M.seats(()=>false));
    assert.deepEqual(first.world.orders,g.base.orders);
    assert.equal(first.world.stats.net,0);
    const second=g.settle(M.seats(()=>true));
    assert.deepEqual(second.world.orders,g.all.orders);
    assert.ok(g.scores.every(Number.isFinite));
    for(let r=2;r<5;r++)g.settle(M.seats(i=>g.money[i]>=5&&(r+i)%3!==0));
    assert.throws(()=>g.settle(M.seats(()=>false)));
    for(let i=0;i<20;i++){
      const ids=g.history.map(h=>h.rows[i].id);
      assert.equal(new Set(ids).size,5);
      let score=0,money=15;
      for(const h of g.history){
        const row=h.rows[i],o=row.order,b=g.base.orders[o.id],flip=g.compare(h.round,i);
        assert.equal(o.applicant,h.votes[i]);assert.equal(o.at,b.at);
        assert.deepEqual(o.from,b.from);assert.deepEqual(o.to,b.to);assert.equal(o.ready,b.ready);
        assert.ok(o.delivered>=o.pickup&&o.pickup>=o.ready/4);
        if(!money)assert.equal(flip,null);
        else{
          assert.notEqual(flip.alt.applicant,o.applicant);
          const total=h.world.orders.reduce((sum,a,k)=>sum+a.delivered-flip.world.orders[k].delivered,0);
          assert.equal(total,flip.impact-flip.saved);
          assert.equal(row.gain-(b.delivered-flip.alt.delivered-(flip.alt.accepted?5:0)),flip.benefit);
        }
        if(o.accepted){money-=5;score-=5}
        score+=b.delivered-o.delivered;
        assert.equal(row.left,money);assert.ok(money>=0);assert.equal(row.total,score);
      }
    }
  }
});
test("20 个独立座位同时提交五轮，提交前不公开本轮选择",async t=>{
  const s=server();await new Promise(ok=>s.listen(0,"127.0.0.1",ok));
  t.after(()=>s.close());
  async function call(action,p={},extra={}){
    const r=await fetch("http://127.0.0.1:"+s.address().port+"/api",{method:"POST",
      headers:{"Content-Type":"application/json"},body:JSON.stringify({action,code:p.code,token:p.token,...extra})});
    return r.json();
  }
  const host=await call("create");
  const people=[host,...await Promise.all(Array.from({length:19},()=>call("join",host)))].sort((a,b)=>a.me-b.me);
  assert.equal(new Set(people.map(p=>p.token)).size,20);
  assert.ok((await call("join",host)).error);
  assert.ok((await call("start",people[1],{round:0})).error);
  const local=M.create(host.seed);
  for(let round=0;round<5;round++){
    const state=await call(round?"next":"start",host,{round});
    assert.equal(state.phase,"vote");
    const votes=M.seats(i=>(round+i)%2===0);
    const hidden=await call("vote",host,{round,vote:votes[0]});
    assert.equal(hidden.locked,true);
    assert.ok((await call("vote",host,{round,vote:false})).error);
    assert.ok((await call("auto",host,{round})).error);
    const check=await call("poll",people[1]);
    assert.equal(check.locked,false);assert.equal(check.history.length,round);
    assert.deepEqual(Object.keys(check).sort(),["token","code","me","seed","humans","phase","done","locked","remaining","history","autos"].sort());
    await Promise.all(people.slice(1).map(p=>call("vote",p,{round,vote:votes[p.me]})));
    local.settle(votes);
    for(const p of [host,people[7],people[19]]){
      const result=await call("poll",p);
      assert.equal(result.phase,"result");assert.deepEqual(result.history,local.history.map(h=>h.votes));
    }
  }
  assert.ok((await call("next",host,{round:5})).error);
  await call("close",host);assert.ok((await call("poll",people[3])).error);
});
