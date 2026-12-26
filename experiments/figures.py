# 用公开配对实验和逐单复盘生成 README 中的八幅 SVG。
import csv
import math
from pathlib import Path
from statistics import mean
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'figures'
INK, MUTED, GRID = '#122e35', '#4d6668', '#d6dfda'
BLUE, RED, GOLD = '#007463', '#c44a20', '#92610b'
POLICIES = {'priority': '基础优先', 'protect': '保护全部旧单', 'quota': '限制优先名额',
            'dynamic': '严格准入', 'refund': '提速不足退款'}


def read(path):
    with path.open(encoding='utf-8', newline='') as source:
        return list(csv.DictReader(source))


def number(value):
    return '0' if abs(value) < 1e-9 else f'{value:+.2f}'.replace('-', '−')


def average(rows, key, **filters):
    selected = [r for r in rows if all(r[k] == str(v) for k, v in filters.items())]
    if not selected:
        raise ValueError(f'缺少 {key} 对应的实验记录 {filters}')
    result = mean(float(r[key]) for r in selected)
    if not math.isfinite(result):
        raise ValueError(f'非有限数值 {key} {filters}')
    return result


class Chart:
    def __init__(self, index, stage, title, note):
        self.index = index
        self.svg = ET.Element('svg', xmlns='http://www.w3.org/2000/svg', viewBox='0 0 1024 568',
                              width='1024', height='568', role='img',
                              attrib={'font-family': 'Arial, Microsoft YaHei, Noto Sans CJK SC, sans-serif'})
        ET.SubElement(self.svg, 'title').text = title
        ET.SubElement(self.svg, 'desc').text = note
        self.rect(0, 0, 1024, 568, '#f5f5ef', 12)
        self.rect(42, 28, 7, 23, BLUE)
        self.text(61, 46, f'雨天配送实验   /   {stage}', 17, BLUE, bold=True)
        self.text(982, 46, f'图 {index:02d}   /   08' if index else '专送实验', 17, MUTED, 'end')
        self.text(42, 94, title, 32, bold=True)
        self.text(42, 129, note, 19, MUTED)

    def rect(self, x, y, w, h, color, radius=0):
        ET.SubElement(self.svg, 'rect', x=f'{x:.2f}', y=f'{y:.2f}', width=f'{w:.2f}',
                      height=f'{h:.2f}', fill=color, rx=str(radius))

    def line(self, x, y, x2, y2, color=GRID, width=1, dashed=False):
        ET.SubElement(self.svg, 'line', x1=f'{x:.2f}', y1=f'{y:.2f}', x2=f'{x2:.2f}',
                      y2=f'{y2:.2f}', stroke=color, **{'stroke-width': str(width)},
                      attrib={'stroke-dasharray': '7 5'} if dashed else {})

    def dot(self, x, y, color, radius=5):
        ET.SubElement(self.svg, 'circle', cx=f'{x:.1f}', cy=f'{y:.1f}', r=str(radius), fill=color)

    def text(self, x, y, label, size=18, color=INK, anchor='start', bold=False):
        ET.SubElement(self.svg, 'text', x=f'{x:.2f}', y=f'{y:.2f}', fill=color,
                      attrib={'font-size': str(size), 'text-anchor': anchor,
                              'font-weight': '700' if bold else '400'}).text = str(label)

    def legend(self, entries):
        for i, (name, color) in enumerate(entries):
            x = 99 + 296 * i
            self.dot(x, 169, color, 6)
            self.text(x+16, 175, name, 17, color, bold=True)

    def save(self, source):
        self.line(42, 513, 982, 513)
        self.text(42, 547, source, 16, MUTED)
        self.text(982, 547, '合成模拟', 16, MUTED, 'end')
        ET.indent(self.svg)
        # 统一换行，便于跨平台重建和核验。
        filename = f'figure{self.index}.svg' if self.index else 'frontier.svg'
        (OUT / filename).write_bytes(ET.tostring(self.svg, encoding='utf-8') + b'\n')


def differences(chart, data, labels, columns):
    # 每个指标单独缩放，数字均保留原始单位。
    n = len(labels)
    for j, (key, title) in enumerate(columns):
        values = [average(data, key, **filters) for _, filters in labels]
        bound = max(abs(v) for v in values) or 1
        x = 317 + j * 258
        chart.text(x+42, 180, title, 18, INK, 'middle', True)
        for i, ((name, _), v) in enumerate(zip(labels, values)):
            y = 205 + (i+.5)*286/n
            if j == 0:
                chart.line(42, y-143/n, 982, y-143/n)
                chart.text(42, y+6, name, 18, INK, bold=True)
            color = BLUE if v < 0 else RED if v > 0 else MUTED
            dx = 78*v/bound
            chart.rect(min(x, x+dx), y-9, abs(dx), 18, color, 3)
            chart.line(x, y-17, x, y+17, MUTED)
            chart.text(x+158, y+6, number(v), 18, color, 'end', True)


