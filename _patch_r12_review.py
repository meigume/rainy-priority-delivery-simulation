# -*- coding: utf-8 -*-
"""一次性补丁：把 r11_reproduction_review.py 改造为 r12_reproduction_review.py。"""
import io

src = io.open("r11_reproduction_review.py", encoding="utf-8").read()

def rep(old, new, tag="x"):
    global src
    assert old in src, tag
    src = src.replace(old, new, 1)

rep('"""R11 合单机制的独立复现审查。', '"""R12 价格内生化的独立复现审查。')
rep("1. 版本参数清单与模块常量一致（含 NC_MAX_DEFAULT）；",
    "1. 版本参数清单与模块常量一致（含 FEE_REF、PRIORITY_FEE_DEFAULT、"
    "DEMAND_ELASTICITY_DEFAULT、DETOUR_FEE、B_COMP）；")
rep("2. NC_MAX=1 与 R10 逐订单一致（单 C 插单 = R10，交叉验证）；",
    "2. fee=FEE_REF 与 R11 逐订单一致（需求曲线回到基准 = R11，交叉验证）；")
rep("3. 合单字段重算：insert_n_carried_before 非负、合单（>0）订单的 legs 中\n"
    "   ins_cm/ins_cc 段按 FIFO 位于既有 C 段之后、B 段之前；等餐与承诺指标重算；",
    "3. 需求曲线重算：p = 基准 x (FEE_REF/fee)^e → n_applied 与行内 C 数一致；\n"
    "   平台利润重算：fee×插单 − DETOUR_FEE×Σdetour_km − B_COMP×Σ(迟到 B)；等餐与承诺指标重算；")
rep('    "NC_MAX_DEFAULT": 2,\n}', '    "NC_MAX_DEFAULT": 2,\n'
    '    "FEE_REF": 5.0, "PRIORITY_FEE_DEFAULT": 5.0, "DEMAND_ELASTICITY_DEFAULT": 1.0,\n'
    '    "DETOUR_FEE": 3.0, "B_COMP": 10.0,\n}')
rep('    "PREP_MAX_DEFAULT", "DEMAND_RAIN_DEFAULT", "SUPPLY_RAIN_DEFAULT", "NC_MAX_DEFAULT"):',
    '    "PREP_MAX_DEFAULT", "DEMAND_RAIN_DEFAULT", "SUPPLY_RAIN_DEFAULT", "NC_MAX_DEFAULT",\n'
    '                 "FEE_REF", "PRIORITY_FEE_DEFAULT", "DEMAND_ELASTICITY_DEFAULT", "DETOUR_FEE", "B_COMP"):')
rep('''def _check_nc1_r10(result: dict, r10: Any) -> None:
    """NC_MAX=1 == R10：逐订单行为字段与汇总一致。"""''',
    '''def _check_fee5_r11(result: dict, r11: Any) -> None:
    """fee=FEE_REF == R11：逐订单行为字段与汇总一致。"""''')
rep('''    r10_result = r10.run_scenario(scenario=scenario, seed=result["seed"],
                                 n_riders=result["n_riders"], slack=sm["slack"],
                                 delta=sm["delta"], alpha=sm["alpha"], m=sm["m"],
                                 detour_cap=sm["detour_cap"], eta_mode=sm["eta_mode"],
                                 prep_max=sm["prep_max"],
                                 demand_rain=sm["demand_rain"], supply_rain=sm["supply_rain"])''',
    '''    r11_result = r11.run_scenario(scenario=scenario, seed=result["seed"],
                                 n_riders=result["n_riders"], slack=sm["slack"],
                                 delta=sm["delta"], alpha=sm["alpha"], m=sm["m"],
                                 detour_cap=sm["detour_cap"], eta_mode=sm["eta_mode"],
                                 prep_max=sm["prep_max"], nc_max=sm["nc_max"],
                                 demand_rain=sm["demand_rain"], supply_rain=sm["supply_rain"])''')
rep('b_by_id = {row["order_id"]: row for row in r10_result["orders"]}',
    'b_by_id = {row["order_id"]: row for row in r11_result["orders"]}')
rep("R11(NC=1) 与 R10 不一致", "R12(fee=5) 与 R11 不一致")
rep("R11(NC=1) 与 R10 汇总不一致", "R12(fee=5) 与 R11 汇总不一致")
rep('sa, sb = result["summary"], r10_result["summary"]',
    'sa, sb = result["summary"], r11_result["summary"]')

