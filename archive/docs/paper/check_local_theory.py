"""局部理论的有限精确检查：路线递推独立于闭式公式，不构成一般证明。"""
from fractions import Fraction as Q
from itertools import product
import json


def route(x, old, merchant, customer, ready, scale, priority):
    """按停靠顺序逐段走；旧单已取餐，新单商家到达后等餐。"""
    nodes = [("old", i, p) for i, p in enumerate(old)]
    new = [("pickup", -1, merchant), ("new", -1, customer)]
    stops = new + nodes if priority else nodes + new
    now, pos = Q(0), x
    completed = {}
    for kind, index, target in stops:
        now += scale * abs(pos - target)
        pos = target
        if kind == "pickup":
            now = max(now, ready)
        else:
            completed[(kind, index)] = now
    return completed


def check_case(x, old, merchant, customer, ready, scale):
    normal = route(x, old, merchant, customer, ready, scale, False)
    priority = route(x, old, merchant, customer, ready, scale, True)
    length = abs(x - old[0]) + sum(abs(a - b) for a, b in zip(old, old[1:]))
    a, b, z, u = abs(x - merchant), abs(merchant - customer), abs(customer - old[0]), abs(x - old[0])
    A = length + abs(old[-1] - merchant)
    G = max(scale * A, ready) - max(scale * a, ready)
    H = max(scale * a, ready) + scale * (b + z - u)
    assert G >= 0 and H >= 0
    assert normal[("new", -1)] - priority[("new", -1)] == G
    assert all(priority[("old", i)] - normal[("old", i)] == H for i in range(len(old)))
    observed = sum(priority.values()) - sum(normal.values())
    assert observed == len(old) * H - G
    assert observed == (len(old) + 1) * max(scale * a, ready) - max(scale * A, ready) + len(old) * scale * (b + z - u)
    if ready == 0:
        G0, H0 = A - a, a + b + z - u
        assert observed == scale * (len(old) * H0 - G0)
        # 与预算不等式独立比较窗口，包括空窗；零分母另行处理。
        if G0 > 0 and H0 > 0:
            for delta, budget in product((Q(1), Q(2)), (Q(0), Q(1), Q(3))):
                direct = G >= delta and H <= budget
                window = delta / G0 <= scale <= budget / H0
                assert direct == window
    return normal, priority, G, H, observed


def main():
    count = 0
    for k in (1, 2, 3):
        for points in product(range(4), repeat=k + 3):
            x, *rest = points
            old, merchant, customer = rest[:k], rest[k], rest[k + 1]
            for ready, scale in product((Q(0), Q(1), Q(4)), (Q(1, 2), Q(1), Q(2))):
                check_case(x, old, merchant, customer, ready, scale)
                count += 1
    examples = []
    for endpoint in (Q(1), Q(2), Q(3), Q(7, 5)):
        normal, priority, G, H, difference = check_case(Q(0), [Q(10) if endpoint == 1 else Q(1)], Q(0), endpoint, Q(0), Q(1))
        examples.append(dict(customer=str(endpoint), normal={str(k): str(v) for k, v in normal.items()},
                             priority={str(k): str(v) for k, v in priority.items()},
                             gain=str(G), old_delay=str(H), total_delta=str(difference)))
    print(json.dumps(dict(status="PASS", arithmetic="exact fractions", finite_line_cases=count,
                          k_values=[1, 2, 3], examples=examples,
                          limitations="Finite line-metric checks only; not proof, novelty review, general network or stochastic-risk verification."), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
