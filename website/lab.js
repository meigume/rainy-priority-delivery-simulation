'use strict';

// 专送实验在离线生成的配对结果中切换条件。逐单模拟仍使用独立的实时引擎。
(() => {
  const id = key => document.getElementById(key);
  const text = (key,value) => { id(key).textContent=value; };
  const t = (zh,en) => window.I18n.t(zh,en);
  function choices() {
    const sizes=[...new Set(window.FRONTIER.map(r=>r.riders))].sort((a,b)=>a-b);
    return {
      scenario:{
        low:t('平峰 · 无雨','Off-peak · Dry'),
        low_rain:t('平峰 · 大雨','Off-peak · Heavy rain'),
        dry:t('高峰 · 无雨','Peak · Dry'),
        wet:t('高峰 · 大雨','Peak · Heavy rain'),
        rain:t('大雨 · 高峰增需 30%','Heavy rain · +30% peak demand'),
        tail:t('增需大雨 · 长尾备餐','Heavy rain · Long-tailed prep'),
        cancel:t('增需大雨 · 允许取消','Heavy rain · Cancellations')
      },
      fleet:Object.fromEntries(sizes.map(n=>[n,t(n+' 人',n+' couriers')])),
      dispatch:{
        self:[t('优先考虑新单','Fastest new order'),t('为新订单选择预计送达最早的方案。','Choose the earliest predicted delivery for the new order.')],
        system:[t('兼顾全车队','Fleet-wide time'),t('对比候选方案带来的全车队预计总耗时增量。','Choose the route that adds the least time across all orders.')],
        reroute:[t('允许重排旧单','Local reordering'),t('兼顾全车队，允许在普通路线中交换相邻的取送顺序。','Consider total fleet time and try swapping adjacent stops on shared routes.')]
      },
      service:{
        insert:[t('共享插单','Shared priority'),t('相对于该骑手排在队尾，预计至少快 1 分钟，旧单本次延迟不超过 2 分钟。','Move the order up if it is expected to save at least 1 minute over going last on that route and delay no existing order by more than 2 minutes.')],
        exclusive:[t('独占专送','Dedicated'),t('成交后骑手暂停接单，先完成旧任务，再单独取送这份餐。','The courier stops taking new jobs, finishes existing ones and delivers this meal alone.')],
        exclusive_ratio:[t('运力停售','Idle fleet rule'),t('空闲骑手少于 30% 时暂停专送。','Pause dedicated delivery when fewer than 30% of couriers are idle.')],
        exclusive_ready:[t('排队停售','Queue rule'),t('预计比该骑手空车直接送多等超过 5 分钟时暂停专送。','Pause dedicated delivery if the courier’s existing jobs would add over 5 minutes to the delivery time.')],
        exclusive_system:[t('总耗时停售','Total time rule'),t('预计专送使全车队合计多等超过 15 分钟时暂停专送。','Pause dedicated delivery if it adds over 15 minutes of predicted waiting across the fleet.')]
      }
    };
  }
  let options;
  const money = n => n==null ? '—' : t(n.toFixed(2)+' 元','¥'+n.toFixed(2));
  const number = (n,digits=2) => n==null ? '—' : n.toFixed(digits);
  const signed = n => n==null ? '—' : Math.abs(n)<0.005 ? '0.00' : (n>0?'+':'−')+number(Math.abs(n));
  function change(n) {
    if (n==null) return t('没有可配对样本','no matched orders');
    if (Math.abs(n)<0.005) return t('几乎不变','nearly unchanged');
    const value=number(Math.abs(n));
    return t((n>0?'快 ':'慢 ')+value+' 分钟',value+' min '+(n>0?'earlier':'later'));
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
    const groups=[[t('申请者','Requesters'),r.app],[t('未申请者','Others'),r.other],
      [t('全体订单','All orders'),r.all],[t('成交者','Buyers'),r.buyer]];
    const extent=Math.max(0.01,...groups.map(([,v])=>Math.abs(v ?? 0)));
    text('sample',t(r.seeds+' 批配对实验',r.seeds+' paired batches'));
    text('lab-story',t('申请者'+change(r.app)+'，未申请者'+change(r.other)+'。',
      'Priority requests · '+change(r.app)+' / Other orders · '+change(r.other)));
    const bars=id('bars');
    bars.replaceChildren();
    const axis=label('div','');
    axis.className='time-axis';
    axis.append(label('span',t('← 变慢','← Later')),label('span','0'),label('span',t('变快 →','Earlier →')));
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
    text('interval',r.lo==null || r.hi==null ? t('申请者的区间暂不可用。','No interval is available for requesters.') :
      t('申请者每单节省时间的 95% 重采样区间为 '+signed(r.lo)+' 至 '+signed(r.hi)+' 分钟。',
        'The 95% bootstrap interval for minutes saved per request is '+signed(r.lo)+' to '+signed(r.hi)+'.'));
    text('pair-count',t('只比较两边都送达的同一笔订单。申请者包含未成交者。成交者均值可用批次为 '+
      r.buyer_batches+' / '+r.seeds+'。','Only orders delivered in both runs count. Requesters include those who did not get priority. The buyer average uses '+r.buyer_batches+' of '+r.seeds+' batches.'));
  }

  function volume(r) {
    const group=id('funnel');
    group.replaceChildren();
    for (const [name,n] of [[t('下单 / 单','Orders'),r.orders],[t('申请 / 单','Requests'),r.applicants],[t('成交 / 单','Sales'),r.sold]]) {
      const item=label('div','');
      item.append(label('span',name),label('b',number(n,1)));
      group.append(item);
    }
    text('hit',r.hit==null ? '—' : number(r.hit*100,1)+'%');
    const paired=Math.round(r.paired_sold*r.seeds), hits=Math.round(r.hits*r.seeds);
    text('hit-count',t('两边都送达的成交订单共 '+paired+' 单，其中 '+hits+' 单至少快 5 分钟。',
      hits+' of '+paired+' purchases delivered in both runs arrived at least 5 minutes earlier.'));
    document.querySelector('.meter div').style.width=((r.hit ?? 0)*100)+'%';
    text('longest',r.max_time==null ? '—' : number(r.max_time,1)+t(' 分钟',' min'));
    text('extreme',r.max_time>120 ?
      t('本组出现超过两小时的配送。模拟允许积压，极端值反映模型压力，无法代表真实顾客的等待意愿。',
        'At least one delivery took over two hours. Simulated backlogs can grow well beyond how long real customers might wait.') :
      t('这是当前规则所有批次中最慢一单的用时，不计取消订单。','The slowest completed delivery across all batches under this rule. Canceled orders are excluded.'));
  }

  function cancellations(r) {
    const panel=document.querySelector('.lab-cancel');
    panel.hidden=r.scenario!=='cancel';
    if (panel.hidden) {
      for (const key of ['cancel-counts','cancel-pair','cancel-note']) text(key,'');
      return;
    }
    text('cancel-counts',t('超过派单承诺时间 20 分钟仍未送达时取消。普通配送平均每批取消 '+
      number(r.base_cancel,1)+' 单，当前规则取消 '+number(r.cancel,1)+' 单。',
      'Orders are canceled 20 minutes after the delivery time promised at dispatch. Average cancellations per batch are '+
      number(r.base_cancel,1)+' with standard delivery and '+number(r.cancel,1)+' under this rule.'));
    const pair=id('cancel-pair');
    pair.replaceChildren();
    for (const [penalty,n] of [[30,r.loss30],[120,r.loss120]]) {
      const item=label('div','');
      item.append(label('span',t('每笔取消折算 '+penalty+' 分钟',penalty+' min per cancellation')),
        label('b',t('全体每单节省 '+signed(n)+' 分钟',signed(n)+' min saved per order')));
      pair.append(item);
    }
    text('cancel-note',(r.loss30*r.loss120<0 ? t('两种折算给出了相反的方向。','The result changes sign between the two assumptions. ') : '')+
      t('将取消订单按固定分钟数计入总耗时，除以全部订单数。负数表示折算后耗时更长。两种折算都只是假设。',
        'Each canceled order counts as a fixed number of minutes in the average across all orders. Negative savings mean longer waits. Both penalties are hypothetical.'));
  }
  function accounts(r) {
    totals('effort',[
      [t('行驶里程变化','Change in distance'),signed(r.km)+t(' 千米',' km')],
      [t('等出餐时间变化','Change in wait for food'),signed(r.wait)+t(' 分钟',' min')]
    ]);
    totals('ledger',[
      [t('优先费','Priority fees'),money(r.fees)],[t('退款','Refunds'),money(r.refunds)],
      [t('超时及取消赔付','Late or canceled order payouts'),money(r.comp)],
      [t('骑手分成','Courier share'),money(r.share)],[t('收支结余','Cash balance'),money(r.cash)],
      [t('扣除里程增量成本后','After mileage adjustment'),money(r.after_km)]
    ]);
  }
  function comparePolicies(rows,current) {
    const tbody=id('services');
    tbody.replaceChildren();
    for (const [key,[title]] of Object.entries(options.service)) {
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
      button.setAttribute('aria-label',t(r.riders+' 人，申请者'+change(r.app),r.riders+' couriers, requesters '+change(r.app)));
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
      button.append(label('b',signed(r.app)),bar,label('em',t(r.riders+' 人',String(r.riders))));
      chart.append(button);
    }
  }
  function render() {
    const scenario=id('scenario').value, method=id('dispatch').value;
    const rows=window.FRONTIER.filter(r=>r.scenario===scenario && r.dispatch===method);
    const byService=rows.filter(r=>r.riders===+id('fleet').value);
    const selected=byService.find(r=>r.policy===id('service').value);
    if (!selected || !Object.keys(options.service).every(key=>byService.some(r=>r.policy===key))) {
      return showError('缺少对应的实验记录。','No matching experiment records were found.');
    }
    const rule=[options.dispatch[method][1],options.service[selected.policy][1]];
    if (['tail','cancel'].includes(scenario)) rule.push(t('本组为高峰大雨，需求增加 30%。','This scenario combines heavy rain with a 30% increase in peak demand.'));
    text('lab-rule',rule.join(t('',' ')));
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
  let errorMessage;
  function showError(zh,en) {
    errorMessage=()=>t('专送实验无法载入。'+zh,'Could not load the dedicated delivery experiment. '+en);
    id('lab-error').hidden=false;
    id('lab-body').hidden=true;
    id('lab-reset').disabled=true;
    text('lab-error',errorMessage());
  }
  function init() {
    if (!Array.isArray(window.FRONTIER) || !window.FRONTIER.length) {
      return showError('找不到 data.js 中的配对结果。','No paired results were found in data.js.');
    }
    options=choices();
    for (const [key,items] of Object.entries(options)) {
      const select=id(key);
      for (const [value,name] of Object.entries(items)) select.add(new Option(Array.isArray(name)?name[0]:name,value));
      select.onchange=render;
    }
    id('lab-reset').onclick=reset;
    id('lab-body').hidden=false;
    reset();
  }
  function updateTitle() {
    document.title=location.hash==='#dedicated' ?
      t('专送实验室 · 雨天外卖实验室','Dedicated delivery · Rainy Delivery Lab') :
      t('多花 5 元，外卖会更快吗？ · 雨天外卖实验室','Does paying extra get food delivered faster? · Rainy Delivery Lab');
  }
  // 只更新文案，保留当前实验条件和逐单模拟播放状态。
  window.addEventListener('languagechange-app',()=>{
    updateTitle();
    if (errorMessage) return text('lab-error',errorMessage());
    if (!options) return;
    options=choices();
    for (const [key,items] of Object.entries(options)) {
      for (const option of id(key).options) {
        const name=items[option.value];
        option.textContent=Array.isArray(name)?name[0]:name;
      }
    }
    render();
  });
  function switchView() {
    const dedicated=location.hash==='#dedicated';
    id('dedicated-panel').hidden=!dedicated;
    id('simulation-panel').hidden=dedicated;
    updateTitle();
    for (const link of document.querySelectorAll('.view-switch a')) {
      if ((link.hash==='#dedicated')===dedicated) link.setAttribute('aria-current','page');
      else link.removeAttribute('aria-current');
    }
    window.dispatchEvent(new Event('experiment-change'));
    if (dedicated && id('lab-body').hidden && id('lab-error').hidden) {
      try { init(); }
      catch (err) {
        showError(err.message,err.message);
      }
    }
  }
  window.addEventListener('hashchange',switchView);
  switchView();
})();
