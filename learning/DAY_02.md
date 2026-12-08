# Day 2 · Ingestion, history and workspace ownership

A planner needs to distinguish observed sales, operating inputs, and simulated demo values before interpreting any forecast. Day 2 provides that boundary. A sell-through history might undercount demand during stockouts. A missing observation has no recorded quantity, while a reported zero is a recorded observation.

## Worked example

A series contains 0 units on January 1 and 9 units on January 3. The inclusive span is three calendar days. Subtracting the two observations leaves one missing date. The chart breaks the line at January 2. Total observed units equal 9 and the series contains one recorded zero-sales day.

## Data flow

```mermaid
flowchart LR
  U[Data page] -->|CSV or demo| A[FastAPI workspace routes]
  A --> V[Bounded read and schema validation]
  V --> S[In-memory workspace store]
  S -->|Summary and selected series| C[Historical chart and preview]
  S -->|Cookie and ID ownership check| S
```

[Data.tsx](../frontend/src/pages/Data.tsx) submits files as multipart field values. [workspaces.py](../backend/app/api/workspaces.py) enforces the input envelope and checks the origin. [sales.py](../backend/app/services/sales.py) parses the CSV, validates row types and unique business keys, and groups and sorts observations. A rejected file reports specific logical record line numbers and leaves the previous workspace in place. [The store](../backend/app/services/workspaces.py) installs a successful replacement in one synchronous operation. [SalesHistory.tsx](../frontend/src/components/SalesHistory.tsx) fetches the selected series and renders the chart, sales preview and operating inputs.

## Sources and tradeoffs

The synthetic generator shares the upload validator and uses seed 42. This keeps the data path reproducible and exercises weekly seasonality, trend, spikes, and intermittent demand without using restricted sales files. The [data dictionary](../data/README.md) describes how to use the local M5 wide-to-long preprocessor when access is available. It uses item/store and calendar/price keys with explicit join cardinality. It samples by training-period selling volume before looking at the final 56 days.

In-memory state is fast and simple for one worker. It expires after one hour, and restarts can clear it. Access requires a random workspace ID and an independent HttpOnly session cookie. Session storage keeps only the active workspace ID so ordinary route navigation and reload work. Storage, file size, valid row count and concurrent upload caps bound resource use. Data is ephemeral and should be non-confidential.

## Verification and practice

[Backend tests](../backend/tests/test_workspaces.py) exercise invalid dates, duplicate keys, missing observations, operations matching, upload limits, TTL and cross-session access. [M5 fixture tests](../backend/tests/test_m5.py) check reproducibility and duplicate price keys. [Browser tests](../frontend/tests/browser/data.spec.ts) exercise demo, upload, template download, navigation, reload, reset and isolation.

**Interview question.** Why does the UI need both a workspace ID and the session cookie? The ID selects the resource. The cookie proves that the same browser session created it. A guessed or copied ID alone receives the same 404 response as an expired ID.

**Exercise.** Download the sales template, delete a middle observation from a three-day series, and upload it. Verify the chart gap and then upload a version with that date present and zero units. Compare the counters.

[Python csv](https://docs.python.org/3/library/csv.html) · [M5 methods](https://github.com/Mcompetitions/M5-methods)
