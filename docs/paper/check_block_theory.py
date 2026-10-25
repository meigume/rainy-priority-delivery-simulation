"""连续新取送块公式的有限精确检查；不是一般证明或新颖性验证。"""
from fractions import Fraction as Q
from itertools import product
import json


def walk(x, old, merchant, customer, ready, position):
    sequence = [(i, point) for i, point in enumerate(old[:position])]
    sequence += [("pickup", merchant), (len(old), customer)]
    sequence += [(position + i, point) for i, point in enumerate(old[position:])]
    t, travel, waiting, current = Q(0), Q(0), Q(0), x
    completed = {}
    for identifier, point in sequence:
        length = abs(current - point)
        travel += length
        t += length
        current = point
        if identifier == "pickup":
            delay = max(Q(0), ready - t)
            waiting += delay
            t += delay
        else:
            completed[identifier] = t
    return completed, travel, waiting


def formula(x, old, merchant, customer, ready):
    prefix = [Q(0)]
    current = x
    for point in old:
        prefix.append(prefix[-1] + abs(current - point))
        current = point
    t_new = [max(prefix[j] + abs((x if j == 0 else old[j - 1]) - merchant), ready)
             + abs(merchant - customer) for j in range(len(old) + 1)]
    result = []
    for j in range(len(old) + 1):
        if j == len(old):
            result.append((t_new[j], Q(0), Q(0)))
        else:
            harm = t_new[j] + abs(customer - old[j]) - prefix[j + 1]
            result.append((t_new[j], harm, (len(old) - j) * harm - (t_new[-1] - t_new[j])))
    return prefix, result


def main():
    base_cases = positions = choices = 0
    for k in (1, 2, 3):
        for points in product(range(3), repeat=k + 3):
            x, *rest = map(Q, points)
            old, merchant, customer = rest[:k], rest[k], rest[k + 1]
            for ready in (Q(0), Q(1), Q(4)):
                base_cases += 1
                prefix, closed = formula(x, old, merchant, customer, ready)
                routes = [walk(x, old, merchant, customer, ready, j) for j in range(k + 1)]
                tail_done, tail_travel, tail_wait = routes[-1]
                for j, ((t_new, harm, delta), (completed, travel, waiting)) in enumerate(zip(closed, routes)):
                    positions += 1
                    assert harm >= 0 and tail_done[k] >= t_new
                    assert completed[k] == t_new
                    assert all(completed[i] == prefix[i + 1] + (harm if i >= j else 0) for i in range(k))
                    assert sum(completed.values()) - sum(tail_done.values()) == delta
                    if j < k:
                        before = x if j == 0 else old[j - 1]
                        resource_delta = abs(before - merchant) + abs(customer - old[j]) - abs(before - old[j]) - abs(old[-1] - merchant)
                        assert travel - tail_travel == resource_delta
                        predicted_wait = max(Q(0), ready - prefix[j] - abs(before - merchant))
                        assert waiting == predicted_wait
                for capacity, minimum_gain, epsilon in product((k, k + 1), (Q(0), Q(1), Q(2)), (Q(0), Q(1), Q(3))):
                    predicted, actual = [], []
                    # 交替保护旧B，其他旧餐仍进入目标，但不冒充受保护B。
                    protected = {i: epsilon + i % 2 for i in range(k) if i % 2 == 0}
                    for j, ((t_new, harm, delta), (done, _, _)) in enumerate(zip(closed, routes)):
                        suffix_budget = min((v for i, v in protected.items() if i >= j), default=None)
                        feasible = (k - j + 1 <= capacity and tail_done[k] - t_new >= minimum_gain
                                    and (suffix_budget is None or harm <= suffix_budget))
                        if feasible:
                            predicted.append((delta, j))
                        direct = (k - j + 1 <= capacity and tail_done[k] - done[k] >= minimum_gain
                                  and all(done[i] - tail_done[i] <= budget for i, budget in protected.items()))
                        if direct:
                            actual.append((sum(done.values()) - sum(tail_done.values()), j))
                    assert predicted == actual
                    assert (min(predicted) if predicted else None) == (min(actual) if actual else None)
                    choices += 1
    print(json.dumps(dict(status="PASS", arithmetic="exact fractions", base_cases=base_cases,
                          insertion_positions=positions, constrained_choice_checks=choices,
                          limitation="finite line metric checks; shell-run, not math_computation archived; not general proof or novelty review"), indent=2))


if __name__ == "__main__":
    main()
