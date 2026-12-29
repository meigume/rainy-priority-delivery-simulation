(function () {
  const api = (window.Arcade = window.Arcade || {});

  api.dispatch = function ({ root, seed, city, button, stats, rng, again }) {
    const rand = rng(seed);
    const hubs = [
      { x: 2, y: 2, label: '北街', color: '#74d6b3' },
      { x: 6, y: 3, label: '食堂', color: '#ffc66d' },
      { x: 10, y: 2, label: '东门', color: '#8db7ff' },
      { x: 3, y: 8, label: '南巷', color: '#e7a1cf' },
      { x: 9, y: 8, label: '河边', color: '#a9d873' }
    ];
    const riders = [
      { id: 0, name: '阿青', x: 1, y: 5, color: '#7ed7bd' },
      { id: 1, name: '小满', x: 6, y: 8, color: '#86afff' },
      { id: 2, name: '老周', x: 11, y: 5, color: '#ffbd70' },
      { id: 3, name: '阿禾', x: 6, y: 1, color: '#e1a2d4' }
    ];
    const orders = Array.from({ length: 9 }, (_, i) => {
      const shop = hubs[Math.floor(rand() * hubs.length)];
      const sx = rand() < 0.5 ? -1 : 1;
      const sy = rand() < 0.5 ? -1 : 1;
      const x = Math.max(0, Math.min(12, shop.x + sx * (1 + Math.floor(rand() * 4))));
      const y = Math.max(0, Math.min(10, shop.y + sy * (1 + Math.floor(rand() * 3))));
      const prep = 3 + Math.floor(rand() * 8);
      const uncertainty = Math.floor(rand() * 5);
      return {
        id: i + 1, shop, x, y, submittedAt: i * 4, prep,
        uncertainty, readyAt: i * 4 + prep + Math.floor(rand() * (uncertainty + 1)),
        due: 23 + Math.floor(rand() * 13)
      };
    });
    const policyNames = ['就近派单', '新单最快', '全队等待最少', '你来派'];
    const emptySim = () => ({
      time: 0,
      riders: riders.map(r => ({ ...r, route: [], lastTime: 0, km: 0 })),
      jobs: [], km: 0
    });
    const sims = Object.fromEntries(policyNames.map(name => [name, emptySim()]));
    let index = 0;
    let clock = true;
    let seconds = 24;
    let timer = null;
    let closed = false;
    let editing = -1;
    let choices = [];
    let log = [];

    const distance = (a, b) => Math.abs(a.x - b.x) + Math.abs(a.y - b.y);
    const cloneStops = route => route.map(s => ({ order: s.order, type: s.type }));
    function simulateRoute(rider, route, now, estimated) {
      let x = rider.x;
      let y = rider.y;
      let time = now;
      const deliveries = new Map();
      let blocks = 0;
      for (const stop of route) {
        const target = stop.type === 'pickup' ? stop.order.shop : stop.order;
        while (x !== target.x || y !== target.y) {
          if (x !== target.x) x += Math.sign(target.x - x);
          else y += Math.sign(target.y - y);
          time += 1; blocks++;
        }
        if (stop.type === 'pickup') {
          const ready = estimated ? stop.order.submittedAt + stop.order.prep + stop.order.uncertainty / 2 : stop.order.readyAt;
          time = Math.max(time, ready);
        } else {
          deliveries.set(stop.order.id, time);
        }
      }
      return { deliveries, blocks };
    }
    function candidateRoutes(sim, rider, order) {
      const existing = rider.route;
      const base = simulateRoute(rider, existing, sim.time, true);
      const options = [];
      for (let pickupAt = 0; pickupAt <= existing.length; pickupAt += 1) {
        for (let dropAt = pickupAt + 1; dropAt <= existing.length + 1; dropAt += 1) {
          const route = cloneStops(existing);
          route.splice(pickupAt, 0, { order, type: 'pickup' });
          route.splice(dropAt, 0, { order, type: 'drop' });
          const prediction = simulateRoute(rider, route, sim.time, true);
          const newDelivery = prediction.deliveries.get(order.id);
          let oldDelay = 0;
          for (const [oldId, oldAt] of base.deliveries) {
            oldDelay += prediction.deliveries.get(oldId) - oldAt;
          }
          options.push({
            riderId: rider.id, pickupAt, dropAt, route,
            eta: newDelivery - order.submittedAt,
            oldDelay,
            toShop: distance(rider, order.shop),
            distance: prediction.blocks - base.blocks
          });
        }
      }
      return options;
    }
    function allCandidates(sim, order) {
      return sim.riders.flatMap(r => candidateRoutes(sim, r, order));
    }
    function chooseCandidate(policy, sim, order) {
      const candidates = allCandidates(sim, order);
      const score = candidate => {
        if (policy === '就近派单') return [candidate.toShop, candidate.eta, candidate.oldDelay];
        if (policy === '新单最快') return [candidate.eta, candidate.oldDelay, candidate.distance];
        return [candidate.eta + candidate.oldDelay, candidate.oldDelay, candidate.eta];
      };
      candidates.sort((a, b) => {
        const aa = score(a); const bb = score(b);
        for (let i = 0; i < aa.length; i += 1) if (aa[i] !== bb[i]) return aa[i] - bb[i];
        return a.riderId - b.riderId || a.pickupAt - b.pickupAt || a.dropAt - b.dropAt;
      });
      return candidates[0];
    }
    function executeUntil(rider, targetTime, sim) {
      let time = rider.lastTime;
      // 同一时点先完成已经抵达的站点，再开放新单插入。
      while (time <= targetTime) {
        const stop = rider.route[0];
        if (stop) {
          const point = stop.type === 'pickup' ? stop.order.shop : stop.order;
          if (rider.x === point.x && rider.y === point.y) {
            if (stop.type === 'pickup' && time < stop.order.readyAt) {
              if (time === targetTime) break;
              time += 1;
              continue;
            }
            if (stop.type === 'drop') {
              const wait = time - stop.order.submittedAt;
              sim.jobs.push({ order: stop.order.id, rider: rider.name, wait, due: stop.order.due, late: wait > stop.order.due });
            }
            rider.route.shift();
            continue;
          }
          if (time === targetTime) break;
          if (rider.x !== point.x) rider.x += Math.sign(point.x - rider.x);
          else rider.y += Math.sign(point.y - rider.y);
          rider.km += 0.5;
          sim.km += 0.5;
        }
        time += 1;
      }
      rider.lastTime = time;
    }
    function advanceAll(sim, targetTime) {
      for (const rider of sim.riders) executeUntil(rider, targetTime, sim);
      sim.time = targetTime;
    }
    function applyChoice(sim, order, candidate) {
      const rider = sim.riders.find(r => r.id === candidate.riderId);
      rider.route = cloneStops(candidate.route);
    }
    function recordDecision(order, candidate, replay) {
      const sim = sims['你来派'];
      const chosen = candidate || chooseCandidate('全队等待最少', sim, order);
      applyChoice(sim, order, chosen);
      choices[index] = { riderId: chosen.riderId, pickupAt: chosen.pickupAt, dropAt: chosen.dropAt };
      log[index] = {
        n: order.id,
        rider: riders[chosen.riderId].name,
        eta: Math.round(chosen.eta),
        oldDelay: chosen.oldDelay,
        route: `${chosen.pickupAt + 1}号取货位 / ${chosen.dropAt + 1}号送达位`
      };
      if (!replay) {
        for (const policy of policyNames.slice(0, 3)) {
          const simPolicy = sims[policy];
          const best = chooseCandidate(policy, simPolicy, order);
          applyChoice(simPolicy, order, best);
        }
      }
      const nextTime = order.submittedAt + 4;
      if (replay) advanceAll(sim, nextTime);
      else for (const name of policyNames) advanceAll(sims[name], nextTime);
      index += 1;
    }
    function resolveDecision(order, key) {
      const sim = sims['你来派'];
      return allCandidates(sim, order).find(c => c.riderId === key.riderId && c.pickupAt === key.pickupAt && c.dropAt === key.dropAt);
    }
    function rebuildPlayerThrough(lastIndex) {
      const saved = choices.slice();
      sims['你来派'] = emptySim();
      index = 0;
      log = [];
      while (index <= lastIndex && index < orders.length) {
        const order = orders[index];
        const selected = resolveDecision(order, saved[index]);
        // 后续插入位置失效时，保留原骑手，在他的新路线中重新选取位置。
        recordDecision(order, selected || bestOptionsForRider(sims['你来派'], order, saved[index].riderId)[0], true);
      }
      index = lastIndex + 1;
    }
    function finalise() {
      for (const name of policyNames) {
        const sim = sims[name];
        while (sim.riders.some(r => r.route.length)) advanceAll(sim, sim.time + 1);
      }
    }
    function totals(sim) {
      const jobs = sim.jobs;
      return {
        n: jobs.length,
        average: jobs.length ? jobs.reduce((sum, j) => sum + j.wait, 0) / jobs.length : 0,
        max: jobs.reduce((max, j) => Math.max(max, j.wait), 0),
        late: jobs.filter(j => j.late).length,
        km: sim.km
      };
    }
    function endHtml() {
      const rows = policyNames.map(name => {
        const t = totals(sims[name]);
        return `<tr><th>${name}</th><td>${t.average.toFixed(1)} 分</td><td>${t.max} 分</td><td>${t.late} 单</td><td>${t.km.toFixed(1)} km</td></tr>`;
      }).join('');
      return `<section class="panel stack"><span class="kicker">这一班结束了</span><h2>派单复盘</h2><p>总表使用模拟实际出餐时间和逐格行驶结果。平均等待、最长等待、超时数与总里程都按已完成订单计算。</p><div class="table-scroll"><table><thead><tr><th>策略</th><th>平均等待</th><th>最长等待</th><th>超时</th><th>里程</th></tr></thead><tbody>${rows}</tbody></table></div><h3>关键决策回放</h3><ol>${log.map((x, i) => `<li>第 ${x.n} 单：派给${x.rider}，预计 ${x.eta} 分；旧单预计合计延误 ${x.oldDelay.toFixed(1)} 分。取送插入：${x.route}。${button(`edit-${i}`, '改选这一单', 'plain')}</li>`).join('')}</ol><div class="actions">${button('play-again', '再玩一局', 'primary')}</div></section>`;
    }
    function bestOptionsForRider(sim, order, riderId) {
      const options = candidateRoutes(sim, sim.riders[riderId], order);
      const byEta = options.slice().sort((a, b) => a.eta - b.eta || a.oldDelay - b.oldDelay);
      const byOld = options.slice().sort((a, b) => a.oldDelay - b.oldDelay || a.eta - b.eta);
      const selected = [byEta[0], byOld[0]];
      return selected.filter((v, i) => selected.findIndex(x => x.pickupAt === v.pickupAt && x.dropAt === v.dropAt) === i);
    }
    function render() {
      if (closed) return;
      if (index >= orders.length) {
        finalise();
        root.innerHTML = endHtml();
        return;
      }
      const order = orders[index];
      const mine = sims['你来派'];
      const points = hubs.map(h => ({ ...h }));
      points.push({ x: order.shop.x, y: order.shop.y, label: '店', color: '#ffcc70' });
      points.push({ x: order.x, y: order.y, label: '客', color: '#ff8790' });
      mine.riders.forEach(r => points.push({ x: r.x, y: r.y, label: r.name.slice(0, 1), color: r.color }));
      const cards = mine.riders.map(r => {
        const options = bestOptionsForRider(mine, order, r.id);
        const pending = new Set(r.route.map(stop => stop.order.id)).size;
        return `<article class="ticket stack"><div class="row"><strong>${r.name}</strong><small>${pending ? `手上有 ${pending} 单` : '当前空闲'}</small></div><p>当前位置（${r.x},${r.y}） · 到店 ${distance(r, order.shop)} 格</p>${options.map((option, n) => {
          const at = `${option.pickupAt + 1}号取货位、${option.dropAt + 1}号送达位`;
          const label = n === 0 ? '此单最快' : '少影响旧单';
          return `<div class="ticket"><small>${label} · ${at} · 新单 ${Math.round(option.eta)} 分 · 旧单延误 ${option.oldDelay.toFixed(1)} 分 · 新增 ${option.distance} 格</small><div class="actions">${button(`pick-${r.id}-${option.pickupAt}-${option.dropAt}`, `选${r.name} · ${label}`, 'secondary')}</div></div>`;
        }).join('')}</article>`;
      }).join('');
      root.innerHTML = `<div class="split"><section class="panel stack"><span class="kicker">今天你来当算法 · 第 ${index + 1}/${orders.length} 单${editing >= 0 ? ' · 改选模式' : ''}</span><div>${stats([['已派', `${index} / ${orders.length}`], ['我方已送达', `${mine.jobs.length} 单`], ['我方里程', `${mine.km.toFixed(1)} km`]])}</div><div class="row"><h2>新单来了</h2><small id="timer">${clock ? `决策倒计时 ${seconds} 秒` : '计时已关闭'}</small></div><div>${city({ points, lines: [], rain: 1 })}</div><article class="ticket"><div class="row"><strong>订单 ${String(order.id).padStart(2, '0')} · ${order.shop.label} 出餐</strong><strong>时限 ${order.due} 分钟</strong></div><p>顾客在地图红点。预计出餐 ${order.prep} 分，可能浮动 0–${order.uncertainty} 分；模拟实际出餐已预先抽取，所有策略共用这一时刻。</p><small class="muted">每走一格用 1 分钟。可把新单的取货与送达插进旧任务之间；预估会显示新单等待和旧单合计延误。</small><div class="actions">${button('toggle-clock', clock ? '关闭倒计时' : '开启倒计时', 'plain')}${editing >= 0 ? button('cancel-edit', '取消改选', 'plain') : ''}</div></article></section><aside class="panel stack"><div class="row"><h3>选择骑手和路线</h3><small>还剩 ${orders.length - index} 单</small></div>${cards}<small class="muted">三种对手分别按到店距离、新单等待、全队新增等待独立选择骑手和取送位置。</small></aside></div>`;
    }
    function finishDecision(candidate) {
      if (editing >= 0) {
        choices[editing] = { riderId: candidate.riderId, pickupAt: candidate.pickupAt, dropAt: candidate.dropAt };
        const through = orders.length - 1;
        editing = -1;
        rebuildPlayerThrough(through);
        render();
        return;
      }
      recordDecision(orders[index], candidate, false);
      seconds = 24;
      render();
    }
    function onClick(event) {
      const target = event.target.closest('[data-action]');
      if (!target || !root.contains(target)) return;
      const action = target.dataset.action;
      if (action === 'play-again') { again(); return; }
      if (action === 'toggle-clock') { clock = !clock; seconds = 24; render(); return; }
      if (action === 'cancel-edit') { editing = -1; rebuildPlayerThrough(orders.length - 1); render(); return; }
      if (action.startsWith('edit-')) {
        editing = Number(action.slice(5));
        rebuildPlayerThrough(editing - 1);
        render();
        return;
      }
      if (action.startsWith('pick-')) {
        const [, riderId, pickupAt, dropAt] = action.split('-').map(Number);
        const key = { riderId, pickupAt, dropAt };
        const candidate = resolveDecision(orders[index], key);
        if (candidate) finishDecision(candidate);
      }
    }
    root.addEventListener('click', onClick);
    timer = window.setInterval(() => {
      if (closed || !clock || index >= orders.length || document.hidden) return;
      seconds -= 1;
      const display = root.querySelector('#timer');
      if (display) display.textContent = `决策倒计时 ${seconds} 秒`;
      if (seconds <= 0) {
        const chosen = chooseCandidate('全队等待最少', sims['你来派'], orders[index]);
        finishDecision(chosen);
      }
    }, 1000);
    render();
    return function cleanup() {
      closed = true;
      if (timer) window.clearInterval(timer);
      root.removeEventListener('click', onClick);
      root.innerHTML = '';
    };
  };
})();