def routing():
    rows = read(ROOT / 'archive/versions/r34/analysis_main_v1/world_differences.csv')
    c = Chart(1, 'R34', '改进配送路线，还是增加优先权？',
              '平均耗时变化（分钟/单）　负值表示更快，正值表示更慢。各列按本列最大绝对值缩放。')
    differences(c, rows, [('仅优先单可插入', {'contrast': 'T1-T0'}),
                          ('全部订单可插入', {'contrast': 'I0-T0'}),
                          ('插入再加优先权', {'contrast': 'I1-T0'}),
                          ('优先权单独增量', {'contrast': 'I1-I0'})],
                [('ALL_mean_delay', '全体订单'), ('B_mean_delay', '普通订单'),
                 ('C_mean_delay', '优先申请订单')])
    c.save('前 3 行与仅追加到末尾的规则比较，末行与普通灵活插入比较。每组 1,800 个单元等权。')


def ticks(low, high):
    target = (high - low) / 4 if high > low else 1
    power = 10 ** math.floor(math.log10(target))
    step = next(v * power for v in (1, 2, 2.5, 5, 10) if v * power >= target)
    return [k * step for k in range(math.floor(low / step), math.ceil(high / step) + 1)]


def curves(c, xs, series, suffix):
    c.legend([(name, color) for name, color, _ in series])
    values = [0] + [v for _, _, ys in series for v in ys]
    ys = ticks(min(values), max(values)) if min(values) < max(values) else [-1, 0, 1]
    x = lambda v: 99 + (v-xs[0])/(xs[-1]-xs[0])*845
    y = lambda v: 451 - (v-ys[0])/(ys[-1]-ys[0])*242
    for v in ys:
        c.line(99, y(v), 944, y(v), GRID if v else MUTED, 1.5)
        c.text(82, y(v)+6, f'{v:g}', 17, MUTED, 'end')
    for v in xs:
        c.text(x(v), 488, f'{v}{suffix}', 17, MUTED, 'middle')
    for _, color, points in series:
        for i, v in enumerate(xs):
            # 合计值有时与个人收益接近，用虚线标出，避免遮住另一条曲线。
            dashed = c.index == 2 and color == INK
            if i:
                c.line(x(xs[i-1]), y(points[i-1]), x(v), y(points[i]), color, 3, dashed)
            c.dot(x(v), y(points[i]), color, 3 if dashed else 5)


def personal():
    rows = read(ROOT / 'results/personal.csv')
    xs = sorted({int(r['share']) for r in rows})
    c = Chart(2, 'R36', '别人申请优先时，自己申请有多大用？',
              '同一目标订单节约的时间（分钟）　正值表示更快。横轴为其他订单的申请比例设定。')
    curves(c, xs, [(label, color, [average(rows, key, share=v) for v in xs])
                   for label, color, key in [('自己申请的额外收益', BLUE, 'private'),
                                             ('别人申请的影响', RED, 'others'),
                                             ('两者合计（虚线）', INK, 'total')]], '%')
    c.save('各随机种子等权。合计比较自己和他人都可申请的情景与无人申请的情景。')


def capacity():
    rows = [r for r in read(ROOT / 'results/stress.csv') if r['scenario'] == 'grid']
    xs = sorted({int(r['riders']) for r in rows})
    levels = ['无雨', '小雨', '中雨', '大雨', '暴雨']
    c = Chart(3, 'R38', '天气与运力如何改变优先配送的效果？',
              '与普通配送相比，全体订单平均耗时变化（分钟/单）　负值表示更快，正值表示更慢。')
    cells = [[average(rows, 'mean_delta', rain=i, riders=v) for v in xs] for i in range(5)]
    bound = max(abs(v) for row in cells for v in row) or 1
    for j, v in enumerate(xs):
        c.text(217+j*168, 178, f'{v} 名骑手', 18, INK, 'middle', True)
    for i, row in enumerate(cells):
        y = 222 + i*60
        c.text(43, y+7, levels[i], 19, bold=True)
        for j, v in enumerate(row):
            x = 217+j*168
            tone = (7, 108, 102) if v < 0 else (173, 55, 26)
            weight = math.sqrt(abs(v)/bound)
            fill = '#%02x%02x%02x' % tuple(round(235+(n-235)*weight) for n in tone)
            c.rect(x-81, y-27, 162, 54, fill, 5)
            c.text(x, y+7, number(v), 21, '#fff' if weight > .62 else INK, 'middle', True)
    c.save('颜色越深，变化幅度越大。雨强是模拟参数，未换算为现实降水量。')
    c = Chart(4, 'R38', '骑手增多后，优先申请者还会更快吗？',
              '相对普通配送，所有优先申请订单的平均耗时变化（分钟/单）　正值表示更慢。')
    curves(c, xs, [(levels[i], color, [average(rows, 'applicant_delta', rain=i, riders=v) for v in xs])
                   for i, color in [(0, GOLD), (2, BLUE), (4, INK)]], ' 人')
    c.save('横轴为骑手人数。选取 3 档雨强对照，包含申请后未获准的订单。')