# _check_batching -> _check_pricing（整段替换）
start = src.find("def _check_batching(")
end = src.find("def check_seed(")
assert start != -1 and end != -1
new_check = '''def _check_pricing(result: dict, module: Any) -> None:
    """需求曲线与平台利润重算。"""
    sm = result["summary"]
    rows = result["orders"]
    fee = sm["priority_fee"]
    n_applied = sum(1 for row in rows if row["kind"] == "C")
    if sm["n_applied"] != n_applied:
        raise AssertionError(f"n_applied 与实际 C 数不一致: {sm['n_applied']} != {n_applied}")
    income = fee * sum(1 for row in rows if row["kind"] == "C" and row["inserted"])
    detour_cost = module.DETOUR_FEE * sum(
        row["insert_detour_km"] for row in rows
        if row["kind"] == "C" and row["inserted"] and row["insert_detour_km"])
    b_cost = module.B_COMP * sum(
        1 for row in rows if row["kind"] == "B" and row["delivered_at"] < 1e12
        and row["delivered_at"] > row["eta"] + module.SLACK)
    expected = income - detour_cost - b_cost
    if abs(sm["platform_profit"] - expected) > 1e-6:
        raise AssertionError(
            f"platform_profit 与实际不符: {sm['platform_profit']} != {expected}")


'''
src = src[:start] + new_check + src[end:]

rep('''        result = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=1e18,
            eta_mode="dynamic", prep_max=0.0, demand_rain=0.0, supply_rain=0.0, nc_max=1)
        _check_nc1_r10(result, r10)
        _check_batching(result, module)''',
    '''        result = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=1e18,
            eta_mode="dynamic", prep_max=0.0, demand_rain=0.0, supply_rain=0.0,
            nc_max=1, priority_fee=module.FEE_REF, elasticity=1.0)
        _check_fee5_r11(result, r11)
        _check_pricing(result, module)''')
rep('''        result2 = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=module.A_DETOUR_CAP_DEFAULT,
            eta_mode="dynamic", prep_max=module.PREP_MAX_DEFAULT,
            demand_rain=module.DEMAND_RAIN_DEFAULT, supply_rain=module.SUPPLY_RAIN_DEFAULT,
            nc_max=module.NC_MAX_DEFAULT)
        _check_wait_and_promises(result2, module)
        _check_batching(result2, module)
        print(f"PASS seed={seed} scenario={scenario.name} (NC=1==R10; batching/wait recomputed)")''',
    '''        result2 = module.run_scenario(
            scenario=scenario, seed=seed, n_riders=module.N_RIDERS, slack=module.SLACK,
            delta=1.0, alpha=0.10, m=module.M_DEFAULT, detour_cap=module.A_DETOUR_CAP_DEFAULT,
            eta_mode="dynamic", prep_max=module.PREP_MAX_DEFAULT,
            demand_rain=module.DEMAND_RAIN_DEFAULT, supply_rain=module.SUPPLY_RAIN_DEFAULT,
            nc_max=module.NC_MAX_DEFAULT,
            priority_fee=module.PRIORITY_FEE_DEFAULT, elasticity=module.DEMAND_ELASTICITY_DEFAULT)
        _check_wait_and_promises(result2, module)
        _check_pricing(result2, module)
        print(f"PASS seed={seed} scenario={scenario.name} (fee=5==R11; pricing/wait recomputed)")''')
rep('    parser = argparse.ArgumentParser(description="复现审查 R11 合单")\n'
    '    parser.add_argument("module", type=Path, help="r11_batching.py 路径")\n'
    '    parser.add_argument("--r10", type=Path, default=Path(__file__).with_name("r10_rain_elasticity.py"))',
    '    parser = argparse.ArgumentParser(description="复现审查 R12 价格内生化")\n'
    '    parser.add_argument("module", type=Path, help="r12_pricing.py 路径")\n'
    '    parser.add_argument("--r11", type=Path, default=Path(__file__).with_name("r11_batching.py"))')
rep('''    module = _load(args.module, "r11_batching_under_review")
    r10 = _load(args.r10, "r10_rain_elasticity_for_crosscheck")
    _check_manifest(module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(module, r10, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent nc1_r10=consistent batching=consistent")''',
    '''    module = _load(args.module, "r12_pricing_under_review")
    r11 = _load(args.r11, "r11_batching_for_crosscheck")
    _check_manifest(module)
    seeds = tuple(args.seeds or SEEDS)
    for seed in seeds:
        check_seed(module, r11, seed)
    print(f"PASS all seeds={len(seeds)} manifest=consistent fee5_r11=consistent pricing=consistent")''')
rep("def check_seed(module: Any, r10: Any, seed: int) -> None:",
    "def check_seed(module: Any, r11: Any, seed: int) -> None:")
rep('    scenario = next(s for s in r10.SCENARIOS if s.name == result["scenario"])',
    '    scenario = next(s for s in r11.SCENARIOS if s.name == result["scenario"])')

io.open("r12_reproduction_review.py", "w", encoding="utf-8").write(src)
print("review written, len =", len(src))
