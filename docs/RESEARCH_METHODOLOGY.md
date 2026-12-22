# Research methodology

The survey proposes joint evaluation of package capture, three-state eligibility, stock allocation and auditable handover. MediShare uses synthetic scenarios so it can evaluate the implementation without claiming a clinical or field result.

| Experiment | Dataset | Controls | Metrics |
| --- | --- | --- | --- |
| OCR | Six generated English labels with layout, blur and rotation differences | Fixed images and explicit annotations in `research/fixtures/annotations.json` | Exact field counts and percentages, date parser accuracy, character and word error rate, correction flag rate, measured latency |
| Eligibility | Fourteen manually specified cases covering expiry boundaries and missing or failed evidence | Fixed UTC evaluation date and policy thresholds | Decision accuracy, false PASS, false FAIL, incorrect HOLD, expiry alert precision, recall and F1 |
| Allocation | Twenty deterministic synthetic cases, four with 60 supply batches | Seed 2616 and identical stocks, requests and feasible pairs for each strategy | Eligible demand, fulfillment, fragments, violations, projected expiry failures and execution time |
| Audit and system | Five hundred in-memory synthetic events, twenty controlled changes and 100 serial liveness requests | Isolated copies, conventional list append baseline and in-process ASGI client | Tamper detection, verification time, hash and plain append time, API median, P95, throughput and failure rate |

The OCR fixtures record the printed ground truth and expected normalized candidate. An intentionally ambiguous date has an expected null candidate and counts as correct when ambiguity is retained. The correction flag is a pre-review quality signal. Authorized confirmation remains mandatory for every record.

The allocation experiment defines eligible demand as demand with at least one feasible pair. Fragmentation counts extra transfer lines beyond the first line per served request. Projected expiry failure is evaluated against the configured utilization and transit window. These cases use fixed data and a lightweight simulation. Wall-clock values vary by hardware and background load.

To reproduce the results, run `python -m app.research all` from the backend environment. To regenerate label fixtures, run `python -m app.research fixtures`. Image rendering fonts can differ across platforms, so use committed fixtures when comparing published measurements. The admin UI also persists experiment data and offers CSV and JSON download.

Neither the 14 rule cases nor the six label images provide statistically representative evidence of real-world accuracy. Audit timing excludes database and network latency. The baseline is an in-memory append control. External anchoring and real-world stock validation require separate study.
