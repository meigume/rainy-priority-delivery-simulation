'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const design = require('../results/design.json');

// 读取静态网页实际发布的脚本，使用独立上下文，避免污染其他测试。
const context = vm.createContext();
vm.runInContext('globalThis.window = globalThis',context);
vm.runInContext(fs.readFileSync(path.join(__dirname,'../website/data.js'),'utf8'),context);
const rows = context.FRONTIER;
const policyNames = design.policies.filter(name=>name!=='normal');
const near = (a,b) => assert.ok(Math.abs(a-b)<1e-5, a+' 与 '+b+' 不一致');

test('专送网页覆盖实验设计中每组条件且只出现一次', () => {
  const keys=new Set(rows.map(r=>[r.scenario,r.riders,r.dispatch,r.policy].join('/')));
  assert.equal(keys.size,rows.length);
  for(const scenario of Object.keys(design.scenarios)) {
    for(const riders of design.riders) {
      for(const dispatch of design.dispatch) {
        for(const policy of policyNames) {
          const key=[scenario,riders,dispatch,policy].join('/');
          assert.ok(keys.delete(key),'缺少 '+key);
        }
      }
    }
  }
  assert.equal(keys.size,0);
});

test('配对口径、未观测值与取消折算一致', () => {
  for(const r of rows) {
    assert.equal(r.seeds,design.seeds.length);
    assert.ok(r.orders>=r.applicants && r.applicants>=r.sold && r.sold>=r.paired_sold);
    assert.ok(r.paired>=r.paired_app && r.paired_app>=r.paired_sold && r.paired_sold>=r.hits);
    assert.equal(r.buyer===null,r.paired_sold===0);
    if(r.paired_sold>0) near(r.hit,r.hits/r.paired_sold);
    else assert.equal(r.hit,null);
    if(r.scenario!=='cancel') {
      near(r.base_cancel,0);
      near(r.cancel,0);
      near(r.loss30,r.all);
      near(r.loss120,r.all);
    }
  }
});

test('收费、退款、骑手分成和里程增量成本可复算', () => {
  const c=design.config;
  for(const r of rows) {
    near(r.fees,r.sold*c.fee);
    near(r.share,r.fees*c.rider_share);
    near(r.comp,r.refunds*c.comp/c.fee);
    near(r.cash,r.fees-r.refunds-r.comp-r.share);
    near(r.after_km,r.cash-c.cost_per_km*r.km);
  }
});
