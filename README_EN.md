# Will paying an extra ¥5 get your food delivered faster in the rain?

[**Twin-city simulator**](https://meigume.github.io/rainy-priority-delivery-simulation/?lang=en) · [**Dedicated delivery lab**](https://meigume.github.io/rainy-priority-delivery-simulation/?lang=en#dedicated) · [Research report](docs/report.md) · [Research background](docs/literature.md) · [中文](README.md) · [Download](https://github.com/meigume/rainy-priority-delivery-simulation/releases/latest)

**[Play six delivery games](https://meigume.github.io/rainy-priority-delivery-simulation/arcade/)** (Chinese) · [Rules and local multiplayer](docs/雨城游戏厅.md) · [Download the main branch with games](https://github.com/meigume/rainy-priority-delivery-simulation/archive/refs/heads/main.zip)

It’s pouring outside and you’re ordering dinner from your dorm room. At checkout, you can request priority delivery for an extra five yuan. You wonder, **“When would this same meal arrive if I skipped the upgrade?”**

In real life, the courier only delivers your meal once. On a computer, we can replay the same afternoon. Using synthetic orders, we ask three questions. How much time do paying customers save? Does anyone else have to wait longer? When couriers are scarce, should the platform keep selling priority?

> **The project in 30 seconds**
>
> I gave the same customers, restaurants and couriers the same rainy afternoon under different dispatch rules. A platform can move your order up the route or reserve a courier for your meal. Later orders can undo the first advantage. The second option leaves fewer couriers available for everyone else. In these simulations, whether a dedicated courier saves you time depends heavily on how the platform handles ordinary deliveries. Under one rule, people who requested the upgrade saved time while others waited longer. Under another, both groups waited longer.

Follow one order in the [twin-city simulator](https://meigume.github.io/rainy-priority-delivery-simulation/?lang=en) or explore 735 precomputed comparisons in the [dedicated delivery lab](https://meigume.github.io/rainy-priority-delivery-simulation/?lang=en#dedicated). Use **中文 / English** in the top right to switch languages without losing your settings or replay position. The full research report and the static figures below are in Chinese.

## If others can request priority, should I ask for it too?

Imagine you placed the 31st order in simulation batch 4. We keep your order time, restaurant, address and preparation time fixed. Only the priority requests change. When other customers can request priority, each has a 30% chance of doing so.

| Four scenarios for the same meal | Your wait |
|---|---:|
| Nobody requests priority | 24 min 15 sec |
| Only you request it | 24 min 15 sec |
| Others can request it, but you don’t | 30 min 15 sec |
| Others make the same choices, and you request it too | 25 min 30 sec |

Given everyone else’s choices, requesting priority saves you **4 min 45 sec**. Compared with a world where nobody requests it, you still wait **1 min 15 sec longer**. Both statements hold because they use different starting points.

One reason to request priority might be to win back some of the time you lost when other people got it. That pattern appeared in 18 of [330 comparisons](results/personal.csv). We reuse the same orders at different request rates, so these counts cannot tell us how often real customers would behave this way.

## How do you replay an afternoon?

Build a city on a computer, then make a copy. The couriers start in the same places. Each customer orders from the same restaurant at the same time, and the kitchen finishes each meal at the same moment in both cities. We change the rule we want to study. Once the deliveries are over, we match orders by ID across the two cities.

If your food takes 40 minutes under ordinary delivery and 35 minutes when priority is available, we record a saving of 5 minutes. Economists call this **counterfactual analysis**. The four scenarios above go one step further. By changing your request while holding everyone else’s choices fixed, we can separate the effect of your decision from theirs.

The dispatch system has limited information. In the dedicated delivery experiment, it expects food to take 10 minutes to prepare. Under the usual settings, actual preparation takes 4 to 16 minutes. Couriers who arrive early have to wait, and the platform cannot see where the next order will come from five minutes later.

### What does the extra ¥5 buy?

| Service | How your food travels | What can happen next |
|---|---|---|
| Ordinary shared delivery | A courier can pick up and drop off several meals along the way. | New orders can change the route. |
| Priority on a shared route | The platform tries to give your meal an earlier spot. | A later request can change the sequence again. |
| Dedicated delivery | The courier finishes existing jobs, then picks up and delivers your meal alone. | From approval until delivery or cancellation, the courier cannot take new jobs. |

Suppose moving your order up saves you 10 minutes but makes two people wait 8 extra minutes each. Together, the three of you wait 6 minutes longer. You might overlook the delay to others when you decide whether to pay. Economists call this an **externality**. Reserving a courier also has an **opportunity cost**. A new order nearby loses the chance to travel with that courier along the way.

The three of you may value time differently. If you’re about to catch a train, those 10 minutes could matter a great deal. Adding up minutes alone cannot tell us whether the group as a whole is better off.

### How does the platform choose a courier?

Consider a simple example. Courier A is near the restaurant and can deliver in 20 minutes, but the orders already on A’s route would incur 25 extra minutes of waiting in total. Courier B is idle and can deliver in 28 minutes without delaying anyone else.

- **Fastest for the new order** picks A. You get your meal 8 minutes sooner.
- **Minimize total time across the fleet** picks B. Choosing A adds 45 minutes of waiting across all orders. Choosing B adds 28.
- **Allow local reordering** also tries swapping adjacent pickups and drop-offs to save more time. The courier keeps heading toward the current first stop.

The dedicated delivery experiment combines these three methods with different weather conditions, demand levels and fleet sizes. We repeat each comparison on 20 randomly generated batches of orders so that one unusual afternoon cannot determine the result.

The project uses three models. The **original model** traces what happened to predicted savings. The **twin-city simulator** shows how other people’s decisions affect one order. The **dedicated delivery lab** measures the benefits and costs of reserving couriers. Their [assumptions differ](docs/protocol.md), so we compare outcomes within each model.

## Why does the effect of dedicated delivery reverse when dispatch changes?

Open the [dedicated delivery lab](https://meigume.github.io/rainy-priority-delivery-simulation/?lang=en#dedicated). Keep the defaults of heavy rain, 30% extra peak demand, 24 couriers and dedicated delivery. Change the dispatch method from **Fleet-wide time** to **Fastest new order**.

| Compared with ordinary delivery under the same dispatch rule | Customers who requested priority | Other customers | At least 5 minutes earlier, out of 900 purchases |
|---|---:|---:|---:|
| Minimize total time across the fleet | 11.12 min later | 7.24 min later | 60 |
| Fastest for the new order | 25.18 min earlier | 13.70 min later | 354 |

When the newest order comes first, you have an advantage the moment you order. Minutes later, yours is an older order that can keep getting pushed back. A dedicated courier protects your place. In this scenario, customers who requested dedicated delivery saved 25.18 minutes on average. Yet only 389 of the 900 meals arrived earlier, including 354 that arrived at least 5 minutes earlier. Large savings on a few orders pulled up the average.

When dispatch accounts for the whole fleet, ordinary shared delivery already works much better. With the same 24 couriers, changing the dispatch rule cut the average wait for ordinary delivery from 85.94 to 40.99 minutes across all orders. Reserving couriers then left fewer chances to combine trips. With dedicated service available, the average wait rose to 49.22 minutes. [Full analysis](docs/report.md) · [Dedicated delivery model and parameters](docs/frontier.md)

![Minutes saved by customers who requested priority and those who did not, by fleet size and dispatch rule](figures/frontier.svg)

**What does rain change?** With 24 couriers, fleet-wide dispatch and peak demand, customers who requested dedicated delivery waited 0.04 minutes longer than under ordinary delivery in dry weather. Increasing travel times by 55% widened the gap to 2.56 minutes. Raising demand by another 30% brought it to 11.12 minutes. We vary travel time and demand separately. Both changes are assumptions in the experiment.

## Does a faster forecast mean an earlier delivery?

Open the [twin-city simulator](https://meigume.github.io/rainy-priority-delivery-simulation/?lang=en) with the default seed of 42. Press play and watch the couriers on both maps. Select an approved request, jump to the moment the order came in and compare the initial forecast with the actual delivery. Then switch map B to **Priority cap** and follow the same order again.

The simulation runs in your browser. Each rainfall setting represents an assumed travel time. Changing the fee affects the bill, while a separate control sets how often people request priority. To run it offline, download the project and open [website/index.html](website/index.html).

To isolate the value of priority, first give ordinary delivery a chance to optimize routes. In the original model, new orders initially went to the end of the route. Letting priority requests move ahead cut the average wait across all orders by 5.78 minutes. Letting **every** order use flexible routing saved 19.90 minutes against the same starting point. Adding priority rules on top of flexible routing then increased the average wait by 1.67 minutes. [Original comparisons](archive/versions/r34/analysis_main_v1/descriptive_all_worlds.csv)

Across 1,800 comparisons in the original model, the platform approved 5,155 of 25,932 priority requests. At approval, it predicted an average saving of 6.38 minutes. Compared with ordinary delivery using flexible routes, **58.37% of approved orders actually arrived earlier**. The median order arrived 1.62 minutes earlier, yet the average was 18.58 minutes later.

![Predicted and realized time savings for approved requests](figures/figure5.svg)

How can both be true? Later orders keep changing the route. The original model limits how much each adjustment can delay existing ordinary orders. Customers who have already requested priority lack that same protection. Every order must eventually be delivered, so delays can accumulate. Among approved orders, 576 arrived more than an hour later than under ordinary delivery.

[Follow one extreme delay](docs/r35.md) · [Download the order-level comparisons](results/orders.csv)

## What happens if the platform sells less priority?

Back in the twin-city model, we tested several limits on shared-route priority using the same 30 batches and 571 requests.

| Platform rule | Approvals | Approved orders that arrived earlier | Extra wait per order across all customers vs. ordinary delivery |
|---|---:|---:|---:|
| Basic priority | 233 | 110 | 3.25 min |
| One active priority order per courier | 150 | 111 | 1.26 min |
| Require an idle courier, a forecast saving of at least 3 minutes and protection for existing ordinary orders | 20 | 17 | 0.19 min |

The cap cut approvals by 83, yet one more approved order arrived earlier. Under the stricter rule, 17 of the 20 approved orders arrived earlier, but most people who requested the service couldn’t get it. The rules also select different customers. To evaluate a rule, look at how many people can buy priority, how many actually get faster delivery and how long everyone else waits.

![Changes in waiting time for both customer groups and in total courier working time under different rules](figures/figure7.svg)

For dedicated delivery, we separately tested three conditions for pausing sales.

1. **Available capacity.** Fewer than 30% of couriers are idle.
2. **The customer’s wait.** Finishing existing jobs would add more than 5 minutes compared with sending the same courier straight to the pickup with no other jobs.
3. **The fleet’s total time.** Compared with ordinary dispatch, reserving the courier would add more than 15 minutes of waiting across all currently known orders.

The last rule appears to account for everyone, but it can miss **the customer who orders five minutes from now**. Reserving an idle courier for you might leave every current order on schedule. The next order may then need a courier from much farther away. [Compare the three rules](results/summary.csv)

## Two more ways the numbers can mislead

**If the order was on time, was the upgrade worth it?** Suppose the platform promises delivery within 50 minutes. Your dedicated courier arrives in 45 minutes. Ordinary delivery would have taken 40. The platform kept its promise, but you waited an extra 5 minutes. In the 24-courier experiment with fleet-wide dispatch, none of the 900 purchases triggered a refund. Only 60 saved at least 5 minutes. Fees averaged ¥225 per batch, leaving ¥32.77 after the couriers’ share and the cost of extra distance. Expenses such as base pay are missing, so this balance cannot tell us the platform’s profit.

**What about customers who give up and cancel?** When the people waiting longest leave first, the average wait among completed orders can fall. Keep heavy rain, 30% extra peak demand and 24 couriers, but favor the newest order and allow cancellations. Ordinary delivery averaged 66.5 cancellations per batch. Offering dedicated delivery brought that down to 56. If each cancellation counts as a loss of 30 minutes, offering dedicated delivery costs an extra 2.98 minutes per order across all requests. At 120 minutes per cancellation, it saves 2.40 minutes. The conclusion depends on how costly it is to miss a meal.

## What can we learn from this?

To evaluate priority delivery, ask three questions. **How well does ordinary delivery already work? Who saves time and who waits longer? How many people can’t get the upgrade or cancel their orders altogether?** These questions explain more of the results than the advertised time saving alone.

All orders and couriers are synthetic. We set the probability of requesting priority in advance, and price affects only the accounts. The experiments show when these patterns can arise. They cannot establish how a real platform performs, how much customers would pay or whether a platform deliberately makes ordinary delivery worse.

[Full research report](docs/report.md) · [Economics and related research](docs/literature.md) · [Reproduction and checks](docs/validation.md)

## Run the experiments locally

Use Python 3.13 and Node.js 20 or later. No third-party packages are required. Run this command from the repository root.

```bash
python -B run_simulation.py
```

This reruns the neighborhood experiments and generates nine figures using the included historical replay and dedicated delivery results. Add `--dedicated` to recompute the dedicated delivery experiments and website data. To rerun all three models, use the following command.

```bash
python -B run_simulation.py --full --jobs 4
```

Both commands update files in `results/` and `figures/`. Use a clean working copy. The [verification guide](docs/validation.md) describes the checks.

Run the automated tests from the repository root.

```bash
python -B -m unittest discover -s tests -p "*.py"
node tests/test_web.js
node tests/test_lab.js
```

For an optional browser check, run `node tests/test_i18n.js` with Chrome and Playwright installed. It checks language switching, replay state, screen widths and the lab results in both languages.

## Find your way around the repository

| What you want to explore | Start here |
|---|---|
| Model assumptions and measures | [Experimental design](docs/protocol.md) · [References](docs/references.md) |
| Dispatch, maps and replay | [Website](website/) · [Shared simulation engine](website/engine.js) |
| R35 · Where the predicted time saving went | [Code](experiments/audit.py) · [Summary](results/audit.json) · [Order history](results/trace.csv) |
| R36 · Individual choices | [Four counterfactuals](results/personal.csv) |
| R37 · Policy comparisons | [Results by batch](results/policies.csv) · [Threshold sensitivity](results/sensitivity.csv) |
| R38 · Weather and fleet size | [Stress tests](results/stress.csv) |
| R39 · Dedicated delivery, dispatch and sales restrictions | [Methods](docs/frontier.md) · [Model](sim/model.py) · [Results by batch](results/frontier.csv) · [Summary](results/summary.csv) |
| How the dedicated delivery model evolved | [Version history](sim/VERSIONS.md) · [Related research](docs/literature.md) |
| Reproduction and checks | [Experiment scripts](experiments/) · [Tests](tests/) · [Figures](figures/) |
| Earlier work, failed cases and version history | [Original V1–R34](archive/README.md) |

The archive preserves earlier work as written. Its conclusions apply to the assumptions of each version. See the [research report](docs/report.md) for the current definitions and corrections.

## License

This project is licensed under the [MIT License](LICENSE). Copyright (c) 2026 meigume.
