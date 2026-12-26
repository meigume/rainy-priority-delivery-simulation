'use strict';

// 专送实验在离线生成的配对结果中切换条件。逐单模拟仍使用独立的实时引擎。
(() => {
  const id = key => document.getElementById(key);
  const text = (key,value) => { id(key).textContent=value; };
  const scenarios = {
    low:'平峰 · 无雨', low_rain:'平峰 · 大雨', dry:'高峰 · 无雨',
    wet:'高峰 · 大雨', rain:'大雨 · 高峰增需 30%',
    tail:'增需大雨 · 长尾备餐', cancel:'增需大雨 · 允许取消'
  };
  const methods = {
    self:['优先考虑新单','为新订单选择预计送达最早的方案。'],
    system:['兼顾全车队','对比候选方案带来的全车队预计总耗时增量。'],
    reroute:['允许重排旧单','兼顾全车队，允许在普通路线中交换相邻的取送顺序。']
  };
  const services = {
    insert:['共享插单','相对于该骑手排在队尾，预计至少快 1 分钟，旧单本次延迟不超过 2 分钟。'],
    exclusive:['独占专送','成交后骑手暂停接单，先完成旧任务，再单独取送这份餐。'],
    exclusive_ratio:['运力停售','空闲骑手少于 30% 时暂停专送。'],
    exclusive_ready:['排队停售','预计比该骑手空车直接送多等超过 5 分钟时暂停专送。'],
    exclusive_system:['总耗时停售','预计专送使全车队合计多等超过 15 分钟时暂停专送。']
  };
  const money = n => n==null ? '—' : n.toFixed(2)+' 元';
  const number = (n,digits=2) => n==null ? '—' : n.toFixed(digits);
  const signed = n => n==null ? '—' : Math.abs(n)<0.005 ? '0.00' : (n>0?'+':'−')+number(Math.abs(n));
  function change(n) {
    if (n==null) return '没有可配对样本';
    if (Math.abs(n)<0.005) return '几乎不变';
    return (n>0?'快 ':'慢 ')+number(Math.abs(n))+' 分钟';
  }
  function label(tag,content) {
    const element=document.createElement(tag);
    element.textContent=content;
    return element;
  }
  function totals(key,lines) {
    const list=id(key);
    list.replaceChildren();
    for (const [name,value] of lines) {
      list.append(label('dt',name),label('dd',value));
    }
  }

  // 一张图内只用一个比例尺，所有横条以普通配送为零点。
  function timeChart(r) {
    const groups=[['申请者',r.app],['未申请者',r.other],['全体订单',r.all],['成交者',r.buyer]];
    const extent=Math.max(0.01,...groups.map(([,v])=>Math.abs(v ?? 0)));
    text('sample',r.seeds+' 批配对实验');
    text('lab-story','申请者'+change(r.app)+'，未申请者'+change(r.other)+'。');
    const bars=id('bars');
    bars.replaceChildren();
    const axis=label('div','');
    axis.className='time-axis';
    axis.append(label('span','← 变慢'),label('span','0'),label('span','变快 →'));
    bars.append(axis);
    for (const [name,n] of groups) {
      const row=label('div','');
      row.className='time-row';
      const rail=label('div','');
      const bar=label('i','');
      if (n!=null) bar.style.width=(Math.abs(n)/extent*50)+'%';
      row.classList.add(n==null || Math.abs(n)<0.005 ? 'neutral' : n<0 ? 'slower':'faster');
      rail.append(bar);
      row.append(label('span',name),rail,label('b',signed(n)));
      bars.append(row);
    }
    text('interval',r.lo==null || r.hi==null ? '申请者的区间暂不可用。' :
      '申请者每单节省时间的 95% 重采样区间为 '+signed(r.lo)+' 至 '+signed(r.hi)+' 分钟。');
    text('pair-count','只比较两边都送达的同一笔订单。申请者包含未成交者。成交者均值可用批次为 '+
      r.buyer_batches+' / '+r.seeds+'。');
  }

  function volume(r) {
    const group=id('funnel');
    group.replaceChildren();
    for (const [name,n] of [['下单',r.orders],['申请',r.applicants],['成交',r.sold]]) {
      const item=label('div','');
      item.append(label('span',name+' / 单'),label('b',number(n,1)));
      group.append(item);
    }
    text('hit',r.hit==null ? '—' : number(r.hit*100,1)+'%');
    text('hit-count','两边都送达的成交订单共 '+Math.round(r.paired_sold*r.seeds)+' 单，其中 '+
      Math.round(r.hits*r.seeds)+' 单至少快 5 分钟。');
    document.querySelector('.meter div').style.width=((r.hit ?? 0)*100)+'%';
    text('longest',r.max_time==null ? '—' : number(r.max_time,1)+' 分钟');
    text('extreme',r.max_time>120 ?
      '本组出现超过两小时的配送。模拟允许积压，极端值反映模型压力，无法代表真实顾客的等待意愿。' :
      '这是当前规则所有批次中最慢一单的用时，不计取消订单。');
  }

  function cancellations(r) {
    const panel=document.querySelector('.lab-cancel');
    panel.hidden=r.scenario!=='cancel';
    if (panel.hidden) return;
    text('cancel-counts','超过派单承诺时间 20 分钟仍未送达时取消。普通配送平均每批取消 '+
      number(r.base_cancel,1)+' 单，当前规则取消 '+number(r.cancel,1)+' 单。');
    const pair=id('cancel-pair');
    pair.replaceChildren();
    for (const [penalty,n] of [[30,r.loss30],[120,r.loss120]]) {
      const item=label('div','');
      item.append(label('span','每笔取消折算 '+penalty+' 分钟'),label('b','全体每单节省 '+signed(n)+' 分钟'));
      pair.append(item);
    }
    text('cancel-note',(r.loss30*r.loss120<0 ? '两种折算给出了相反的方向。' : '')+
      '将取消订单按固定分钟数计入总耗时，除以全部订单数。负数表示折算后耗时更长。两种折算都只是假设。');
  }
  function accounts(r) {
    totals('effort',[
      ['行驶里程变化',signed(r.km)+' 千米'],
      ['等出餐时间变化',signed(r.wait)+' 分钟']
    ]);
    totals('ledger',[
      ['优先费',money(r.fees)],['退款',money(r.refunds)],['超时及取消赔付',money(r.comp)],
      ['骑手分成',money(r.share)],['收支结余',money(r.cash)],['扣除里程增量成本后',money(r.after_km)]
    ]);
  }
  function comparePolicies(rows,current) {
    const tbody=id('services');
    tbody.replaceChildren();
    for (const [key,[title]] of Object.entries(services)) {
      const r=rows.find(item=>item.policy===key);
      const row=tbody.insertRow();
      const head=label('th','');
      head.scope='row';
      const link=label('button',title);
      link.type='button';
      link.value=key;
      link.setAttribute('aria-pressed',key===current.policy);
      link.onclick=()=>{
        id('service').value=key;
        render();
        id('services').querySelector('[aria-pressed="true"]').focus({preventScroll:true});
      };
      if (key===current.policy) row.className='chosen';
      head.append(link);
      row.append(head);
      for (const n of [r.app,r.other,r.all]) {
        const cell=row.insertCell();
        cell.textContent=signed(n);
        if (Math.abs(n)>=0.005) cell.className=n>0?'faster':'slower';
      }
      row.insertCell().textContent=number(r.sold,1);
    }
  }
  function compareFleet(rows,current) {
    const chart=id('fleet-chart');
    chart.replaceChildren();
    const limit=Math.max(0.01,...rows.map(r=>Math.abs(r.app ?? 0)));
    for (const r of rows.sort((a,b)=>a.riders-b.riders)) {
      const button=label('button','');
      button.type='button';
      button.setAttribute('aria-pressed',r.riders===current.riders);
      button.setAttribute('aria-label',r.riders+' 人，申请者'+change(r.app));
      button.onclick=()=>{
        id('fleet').value=String(r.riders);
        render();
        chart.querySelector('[aria-pressed="true"]').focus({preventScroll:true});
      };
      const bar=label('span','');
      const mark=label('i','');
      mark.style.height=(Math.abs(r.app ?? 0)/limit*50)+'%';
      if (r.app<0) mark.className='slower';
      bar.append(mark);
      button.append(label('b',signed(r.app)),bar,label('em',r.riders+' 人'));
      chart.append(button);
    }
  }
  function render() {
    const scenario=id('scenario').value, method=id('dispatch').value;
    const rows=window.FRONTIER.filter(r=>r.scenario===scenario && r.dispatch===method);
    const byService=rows.filter(r=>r.riders===+id('fleet').value);
    const selected=byService.find(r=>r.policy===id('service').value);
    if (!selected || byService.length!==Object.keys(services).length) {
      throw new Error('缺少对应的实验记录。');
    }
    text('lab-rule',methods[method][1]+services[selected.policy][1]+
      (['tail','cancel'].includes(scenario) ? '本组为高峰大雨，需求增加 30%。' : ''));
    timeChart(selected);
    volume(selected);
    cancellations(selected);
    accounts(selected);
    comparePolicies(byService,selected);
    compareFleet(rows.filter(r=>r.policy===selected.policy),selected);
  }
  function reset() {
    id('scenario').value='rain';
    id('fleet').value='24';
    id('dispatch').value='system';
    id('service').value='exclusive';
    render();
  }
  function init() {
    if (!Array.isArray(window.FRONTIER) || !window.FRONTIER.length) throw new Error('找不到 data.js 中的配对结果。');
    const sizes=[...new Set(window.FRONTIER.map(r=>r.riders))].sort((a,b)=>a-b);
    const choices={
      scenario:scenarios,
      fleet:Object.fromEntries(sizes.map(n=>[n,n+' 人'])),
      dispatch:methods,
      service:services
    };
    for (const [key,items] of Object.entries(choices)) {
      const select=id(key);
      for (const [value,name] of Object.entries(items)) select.add(new Option(Array.isArray(name)?name[0]:name,value));
      select.onchange=render;
    }
    id('lab-reset').onclick=reset;
    reset();
    id('lab-body').hidden=false;
  }
  const title=document.title;
  function switchView() {
    const dedicated=location.hash==='#dedicated';
    id('dedicated-panel').hidden=!dedicated;
    id('simulation-panel').hidden=dedicated;
    document.title=dedicated ? '专送实验室 · 雨天外卖实验室' : title;
    for (const link of document.querySelectorAll('.view-switch a')) {
      if ((link.hash==='#dedicated')===dedicated) link.setAttribute('aria-current','page');
      else link.removeAttribute('aria-current');
    }
    window.dispatchEvent(new Event('experiment-change'));
    if (dedicated && id('lab-body').hidden && id('lab-error').hidden) {
      try { init(); }
      catch (err) {
        id('lab-error').hidden=false;
        id('lab-reset').disabled=true;
        text('lab-error','专送实验无法载入。'+err.message);
      }
    }
  }
  window.addEventListener('hashchange',switchView);
  switchView();
})();
