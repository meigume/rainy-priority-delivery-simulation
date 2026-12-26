"use strict";
const test=require("node:test");
const assert=require("node:assert/strict");
const {checked, personal}=require("../experiments/study.js");
const {simulate,policies,defaults}=require("../website/engine.js");

test("拒绝非法参数与不配对的退款基准",()=>{
  for(const x of [{orders:0},{riders:25},{price:-1},{capacity:1.5},{policy:"invalid"},
    {rain:5},{patience:NaN},{budget:-1},{seed:Infinity},{longTail:1}])
    assert.throws(()=>simulate(x), RangeError);
  assert.throws(()=>simulate({policy:"refund"}, simulate({policy:"normal",seed:41})));
});

test("无人申请时，各规则和普通配送逐单相同",()=>{
  const base=simulate({share:0,policy:"normal"});
  for(const policy of policies)
    assert.deepEqual(checked({share:0,policy,patience:60},base).orders,base.orders);
});

test("配对重放、载量、在途配额和街道路程",()=>{
  for(const policy of policies) {
    for(const c of [{...defaults,policy},{...defaults,policy,rain:4,riders:2,orders:120,
      capacity:1,share:100,patience:15,refuse:true,longTail:true},
      {...defaults,policy,share:100,patience:0,budget:5}]) {
      const w=checked(c);
      assert.deepEqual(w,simulate(c));
      for(const r of w.riders) {
        let km=0;
        for(let i=1;i<r.path.length;i++) {
          const [t,x,y]=r.path[i], [prev,a,b]=r.path[i-1];
          const d=Math.abs(x-a)+Math.abs(y-b);
          assert.ok(t>prev && d<=1 && x>=0 && x<=12 && y>=0 && y<=10);
          if(d) assert.equal(t-prev,(3+c.rain)/4);
          km+=d/4;
        }
        assert.equal(km,r.blocks/4);
        const jobs=w.orders.filter(o=>o.rider===r.id);
        for(const o of jobs) {
          assert.ok(o.assigned>=o.arrival);
          if(o.pickup!==null) {
            assert.ok(o.assigned<=o.pickup);
            const carrying=jobs.filter(j=>j.pickup!==null && j.pickup<=o.pickup && o.pickup<j.delivered);
            assert.ok(carrying.length<=c.capacity);
          }
          if(policy==="quota" && o.accepted) {
            const live=jobs.filter(j=>j.accepted && j.assigned<=o.assigned && o.assigned<(j.delivered??j.cancelled));
            assert.equal(live.length,1);
          }
        }
      }
    }
  }
});

test("退款不改派单，取消订单不收费，价格只影响账目",()=>{
  const b=simulate({policy:"normal"}), p=simulate(), f=simulate({policy:"refund"},b);
  assert.deepEqual(p.orders,f.orders);
  assert.deepEqual(p.orders,simulate({price:0}).orders);
  const earned=p.orders.filter(o=>o.accepted && o.delivered!==null &&
    b.orders[o.id].delivered!==null && b.orders[o.id].delivered-o.delivered>=1);
  assert.equal(f.stats.net,earned.length*5);
  assert.ok(f.stats.refunds>0);
  const none=simulate({patience:1});
  assert.equal(none.stats.cancelled,60);
  assert.equal(none.stats.mean,null);
  assert.equal(none.stats.net,0);
});

test("同一目标单的四种选择与两端申请概率",()=>{
  const rows=personal(4);
  assert.equal(rows[0].A,rows[0].B);
  assert.equal(rows[0].D,rows[0].C);
  assert.ok(rows.every(o=>o.private+o.others===o.total));
  const all=simulate({share:100});
  assert.ok(all.orders.every(o=>o.applicant));
  assert.ok(all.stats.accepted>0);
});

test("保护全部旧单的获准机会依赖延误预算",()=>{
  const w=simulate({policy:"protect",budget:0});
  assert.equal(w.stats.accepted,0);
  assert.ok(simulate({policy:"protect",budget:10}).stats.accepted>0);
});