def scatter(orders):
    pairs = [(float(r['predicted_gain']), -float(r['delta'])) for r in orders]
    c = Chart(5, 'R35', '预计提速能兑现吗？',
              '每点一笔获准订单。横轴为获准时预计节省的时间，纵轴为实际比普通配送节省的时间。')
    c.legend([('实际更快', BLUE), ('实际更慢', RED), ('斜线表示预计与实际相等', INK)])
    # 对数压缩而不裁去极端订单。横纵轴使用相同变换以保留等值线。
    def scale(v):
        return math.copysign(math.log1p(abs(v)), v)

    right = max(scale(a) for a, b in pairs) * 1.03
    bottom = min(-1, min(scale(b) for a, b in pairs) * 1.04)
    top = max(right, max(scale(b) for a, b in pairs) * 1.04)
    x = lambda v: 102 + 853*scale(v)/right
    y = lambda v: 450 - 248*(scale(v)-bottom)/(top-bottom)
    for v in [0, 1, 3, 10, 30, 100, 300, 1000, 3000]:
        if scale(v) <= right:
            c.line(x(v), 202, x(v), 450)
            c.text(x(v), 484, v, 17, MUTED, 'middle')
    for v in [-1000, -100, -10, 0, 10, 100, 1000]:
        if bottom <= scale(v) <= top:
            c.line(102, y(v), 955, y(v), GRID if v else MUTED)
            c.text(91, y(v)+5, v, 16, MUTED, 'end')
    c.line(102, y(0), 955, y(math.expm1(right)), INK, 2)
    for a, b in pairs:
        c.dot(x(a), y(b), BLUE if b > 1e-7 else RED if b < -1e-7 else MUTED, 2)
    faster = sum(b > 1e-7 for a, b in pairs)
    c.save(f'获准 {len(pairs):,} 单，最终更快 {faster:,} 单。两轴均按带符号的 log(1+|分钟|) 缩放，刻度为分钟。')


def timeline(orders):
    events = read(ROOT / 'results/trace.csv')
    included = {(r['unit_id'], r['order_id']) for r in events}
    target = max((r for r in orders if (r['unit_id'], r['order_id']) in included),
                 key=lambda r: float(r['delta']))
    start = float(target['arrival'])
    c = Chart(6, 'R35', '一笔获准订单的预计送达时间如何变化？',
              '横轴为下单后经过的分钟数，纵轴为当时预计的总耗时。两条线分别画到最后一次派单更新。')
    paths = []
    for key, name, color in [('I0', '普通配送', BLUE), ('I1', '优先配送', RED)]:
        track = [(float(r['at'])-start, float(r['eta'])-start) for r in events
                 if r['unit_id'] == target['unit_id'] and r['order_id'] == target['order_id']
                 and r['policy'] == key]
        if not math.isclose(track[-1][0], float(target['delivered_'+key.lower()])-start, abs_tol=1e-5):
            raise ValueError('轨迹末端与订单送达时间不一致')
        paths.append((name, color, track[:-1]))
    c.legend([(label, color) for label, color, _ in paths])
    xs = ticks(0, max(t for _, _, points in paths for t, _ in points))
    ys = ticks(0, max(eta for _, _, points in paths for _, eta in points))
    x = lambda v: 102 + v/xs[-1]*564
    y = lambda v: 451 - v/ys[-1]*246
    for v in ys:
        c.line(102, y(v), 666, y(v))
        c.text(84, y(v)+6, f'{v:g}', 17, MUTED, 'end')
    for v in xs:
        c.text(x(v), 487, f'{v:g}', 17, MUTED, 'middle')
    for _, color, points in paths:
        for (a, b), (t, eta) in zip(points, points[1:]):
            c.line(x(a), y(b), x(t), y(b), color, 3)
            c.line(x(t), y(b), x(t), y(eta), color, 3)
        c.dot(x(points[-1][0]), y(points[-1][1]), color, 7)
    c.rect(709, 166, 273, 322, INK, 12)
    for i, (label, minutes, color) in enumerate([
            ('获准时预计节省', float(target['predicted_gain']), '#ffdc66'),
            ('普通配送实际耗时', float(target['delivered_i0'])-start, '#61e5bd'),
            ('优先配送实际耗时', float(target['delivered_i1'])-start, '#ff9a60')]):
        c.text(735, 205+i*98, label, 18, '#fff')
        c.text(735, 246+i*98, f'{minutes:.2f} 分钟', 29, color, bold=True)
    c.save(f"极端个案 · {target['unit_id']} · 订单 {target['order_id']}。该单元耗时增量最大的获准订单，模型不允许取消。")


