# Day 4 · Inventory policy and simulation

A forecast describes sales on future days. A purchase order must cover the period before it can be received and the interval before the next review. StockPilot calculates a periodic-review target for that whole period.

## Protection demand and allocation

For lead time (L) and review interval (R), a protection path contains (L+R) days. Inventory position is on hand plus outstanding inbound. The simulator uses lost sales, so unmet units leave the system rather than becoming backorders.

The order-up-to target is the empirical quantile of cumulative path demand at the requested service level. Safety stock is the positive difference between that quantile and mean protection demand. For protection totals of 8, 12, 13, 20, and 24 units, the nearest-rank 80th percentile is 20. With 10 units on hand and 2 inbound, inventory position is 12 and the desired order is 8. The optimizer may allocate fewer units when constraints bind.

[`demand.py`](../backend/app/inventory/demand.py) builds out-of-sample seasonal errors by comparing each observed date to the same weekday one week earlier. It draws seven-day blocks from the most recent 180 days when enough consecutive residuals exist. Blocks preserve within-week dependence. The app samples series independently and uses the matched model median or a seasonal point forecast as the center. Short histories use individual residuals or a zero-residual path, with the method identified in the response.

[`allocation.py`](../backend/app/inventory/allocation.py) gives CP-SAT an integer quantity and order indicator for each series. A shared budget covers both unit purchases and fixed order charges. A second constraint limits the total receiving volume of the order batch. Positive unit costs and volumes round upward, capacities round downward. The solver minimizes average scenario shortage penalty, an excess carrying-cost proxy, and fixed order charges. The shortage proxy treats the protection period as a total. It cannot identify every stockout that occurs before a receipt. The response reports actual solver status, the objective and bound when available, and service projections against target. The fallback has its own status and obeys the same hard limits.

## Event ledger

[`simulation.py`](../backend/app/inventory/simulation.py) takes an initial state, planned receipts, a demand path and a policy. Each day it receives dated arrivals, serves the available demand, charges end-of-day holding and lost sales, and then reviews orders. An order placed at the end of day 1 with lead time 2 arrives at the start of day 3. With 10 on hand and demand of 12, the system serves 10, loses 2, and ends at zero. Tests verify both cases.

The seasonal policy orders to a seasonal point target with zero extra safety stock. The probabilistic policy uses the service quantile of sampled protection demand. Both replay policies share the same feasible ranking allocator, budget, receiving bound, initial state and actual path. The standalone purchase recommendation uses CP-SAT. Separate allocation rules would confound a benchmark of the two inventory policies.

The simulator observes fulfilled sales and cannot read the future path. Fill rate is fulfilled units divided by demanded units. Cycle service counts completed review intervals without shortage. Initial and terminal partial intervals are excluded. Stockout series-days count each SKU/location-day with lost units. Initial deliveries may make actual daily receiving exceed the order-batch limit. The simulator reports those violations.

Historical replay uses the last 28 observed days as demand and the supplied inventory state as assumed initial conditions. Prospective comparison draws matched random paths. Neither mode measures realized business savings.
