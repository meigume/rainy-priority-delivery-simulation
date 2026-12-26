'use strict';

(() => {
  const byId = id => document.getElementById(id);
  const tr = (zh,en) => window.I18n.t(zh,en);
  const form = byId('settings');
  const seed = byId('seed');
  const timeline = byId('timeline');
  const track = byId('track');
  const policy = byId('policy');
  const rules = {
    priority: ['新申请预计快至少 1 分钟。','Approval requires at least 1 min of expected savings.'],
    protect: ['新申请预计快至少 1 分钟，保护范围包括旧申请者。','At least 1 min of expected savings. Earlier requests are protected too.'],
    quota: ['预计快至少 1 分钟，每名骑手同时只接一笔优先单。','At least 1 min of expected savings. One active priority order per courier.'],
    dynamic: ['至少有一名空闲骑手，新单预计快至少 3 分钟。','Requires an idle courier and at least 3 min of expected savings.'],
    refund: ['预计快至少 1 分钟。若比 A 中同单快不到 1 分钟，或任一边取消，优先费全退。','At least 1 min of expected savings. Full refund if B saves less than 1 min over A or either order is canceled.']
  };
  const fields = [
    ['riders','在线骑手','Couriers',2,24,8,'人'],
    ['orders','90 分钟订单量','Orders in 90 min',10,120,60,'单'],
    ['share','申请比例','Request rate',0,100,30,'%'],
    ['price','优先费用','Priority fee',0,30,5,'元'],
    ['capacity','每人载餐上限','Meals per courier',1,4,3,'单'],
    ['patience','取餐前耐心','Pickup wait limit',0,22,10,'分钟'],
    ['budget','旧单保护上限','Delay limit',0,10,2,'分钟']
  ];
  for (const [key,,,min,max,value] of fields) {
    const row = document.createElement('div');
    row.innerHTML = '<label class="line" for="' + key + '"><span id="label-' + key + '"></span>' +
      '<output id="out-' + key + '" for="' + key + '"></output></label>' +
      '<input type="range" id="' + key + '" min="' + min + '" max="' + max + '" value="' + value + '">';
    byId(key==='budget'?'budget-control':'ranges').append(row);
  }
  function configuration() {
    const config = {seed: +seed.value, rain: +form.elements.rain.value, policy: policy.value,
      longTail: byId('longTail').checked, refuse: byId('refuse').checked};
    for (const [key,zh,en,,,,unit] of fields) {
      let value = +byId(key).value;
      // 耐心的第一档为关闭，其余为 15、20、…、120 分钟。
      if (key === 'patience' && value) value = 10 + 5 * value;
      const label = key === 'patience' && !value ? tr('关闭','Off') :
        key === 'price' ? tr(value+' 元','¥'+value) : key === 'share' ? value+'%' :
        tr(value+' '+unit, value+(unit==='分钟' ? ' min' : ''));
      byId('label-' + key).textContent = tr(zh,en);
      byId('out-' + key).textContent = label;
      byId(key).setAttribute('aria-valuetext',label);
      config[key] = value;
    }
    return config;
  }
  function validateSeed() {
    seed.setCustomValidity('');
    if (!seed.validity.valid) seed.setCustomValidity(tr('请输入 0 至 4294967295 之间的整数。',
      'Enter a whole number from 0 to 4294967295.'));
  }

  // 地图装饰使用固定几何图形。骑手、餐点和轨迹只读取当次运行记录。
  const width = 616, height = 460, X = x => 26 + 47*x, Y = y => 25 + 41*y;
  const grid = document.createElement('canvas');
  grid.width = width*2;
  grid.height = height*2;
  const g = grid.getContext('2d');
  g.scale(2,2);
  g.fillStyle = '#0c252f';
  g.fillRect(0,0,width,height);
  for (let x = -1; x <= 12; x++) {
    for (let y = -1; y <= 10; y++) {
      const left = X(x)+4, top = Y(y)+4, n = (3*x*x + y*y*7 + 2*x*y + 20) % 13;
      const park = n === 2 || n === 8;
      g.fillStyle = park ? '#16423d' : '#1b3943';
      g.beginPath();
      g.roundRect(left,top,39,33,4);
      g.fill();
      for (let k=0;k<4;k++) {
        g.fillStyle = park ? '#23574d' : (n%3 ? '#22444f' : '#284650');
        const a = left+3+k%2*18, b = top+3+Math.floor(k/2)*15;
        if (park) {
          g.beginPath();
          g.arc(a+7,b+6,4+(n+k)%3,0,2*Math.PI);
          g.fill();
        } else {
          g.fillRect(a,b,15-(n+k)%4,12-(n+k)%5);
        }
      }
    }
  }
  g.strokeStyle='#39515a';
  g.setLineDash([5,6]);
  g.beginPath();
  for (const x of [3,9]) { g.moveTo(X(x),0); g.lineTo(X(x),height); }
  for (const y of [2,7]) { g.moveTo(0,Y(y)); g.lineTo(width,Y(y)); }
  g.stroke();

  const maps = ['A','B'].map((key,i) => {
    const canvas = byId('map'+key);
    const ctx = canvas.getContext('2d');
    canvas.width = width*2;
    canvas.height = height*2;
    ctx.scale(2,2);
    ctx.lineJoin = ctx.lineCap = 'round';
    return {ctx, key, color:i ? '#ff9a60' : '#61e5bd'};
  });
  const happened = (event,time) => event != null && event <= time;
  const box = (ctx,x,y,r) => ctx.rect(x-r,y-r,2*r,2*r);
  const dot = (ctx,x,y,r) => ctx.arc(x,y,r,0,2*Math.PI);
  function marker(ctx,shape,x,y,r,fill,stroke,line=2) {
    ctx.beginPath();
    shape(ctx,x,y,r);
    ctx.fillStyle = fill;
    ctx.fill();
    ctx.lineWidth = line;
    ctx.strokeStyle = stroke;
    ctx.stroke();
  }
  function rider(ctx,path,t,focus,color,scale) {
    if (!path.length) return;
    const start = t-6;
    let x = X(path[0][1]), y = Y(path[0][2]);
    ctx.beginPath();
    ctx.moveTo(x,y);
    for (let i=1;i<path.length;i++) {
      const [time,a,b] = path[i], [before,c,d] = path[i-1];
      if (before>t) break;
      const alpha = time===before ? 1 : Math.min(1,(t-before)/(time-before));
      x = X(c+(a-c)*alpha);
      y = Y(d+(b-d)*alpha);
      if (time<=start) ctx.moveTo(x,y);
      else {
        if (before<start) {
          const f = (start-before)/(time-before);
          ctx.moveTo(X(c+(a-c)*f),Y(d+(b-d)*f));
        }
        ctx.lineTo(x,y);
      }
    }
    ctx.strokeStyle = focus ? '#ffdc66' : color;
    ctx.lineWidth = (focus ? 5 : 3)*scale;
    ctx.stroke();
    if (focus) marker(ctx,dot,x,y,13*scale,'#ffdc6644','#ffdc66',2*scale);
    marker(ctx,dot,x,y,8*scale,color,'#0a2630',2*scale);
    marker(ctx,dot,x,y,2.5*scale,'#0a2630','#0a2630',1);
  }
  function draw(map,world,t,id,rain) {
    const {ctx,key,color} = map;
    const scale = Math.min(1.8,Math.max(1,420/ctx.canvas.clientWidth));
    ctx.drawImage(grid,0,0,width,height);
    if (rain>0) {
      ctx.strokeStyle = '#b5e6ff48';
      ctx.lineWidth = 1.2;
      ctx.beginPath();
      for (let i=0;i<rain*48;i++) {
        const x = (i*151+width-(t*37)%width)%width, y = (i*79+t*166)%height;
        ctx.moveTo(x,y);
        ctx.lineTo(x-2,y+6+rain);
      }
      ctx.stroke();
    }
    let finished=0, active=0, current=null;
    for (const o of world.orders) {
      if (o.arrival>t || happened(o.cancelled,t)) continue;
      if (happened(o.delivered,t)) { finished++; continue; }
      active++;
      const picked = happened(o.pickup,t);
      const [a,b] = picked ? o.to : o.from;
      marker(ctx,picked ? dot : box,X(a),Y(b),4.7*scale,'#153440','#d2e4e7',2*scale);
      if (o.id===id) current = o;
    }
    if (current) {
      const [a,b] = happened(current.pickup,t) ? current.to : current.from;
      marker(ctx,dot,X(a),Y(b),12*scale,'#fed25625','#ffdc66',2.5*scale);
    }
    const assigned = current && happened(current.assigned,t);
    for (const r of world.riders) {
      if (!assigned || current.rider!==r.id) rider(ctx,r.path,t,false,color,scale);
    }
    if (assigned) rider(ctx,world.riders[current.rider].path,t,true,color,scale);
    byId('live'+key).textContent = tr('已送达 '+finished+' · 处理中 '+active, finished+' done · '+active+' active');
    const o = world.orders[id];
    const state = o.arrival>t ? tr('尚未下单','Not placed') : happened(o.cancelled,t) ? tr('已取消','Canceled') :
      happened(o.delivered,t) ? tr('已送达','Delivered') : happened(o.pickup,t) ? tr('配送中','En route') :
      assigned ? tr('等待取餐','Awaiting pickup') : tr('待派单','Unassigned');
    const duration = (o.delivered ?? o.cancelled)-o.arrival;
    const final = o.delivered!=null ? tr('最终用时 '+duration+' 分钟',duration+' min total') :
      tr('共等 '+duration+' 分钟后取消','Canceled after '+duration+' min');
    byId('track'+key).textContent = state + ' · ' + final;
  }
  function clock(t) {
    const s = Math.round(t*60);
    return Math.floor(s/60)+':'+String(s%60).padStart(2,'0');
  }
  let worlds, config, end, time=0, playing=false, frame, previous;
  function seek(t) {
    time = Math.min(end, Math.max(0,t));
    timeline.value = time;
    const elapsed = Math.round(time*60);
    timeline.setAttribute('aria-valuetext',tr(Math.floor(elapsed/60)+' 分 '+elapsed%60+' 秒',
      Math.floor(elapsed/60)+' min '+elapsed%60+' sec'));
    byId('now').textContent = clock(time);
    maps.forEach((map,i) => draw(map,worlds[i],time,+track.value,config.rain));
  }
  function trackResult() {
    const [a,b] = worlds.map(w=>w.orders[+track.value]);
    let result = b.accepted ? tr('B 获准时预计快 '+b.gain+' 分钟。','B expected to save '+b.gain+' min at approval. ') :
      b.applicant ? tr('B 未获优先安排。','Priority declined in B. ') : tr('这是一笔普通订单。','No priority requested. ');
    if (a.delivered==null || b.delivered==null) result += tr('存在取消，无法比较实际送达时间。',
      'A cancellation prevents a delivery time comparison.');
    else {
      const delta = b.delivered-a.delivered;
      result += delta===0 ? tr('两边最终同时送达。','Both orders arrived together.') :
        tr('最终 B 比 A '+(delta>0?'慢 ':'快 ')+Math.abs(delta)+' 分钟。',
          'B arrived '+Math.abs(delta)+' min '+(delta>0?'later':'earlier')+' than A.');
    }
    byId('track-result').textContent = result;
  }
  function animate(now) {
    seek(time + Math.min(0.25,(now-previous)/1000) * +byId('speed').value);
    previous = now;
    if (time >= end) play(false);
    else frame = requestAnimationFrame(animate);
  }
  function play(run) {
    cancelAnimationFrame(frame);
    playing = run;
    if (run) {
      if (time>=end) seek(0);
      previous = performance.now();
      frame = requestAnimationFrame(animate);
    }
    byId('play-icon').setAttribute('d',run ? 'M5 4h5v16H5zM14 4h5v16h-5z' : 'M7 4v16l13-8z');
    playLabel();
  }
  function playLabel() {
    byId('play').title = playing ? tr('暂停','Pause') : tr('播放','Play');
    byId('play').setAttribute('aria-label',byId('play').title);
  }

  function groupMean(orders,applicant) {
    const group = orders.filter(o => o.delivered!=null && o.applicant===applicant);
    return group.length ? group.reduce((s,o)=>s+o.delivered-o.arrival,0)/group.length : null;
  }
  function compare(a,b) {
    const stats = [a.stats,b.stats];
    const applicants = b.orders.filter(o => o.applicant).length;
    byId('batch').textContent = tr('共 '+config.orders+' 单，申请 '+applicants+' 单，获准 '+b.stats.accepted+' 单',
      config.orders+' orders · '+applicants+' requested priority · '+b.stats.accepted+' approved');
    const diff = a.stats.mean==null || b.stats.mean==null ? null : b.stats.mean-a.stats.mean;
    const gap = Math.abs(diff).toFixed(2);
    const summary = Math.abs(diff)<0.005 ?
      tr('这批已送达订单中，两组平均耗时基本相同。','Completed orders took about the same time on average. ') :
      tr('这批已送达订单中，B 组平均每单比 A 组'+(diff>0?'慢 ':'快 ')+gap+' 分钟。',
        'For completed orders, B was '+gap+' min '+(diff>0?'slower':'faster')+' than A on average. ');
    byId('takeaway').textContent = diff==null ?
      tr('有一组没有送达订单，无法比较平均耗时。','At least one group had no deliveries. Average times cannot be compared.') :
      summary + (a.stats.cancelled || b.stats.cancelled ?
        tr('有订单取消，请同时比较送达数与取消率。','Some orders were canceled. Check delivery counts and cancellation rates too.') :
        tr('两组都完成了全部订单。','Both groups delivered every order.'));
    const rows = byId('rows');
    rows.replaceChildren();
    function metric(label,values,decimals=2) {
      const [l,r] = values;
      const delta = l==null || r==null ? null : r-l;
      const row = rows.insertRow();
      const name = document.createElement('th');
      name.scope = 'row';
      name.textContent = label;
      row.append(name);
      [l,r,delta].forEach((v,i) => {
        const value = v==null ? '—' : (Math.abs(v) < 0.5*10**(-decimals) ? 0 : v).toFixed(decimals);
        row.insertCell().textContent = (i===2 && +value>0 ? '+' : '') + value;
      });
    }
    metric(tr('送达数（单）','Delivered'),stats.map(s=>s.delivered),0);
    metric(tr('取消率（%）','Canceled (%)'),stats.map(s=>100*s.cancelled/config.orders));
    metric(tr('平均耗时（分钟）','Mean time (min)'),stats.map(s=>s.mean));
    metric(tr('申请者平均（分钟）','Requested priority · mean (min)'),worlds.map(w=>groupMean(w.orders,true)));
    metric(tr('未申请者平均（分钟）','No request · mean (min)'),worlds.map(w=>groupMean(w.orders,false)));
    metric(tr('P95 耗时（分钟）','P95 time (min)'),stats.map(s=>s.p95));
    metric(tr('总里程（千米）','Distance (km)'),stats.map(s=>s.km));
    metric(tr('累计工作（分钟）','Work time (min)'),stats.map(s=>s.active));
    metric(tr('优先费（元）','Priority fees (¥)'),stats.map(s=>s.fees));
    metric(tr('退款（元）','Refunds (¥)'),stats.map(s=>s.refunds));
    metric(tr('实收（元）','Net fees (¥)'),stats.map(s=>s.net));
  }

  function renderLabels() {
    const label = policy.querySelector('option[value="'+config.policy+'"]').textContent;
    const rain = form.querySelector('input[name=rain][value="'+config.rain+'"] + span').textContent;
    const group = config.policy==='protect' ? tr('所有旧单','all existing orders') :
      tr('普通旧单','existing standard orders');
    byId('rule').textContent = tr(...rules[config.policy]) +
      tr(group+'本次预计最多延迟 '+config.budget+' 分钟。',
        ' Extra delay per insertion is capped at '+config.budget+' min for '+group+' (estimated).');
    byId('changed').textContent = config.budget!==2 || config.longTail || config.refuse ? tr('已调整','Edited') : '';
    byId('params').textContent = rain + tr(' · '+config.riders+' 人 · '+config.orders+' 单 · 调整 ↓',
      ' · '+config.riders+' couriers · '+config.orders+' orders · Edit ↓');
    byId('mode').textContent = label;
    byId('modeB').textContent = 'B '+label;
    byId('headline').textContent = config.price ? tr('多花 '+config.price+' 元','If I pay ¥'+config.price+' extra') :
      tr('免费申请优先','If priority is free');
    for (const o of worlds[1].orders) {
      const kind = o.accepted ? tr('获准','Approved') : o.applicant ? tr('未获准','Declined') : tr('普通','Standard');
      track.options[o.id].textContent = '#'+String(o.id+1).padStart(3,'0')+' · '+kind;
    }
    compare(...worlds);
    trackResult();
  }
  function refresh() {
    validateSeed();
    if (!form.reportValidity()) return;
    const old = config;
    const next = configuration();
    const sameBatch = old && old.seed===next.seed && old.orders===next.orders;
    const previousOrder = +track.value;
    play(false);
    const baseline = Delivery.simulate({...next,policy:'normal'});
    const alternative = Delivery.simulate(next,baseline);
    worlds = [baseline,alternative];
    config = next;
    end = Math.max(baseline.end,alternative.end);
    timeline.max = Math.ceil(end*100)/100;
    byId('end').textContent = clock(end);
    track.replaceChildren();
    for (const o of alternative.orders) track.add(new Option('',o.id));
    const first = alternative.orders.find(o=>o.accepted) || alternative.orders[Math.floor(next.orders/3)];
    track.value = sameBatch ? previousOrder : first.id;
    renderLabels();
    seek(sameBatch ? time : Math.min(first.arrival+3,end));
    byId('error').hidden = true;
  }
  form.addEventListener('submit',event => { event.preventDefault(); refresh(); });
  form.addEventListener('input',event => {
    if (event.target===seed) validateSeed();
    else refresh();
  });
  seed.addEventListener('change',refresh);
  form.addEventListener('reset',() => requestAnimationFrame(() => { config=null; refresh(); }));
  byId('shuffle').onclick = () => {
    seed.value = ((config?.seed ?? 42)+1)>>>0;
    refresh();
  };
  track.onchange = () => { play(false); trackResult(); seek(worlds[1].orders[+track.value].arrival+1); };
  byId('jump').onclick = () => { play(false); seek(worlds[1].orders[+track.value].arrival); };
  timeline.oninput = () => { play(false); seek(+timeline.value); };
  byId('play').onclick = () => play(!playing);
  byId('restart').onclick = () => { play(false); seek(0); };
  window.addEventListener('resize',() => { if (worlds && !byId('simulation-panel').hidden) seek(time); });
  window.addEventListener('experiment-change',() => {
    if (byId('simulation-panel').hidden) play(false);
    else if (worlds) seek(time);
  });
  function errorText() {
    byId('error').textContent = tr('模拟未能完成，请检查参数和本地脚本。',
      'Simulation failed. Check the settings and make sure all scripts loaded.');
  }
  window.addEventListener('error',() => {
    if (byId('simulation-panel').hidden) return;
    play(false);
    byId('error').hidden = false;
    errorText();
  });
  window.addEventListener('languagechange-app',() => {
    // 仅更新现有控件与结果的文字，保留选单、时间和动画状态。
    validateSeed();
    configuration();
    playLabel();
    if (!byId('error').hidden) errorText();
    if (worlds) {
      renderLabels();
      seek(time);
    }
  });
  refresh();
})();
