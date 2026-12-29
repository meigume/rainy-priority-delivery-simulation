(() => {
  const clamp = (n, low, high) => Math.max(low, Math.min(high, n));
  const zones = [
    { name: '老街', x: 2, y: 3, color: '#ffb45e' },
    { name: '河湾', x: 6, y: 2, color: '#65d6c2' },
    { name: '学城', x: 10, y: 4, color: '#9cb4ff' },
    { name: '新站', x: 5, y: 8, color: '#f28c9c' },
    { name: '夜市', x: 9, y: 8, color: '#d7a4ff' }
  ];
  const shops = ['巷口面馆', '青柠饭铺', '小满饺子', '夜市炒饭', '河湾咖啡', '学城便当'];

  window.Arcade = window.Arcade || {};
  window.Arcade.rider = ({ root, seed, city, button, stats, rng, again }) => {
    let source = rng(seed);
    let drawCount = 0;
    let state;
    let history = [];
    let disposed = false;
    const draw = () => { drawCount++; return source(); };
    const distance = (a, b) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y);
    function freshState() {
      return {
        minute: 0, cash: 0, kilometers: 0, emptyKm: 0, late: 0, completed: 0,
        energy: 100, battery: 82, zone: 1, x: 6, y: 2, nextId: 1,
        offer: null, orders: [], log: ['班次开始：先看看附近的单，别为了赶时间冒险。'], ended: false
      };
    }
    state = freshState();

    function snapshot() { history.push({ state: JSON.parse(JSON.stringify(state)), drawCount }); }
    function undo() {
      if (!history.length) return;
      const prior = history.pop();
      state = prior.state;
      source = rng(seed);
      drawCount = 0;
      while (drawCount < prior.drawCount) { source(); drawCount++; }
      drawCount = prior.drawCount;
    }
    function note(message) {
      state.log.unshift(`${String(state.minute).padStart(3, '0')} 分：${message}`);
      state.log = state.log.slice(0, 5);
    }
    function weather() { return state.minute < 70 ? 1 : state.minute < 140 ? 3 : 2; }
    function newOffer() {
      const nearby = zones.map((z, i) => ({ z, i, d: distance(state, z) }));
      const weights = nearby.map(v => 1 / (1 + v.d));
      const total = weights.reduce((a, b) => a + b, 0);
      let drawWeight = draw() * total;
      const shopZone = nearby.find((v, i) => (drawWeight -= weights[i]) <= 0)?.z || nearby[0].z;
      let target = zones[Math.floor(draw() * zones.length)];
      if (target === shopZone) target = zones[(zones.indexOf(target) + 1 + Math.floor(draw() * 4)) % zones.length];
      const km = Math.max(0.4, distance(shopZone, target) * 0.42);
      const exclusive = draw() < 0.28;
      return {
        id: state.nextId++, shop: shops[Math.floor(draw() * shops.length)], shopZone, target, km,
        fee: Math.round((7 + km * 2.4 + (exclusive ? 4 : 0) + draw() * 2) * 10) / 10,
        exclusive, prep: 5 + Math.floor(draw() * 8), orderedAt: state.minute, expires: state.minute + 8
      };
    }
    function pending() { return state.orders.filter(o => !['done', 'late', 'unfinished'].includes(o.status)); }
    function finish() {
      if (state.ended) return;
      state.minute = Math.min(180, state.minute);
      state.ended = true;
      for (const order of state.orders) {
        if (order.status !== 'done' && order.status !== 'late') order.status = 'unfinished';
      }
      state.offer = null;
      note('班次结束，未完成订单单独列入结算。');
    }
    function advance(minutes) {
      const actual = Math.min(Math.max(0, minutes), 180 - state.minute);
      for (let i = 0; i < actual; i++) {
        state.minute++;
        if (state.offer && state.minute > state.offer.expires) {
          state.offer = null;
          note('这单过了接单时间，自动放回平台。');
        }
        if (!state.offer && state.minute < 165 && draw() < 0.2) state.offer = newOffer();
        if (state.minute >= 180) finish();
      }
      return actual;
    }
    function nearestZone() {
      let best = 0;
      for (let i = 1; i < zones.length; i++) if (distance(state, zones[i]) < distance(state, zones[best])) best = i;
      state.zone = best;
    }
    function moveTo(place, empty) {
      empty = empty && !pending().some(o => o.status === 'ready');
      const km = distance(state, place) * 0.42;
      const minutes = Math.max(1, Math.ceil(km * (2.7 + weather() * 0.48)));
      const energyCost = minutes * (empty ? 0.36 : 0.29);
      const batteryCost = km * 1.7;
      if (state.energy < energyCost || state.battery < batteryCost || state.minute + minutes >= 180) return false;
      const used = advance(minutes);
      if (used < minutes || state.ended) return false;
      state.kilometers += km;
      if (empty) state.emptyKm += km;
      state.energy = clamp(state.energy - energyCost, 0, 100);
      state.battery = clamp(state.battery - batteryCost, 0, 100);
      state.x = place.x; state.y = place.y;
      nearestZone();
      return true;
    }
    function canAccept(offer) {
      const jobs = pending();
      if (jobs.length >= 3 || state.energy <= 10 || state.battery <= 3) return false;
      if (offer.exclusive && jobs.length) return false;
      if (!offer.exclusive && jobs.some(o => o.exclusive)) return false;
      return true;
    }
    function acceptOffer() {
      if (!state.offer || !canAccept(state.offer)) return;
      const offer = state.offer;
      state.orders.push({ ...offer, status: 'waiting', prepAt: offer.orderedAt + offer.prep, deadline: offer.orderedAt + 24 + Math.ceil(offer.km * 3), waited: 0 });
      state.offer = null;
      note(`接下 ${offer.shop} 的${offer.exclusive ? '独占专送' : '可拼单'}；按下单时间备餐。`);
      advance(1);
    }
    function act(id, action) {
      const order = state.orders.find(o => o.id === id);
      if (!order || state.ended) return;
      const place = action === 'pickup' ? order.shopZone : order.target;
      if (!moveTo(place, action === 'pickup')) {
        note(state.energy < 15 ? '体力不足，先在安全地点休息再移动。' : '电量或班次时间不足，先补能或结束本班。');
        return;
      }
      if (action === 'pickup') {
        const wait = Math.max(0, order.prepAt - state.minute);
        if (wait) {
          order.waited += wait;
          const used = advance(wait);
          if (used < wait || state.ended) return;
          state.energy = clamp(state.energy - wait * 0.08, 0, 100);
        }
        order.status = 'ready';
        note(`${order.shop} 备餐完成，等餐 ${order.waited} 分钟后取到餐。`);
      } else {
        order.status = state.minute <= order.deadline ? 'done' : 'late';
        if (order.status === 'late') state.late++;
        state.cash += order.fee;
        state.completed++;
        note(`送达${order.target.name}，收入 +¥${order.fee.toFixed(1)}，${order.status === 'done' ? '准时' : '超时'}。`);
      }
      advance(1);
    }
    function routeButtons(order) {
      const pickup = order.status === 'waiting';
      return `<div class="actions">${button(`${pickup ? 'pickup' : 'drop'}-${order.id}`, pickup ? '去取餐' : '送到顾客', 'primary')}${button(`up-${order.id}`, '顺序提前', 'secondary')}${button(`down-${order.id}`, '顺序靠后', 'secondary')}</div>`;
    }
    function render() {
      if (disposed) return;
      if (state.ended) {
        const hours = Math.max(1 / 60, state.minute / 60);
        root.innerHTML = `<section class="panel"><p class="kicker">骑手日记 · 班次结算</p><h2>这一班跑完了</h2><div class="stack"><p>收入 <strong>¥${state.cash.toFixed(1)}</strong> · 实际时薪 <strong>¥${(state.cash / hours).toFixed(1)}/小时</strong>（${state.minute} 分钟）</p><p>准时送达 ${state.completed - state.late} 单 · 超时送达 ${state.late} 单 · 未完成 ${state.orders.filter(o => o.status === 'unfinished').length} 单</p><p>总行驶 ${state.kilometers.toFixed(1)} 公里 · 空驶 ${state.emptyKm.toFixed(1)} 公里</p><p class="muted">${state.energy < 20 ? '下次可以提前安排休息。' : state.battery < 10 ? '下次可以提前安排补能。' : '安全节奏完成班次。'}</p></div><div class="actions">${button('again', '再跑一班', 'primary')}</div></section>`;
        return;
      }
      const rain = weather();
      const points = zones.map(z => ({ x: z.x, y: z.y, label: z.name, color: z.color }));
      points.push({ x: Math.round(state.x), y: Math.round(state.y), label: '你', color: '#ffffff' });
      const paths = pending().map(o => {
        const next = o.status === 'waiting' ? o.shopZone : o.target;
        return { path: [[state.x,state.y],[next.x,state.y],[next.x,next.y]], color: o.exclusive ? '#ffbd59' : '#76d9ef' };
      });
      const map = city({ points, lines: paths, rain });
      const offerAllowed = state.offer && canAccept(state.offer) && state.energy > 10 && state.battery > 3;
      const offer = state.offer ? `<article class="ticket"><div class="row"><strong>新单：${state.offer.shop}</strong><strong>¥${state.offer.fee.toFixed(1)}</strong></div><p>${state.offer.shopZone.name}取餐 → ${state.offer.target.name}送达，约 ${state.offer.km.toFixed(1)} 公里，${state.offer.exclusive ? '独占专送' : '可拼单'}。接单窗口还剩 ${Math.max(0, state.offer.expires - state.minute)} 分钟。</p>${!canAccept(state.offer) ? '<small class="muted">当前任务组合无法接此单；可先送完手头订单。</small>' : ''}<div class="actions">${button('accept', offerAllowed ? '接下这单' : '暂不可接', offerAllowed ? 'primary' : 'plain')}${button('decline', '礼貌拒单', 'secondary')}</div></article>` : '<p class="muted">附近暂时无新单，可以明确选择等单。</p>';
      const orderCards = pending().map(o => `<article class="ticket"><div class="row"><strong>#${o.id} ${o.shop}</strong><span>${o.exclusive ? '独占专送' : '拼单可调序'} · ¥${o.fee.toFixed(1)}</span></div><p class="muted">${o.shopZone.name}取餐 → ${o.target.name}送达 · ${o.status === 'waiting' ? `备餐完成时间 ${o.prepAt} 分` : '餐品已取'} · 截止 ${o.deadline} 分</p>${routeButtons(o)}</article>`).join('') || '<p class="muted">手上暂时没有订单。</p>';
      root.innerHTML = `<div class="split"><section class="panel"><div class="row"><div><p class="kicker">雨天街区 · 第 ${state.minute} / 180 分钟</p><h2>把这一班跑稳</h2></div>${button('end', '结束班次', 'danger')}</div><div class="mapbox">${map}</div><div class="row"><span>当前片区：${zones[state.zone].name}</span><span>雨势：${['','小雨','中雨','大雨'][rain]}</span></div><div class="actions">${zones.map((z, i) => button(`zone-${i}`, `去${z.name}`, i === state.zone ? 'primary' : 'secondary')).join('')}${button('wait', '附近等单 5 分', 'secondary')}${button('rest', '安全休息 10 分', 'secondary')}${button('charge', '停靠补能 12 分', 'secondary')}</div><p class="muted">路况按雨势减速。体力或电量不足时不能移动；休息与补能都在安全地点进行。</p></section><aside class="stack"><div>${stats([['剩余班次', `${180 - state.minute} 分钟`], ['收入', `¥${state.cash.toFixed(1)}`], ['体力', `${Math.round(state.energy)}%`], ['电量', `${Math.round(state.battery)}%`], ['空驶', `${state.emptyKm.toFixed(1)} 公里`], ['准时送达', `${state.completed - state.late} 单`]])}</div><section class="panel"><p class="kicker">接单台</p>${offer}</section><section class="panel"><h3>手动安排取送顺序</h3><p class="muted">调整列表顺序，再选择下一站；独占单不能和其他单同时持有。</p><div class="stack">${orderCards}</div></section><section class="panel"><h3>路上记事</h3><div class="stack">${state.log.map(line => `<small>${line}</small>`).join('')}</div><div class="actions">${button('undo', '撤回上一步', history.length ? 'secondary' : 'plain')}</div></section></aside></div>`;
    }
    function onClick(event) {
      const control = event.target.closest('[data-action]');
      if (!control || !root.contains(control)) return;
      const [action, raw] = control.dataset.action.split('-');
      if (action === 'again') { again(); return; }
      if (action === 'undo') { undo(); render(); return; }
      if (action === 'accept' && (!state.offer || !canAccept(state.offer))) return;
      if (state.ended) return;
      snapshot();
      if (action === 'accept') acceptOffer();
      else if (action === 'decline') { state.offer = null; note('你礼貌拒绝了这单。'); advance(1); }
      else if (action === 'end') finish();
      else if (action === 'pickup' || action === 'drop') act(Number(raw), action);
      else if (action === 'up' || action === 'down') {
        const jobs = pending();
        const index = jobs.findIndex(o => o.id === Number(raw));
        const target = index + (action === 'up' ? -1 : 1);
        if (index >= 0 && target >= 0 && target < jobs.length) {
          const a = state.orders.indexOf(jobs[index]), b = state.orders.indexOf(jobs[target]);
          [state.orders[a], state.orders[b]] = [state.orders[b], state.orders[a]];
        }
      } else if (action === 'zone') {
        const target = zones[Number(raw)];
        if (target && (target.x !== state.x || target.y !== state.y)) {
          if (!moveTo(target, true)) note(state.energy < 15 ? '体力不足，先安全休息。' : '电量不足或剩余时间不够，暂时无法转区。');
          else note(`调动到${target.name}，留意附近订单。`);
        }
      } else if (action === 'wait') {
        const used = advance(5);
        note(`在${zones[state.zone].name}安全等单 ${used} 分钟。`);
      } else if (action === 'rest') {
        const used = advance(10);
        state.energy = clamp(state.energy + used * 2.4, 0, 100);
        note(`安全休息 ${used} 分钟，恢复体力。`);
      } else if (action === 'charge') {
        const used = advance(12);
        state.battery = clamp(state.battery + used * 3.1, 0, 100);
        note(`停靠补能 ${used} 分钟，电量回升。`);
      }
      render();
    }
    root.addEventListener('click', onClick);
    state.offer = newOffer();
    render();
    return () => { disposed = true; root.removeEventListener('click', onClick); };
  };
})();
