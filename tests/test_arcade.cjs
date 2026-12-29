"use strict";
const test=require("node:test"),assert=require("node:assert/strict");
global.Delivery=require("../website/engine.js");
const {pair}=require("../website/arcade/customer.js");
const storm=require("../website/arcade/storm.js");
test("十天预算挑战只改变目标顾客的申请，费用与送达时间可复算",()=>{
  const results=new Set();
  for(let seed=1;seed<=25;seed++)for(let day=0;day<10;day++){
    const d=pair(seed,day),{a,b,id}=d;
    for(const [i,o] of a.orders.entries()){
      const v=b.orders[i];
      assert.deepEqual([o.from,o.to,o.at,o.ready],[v.from,v.to,v.at,v.ready]);
      assert.equal(o.applicant!==v.applicant,i===id);
      assert.equal(v.cancelled,null);
    }
    const target=b.orders[id],wait=target.delivered-target.arrival;
    assert.equal(d.points(target),100-wait-5*Number(target.accepted)-18*Number(wait>d.due));
    results.add(Math.sign(target.delivered-a.orders[id].delivered));
  }
  assert.equal(results.size,3);
});
test("暴雨各策略下需求守恒，封路、预算与清场可核对",()=>{
  for(let seed=1;seed<=32;seed++)for(const action of ["aid","pause","notice","normal","limit"]){
    let s=storm.start();
    for(let i=0;i<8;i++){
      const before=structuredClone(s),zone=(i+seed)%3;
      const next=storm.advance(s,seed,action==="aid"&&s.budget<90?"normal":action,zone);
      assert.deepEqual(before,s);
      assert.equal(next.served+next.cancel+next.blocked+storm.waiting(next),next.demand);
      assert.ok(next.budget>=0&&next.late<=next.served);
      s=next;
    }
    assert.equal(storm.waiting(s),0);
    assert.equal(s.log.reduce((a,b)=>a+b.cancel,0),s.cancel);
    assert.ok(Number.isFinite(storm.score(s)));
    assert.throws(()=>storm.advance(s,seed,"aid",0));
  }
  assert.ok(storm.outlook(5,3).cap[1]<storm.outlook(5,0).cap[1]);
});
// 可选的真实浏览器验收。给出 PLAY_ARCADE=1 后使用本机 Playwright 和 Chrome。
if(process.env.PLAY_ARCADE==="1")test("六款游戏从大厅到结算及回退",async t=>{
  const {chromium}=require("playwright");
  const href=process.env.ARCADE_URL||require("node:url").pathToFileURL(require("node:path").resolve(__dirname,"../website/arcade/index.html")).href;
  const browser=await chromium.launch({channel:"chrome",headless:true});t.after(()=>browser.close());
  const errors=[];
  const p=await browser.newPage();
  p.on("pageerror",e=>errors.push(e.message));
  p.setDefaultTimeout(8000);
  const act=id=>p.locator('[data-action="'+id+'"]').first().click();
  const layout=async()=>assert.deepEqual(await p.evaluate(()=>({
    overflow:document.documentElement.scrollWidth>innerWidth+1,invalid:/NaN|undefined|Infinity/.test(document.body.innerText)
  })),{overflow:false,invalid:false});
  const enter=async id=>{
    await p.goto(href);
    await p.locator(".games").waitFor();assert.equal(await p.locator(".card").count(),6);
    await layout();await p.locator('a[href="#'+id+'"]').click();
    await p.locator("#head h1").waitFor();await layout();
  };
  for(const width of [320,390,768,1366]){
    await p.setViewportSize({width,height:860});
    await enter("customer");
    await act("priority");await act("back-0");
    for(let i=0;i<10;i++){await act("ordinary");await act("next")}
    await p.getByText("十天挑战完成").waitFor();await layout();await act("back-7");
    await enter("dispatch");await act("toggle-clock");
    for(let i=0;i<9;i++)await p.locator('[data-action^="pick-'+i%4+'-"]').first().click();
    await p.getByText("派单复盘").waitFor();await layout();
    const rivals=await p.locator("tbody tr").allTextContents();
    assert.equal(rivals.length,4);
    await act("edit-1");await p.locator('[data-action^=pick-]').first().click();
    assert.deepEqual((await p.locator("tbody tr").allTextContents()).slice(0,3),rivals.slice(0,3));
    await enter("rider");await act("accept");await act("pickup-1");await act("drop-1");
    await act("undo");await act("drop-1");await act("rest");await act("charge");await act("end");
    await p.getByText("这一班跑完了").waitFor();await layout();
    await enter("platform");await act("advance1");
    const first=await p.locator("tbody").textContent();
    await act("rewind");await act("advance1");assert.equal(await p.locator("tbody").textContent(),first);
    await act("advance5");await act("advanceEnd");
    await p.getByText(/30天经营总评/).waitFor();await layout();
    const last=await p.locator("tbody").textContent();
    await act("rewind");await act("advance1");assert.equal(await p.locator("tbody").textContent(),last);
    await enter("storm");await act("timer");await act("aid");await act("rewind");
    for(let i=0;i<8;i++)await act(["limit","aid","pause","notice"][i%4]);
    await p.getByText("晚高峰时间线").waitFor();await layout();
    await act("back-5");await act("normal");
    await p.goto(href);await p.locator('a[href*="game/index"]').click();
    await p.locator('[data-a=solo]').click();
    for(let i=0;i<5;i++){await p.locator('[data-a=no]').click();if(i<4)await p.locator('[data-a=next]').click()}
    await p.waitForSelector("dialog[open]");await layout();
    console.log("六款完成",width);
  }
  assert.deepEqual(errors,[]);
});