def policies():
    rows = read(ROOT / 'results/policies.csv')
    c = Chart(7, 'R37', '不同保护规则下，谁的时间发生变化？',
              '相对普通配送的分钟数变化。顾客按单平均，骑手按车队合计。各列按本列最大绝对值缩放。')
    differences(c, rows, [(label, {'policy': key}) for key, label in POLICIES.items()],
                [('ordinary_delta', '普通订单'), ('applicant_delta', '优先申请订单'),
                 ('active_delta', '车队工作时间')])
    c.save('负值表示耗时减少，正值表示耗时增加。列间单位口径不同，不可直接比较条形长度。')

    c = Chart(8, 'R37', '退款后，平台能收到多少优先费？',
              '每次模拟的平均金额（元）　总收费等于退款与实收之和。未计入运营成本、骑手分成等支出。')
    c.rect(232, 168, 16, 12, BLUE, 2)
    c.text(256, 181, '实收', 17, BLUE)
    c.rect(336, 168, 16, 12, RED, 2)
    c.text(360, 181, '退款', 17, RED)
    for x, label in [(723, '总收费'), (844, '退款'), (965, '实收')]:
        c.text(x, 181, label, 18, INK, 'end', True)
    values = [[average(rows, field, policy=p) for field in ['fees', 'refunds', 'net']]
              for p in POLICIES]
    width = 384 / (max(v[0] for v in values) or 1)
    for i, (label, amounts) in enumerate(zip(POLICIES.values(), values)):
        gross, refund, net = amounts
        if not math.isclose(gross, net + refund, abs_tol=1e-5) or min(amounts) < 0:
            raise ValueError(f'{label} 的收支不匹配')
        y = 230 + i*57
        c.line(42, y-28, 982, y-28)
        c.text(42, y+6, label, 18, bold=True)
        c.rect(232, y-11, net*width, 22, BLUE, 2)
        c.rect(232+net*width, y-11, refund*width, 22, RED, 2)
        for x, amount, color in zip([723, 844, 965], amounts, [INK, RED, BLUE]):
            c.text(x, y+6, f'{amount:.2f}', 19, color, 'end', True)
    c.save('各随机种子等权，金额分别四舍五入。实收优先费不能代表平台利润。')


def frontier():
    data = [r for r in read(ROOT / 'results/summary.csv')
            if r['scenario'] == 'rain' and r['policy'] == 'exclusive']
    c = Chart(0, 'R39', '预留一名骑手，谁能节约时间？',
              '高峰大雨、需求增加三成。与相同派单方式下的普通拼单相比，每单节省的分钟数。')
    c.text(51, 193, '骑手', 18, MUTED, bold=True)
    for col, (group, label) in enumerate([('app', '申请者'), ('other', '未申请者')]):
        x = 135 + col * 436
        c.text(x+204, 166, label, 21, INK, 'middle', True)
        for j, (method, name) in enumerate([('self', '新单最快'), ('system', '车队总时间'),
                                            ('reroute', '允许重排')]):
            left = x + j * 138
            c.text(left+67, 197, name, 17, MUTED, 'middle')
            for i, n in enumerate([10, 14, 18, 22, 24, 26, 30]):
                if not (col or j):
                    c.text(66, 237+40*i, n, 19, INK, 'middle', True)
                v = average(data, group, dispatch=method, riders=n)
                color = BLUE if v >= 0 else RED
                c.rect(left, 211+40*i, 134, 36, color, 4)
                c.svg[-1].set('opacity', str(round(min(0.34, 0.04+abs(v)/110), 3)))
                c.text(left+67, 236+40*i, number(v), 18, INK, 'middle', True)
    c.save('正值表示更快，负值表示更慢。每格为 20 批的平均值，颜色深浅在 33 分钟处封顶。')


def main():
    OUT.mkdir(exist_ok=True)
    routing()
    personal()
    capacity()
    accepted = [r for r in read(ROOT / 'results/orders.csv') if r['accepted'] == '1']
    scatter(accepted)
    timeline(accepted)
    policies()
    frontier()


if __name__ == '__main__':
    main()
