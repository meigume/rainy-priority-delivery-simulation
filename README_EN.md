# Does paying for priority make food arrive faster?

[Interactive simulator in Chinese](https://meigume.github.io/rainy-priority-delivery-simulation/) · [中文](README.md) · [Full report in Chinese](docs/report.md)

Imagine a courier carrying two meals. You request priority, and the platform predicts a faster delivery. A few minutes later, another customer requests priority. How much of your original time saving survives?

This computational economics project compares the same synthetic orders, couriers and preparation times under different dispatch rules. In the interactive demo, use the two synchronized maps to follow one order. The left map uses flexible routing for everyone. The right map adds a priority policy. The fee affects accounting only. You can set the application rate independently.

## Findings

- **Routing matters.** In the original 1,800 paired scenarios, allowing all arrivals to be inserted into existing routes cut mean delivery time by 19.90 minutes relative to appending every order. Adding a priority requirement to flexible routing increased mean time by 1.67 minutes. These are equally weighted scenario means.
- **Averages hide long delays.** Replaying the original model, 3,009 of 5,155 approved requests arrived earlier than their counterparts under ordinary flexible routing. The median was 1.62 minutes earlier, but the mean was 18.58 minutes later. The model serves every order even after arrivals stop. A long tail of delayed orders drives the mean. [Order-level results](results/orders.csv)
- **Approval and delivery are separate outcomes.** In a second model, across 30 batches, limiting couriers to one open priority task reduced approvals from 233 to 150. Of these, 110 and 111 respectively arrived earlier than under ordinary routing. The approved groups differ. [Policy comparison](results/policies.csv)

The historical replay (R35) and browser experiments (R36–R38) use different synthetic environments. The second model includes a bounded queue per courier, uncertain preparation times and optional cancellations. Both models protect previously assigned regular orders in the basic priority rule. Earlier applicants lack the same protection, including those whose requests were declined. A separate rule extends the limit to all existing orders.

These results describe the simulated rules. They do not identify real platform effects, consumer welfare, optimal prices or profits.

## Run locally

Open `website/index.html` directly for the offline demo. For batch reproduction, use Python 3.13 and Node.js 20 or later. No third-party packages are required.

```bash
python -B run_simulation.py
python -B -m unittest discover -s tests
node tests/test_web.js
```

The first command rebuilds the street experiments and eight figures using the included historical replay. To also regenerate the 1,800 paired comparisons, run `python -B run_simulation.py --full --jobs 4`. Run in a clean checkout because derived files are rewritten.

## Explore the project

- [Historical replay](experiments/audit.py) reconstructs the initial forecast, route-specific forecast error and subsequent revisions.
- [Shared browser and batch engine](website/engine.js) runs the same dispatch logic in both environments.
- [Batch experiments](experiments/study.js) explore individual requests, alternative policies, refusals, customer patience, weather and capacity.
- [Figures](figures/) and [tables](results/) contain all main results, including zero approvals and adverse outcomes.
- [Archived research](archive/) preserves earlier experiments and their limitations.
