# Analytical methodology

## Purpose and unit of analysis

The dashboard supports investigation of delivery service areas using four related dimensions: order demand, delivery cost, operational performance, and overlapping vendor coverage.

A single geographical cell can be served by several vendors. A vendor can serve many cells and have more than one service polygon. Aggregation therefore retains the vendor and other filtering dimensions; geographically nearby orders are not automatically treated as operationally interchangeable.

The output is evidence for a business review. Historical performance does not by itself establish the outcome of moving an area to another vendor, changing capacity, or reducing coverage.

## Cost per order

For the selected orders, let `known_cost` mean that delivery cost is available:

```text
CPO = sum(delivery_cost for known_cost orders)
      / count(known_cost orders)
```

An order with unknown cost remains in the total order count but is excluded from the CPO denominator. Unknown cost is not replaced with zero.

The companion completeness measure is:

```text
Cost availability (%) = 100 × count(known_cost orders) / count(all selected orders)
```

These two measures answer different questions. Cost availability indicates how much of the selected order population supports the cost calculation. It is not a delivery service-level measure.

All public-demo costs use arbitrary demo units. They do not represent a currency, price estimate, or conversion of company financial data.

## Additive numerators and denominators

The aggregate layer stores counts and sums so that the query layer can regroup records correctly.

Consider two fictional groups:

| Group | Known-cost orders | Total delivery cost | CPO |
|---|---:|---:|---:|
| A | 10 | 50 demo units | 5 |
| B | 90 | 900 demo units | 10 |

The combined CPO is `(50 + 900) / (10 + 90) = 9.5`. Taking the simple average of `5` and `10` would give `7.5`, which assigns the small and large groups equal weight.

Delivery time, ground distance, and timing components follow the same sum/count approach over their valid observations. Counts used for different metrics may differ when data is missing.

## Geospatial aggregation

The original system derives several H3 resolutions from its most detailed trusted H3 source. The public demo generates valid resolution-9 cells and derives their resolution-8 and resolution-7 parents.

| Resolution | Demonstration use |
|---|---|
| H3 7 | Broad geographical comparison |
| H3 8 | Intermediate geographical analysis |
| H3 9 | More detailed local comparison |

Every order is assigned to one cell at each displayed resolution. Changing the resolution changes the grouping, while preserving the total selected orders and additive measures where mapping is complete.

The service polygons shown by the runnable demo are invented areas. Their overlap demonstrates how a map can provide context for a service-boundary review. It does not identify a real alternative vendor or estimate the effect of reassignment.

## Distance analysis

Distance buckets group orders by ground distance. CPO by bucket helps users compare the observed cost profile across the selected distances.

Order share and cost share are calculated separately:

```text
Order share (%) = 100 × bucket orders / orders across displayed buckets
Cost share (%) = 100 × bucket known delivery cost / known delivery cost across displayed buckets
```

When cost completeness varies across buckets, cost-share interpretation should take that into account. A high cost share also does not establish that the business should remove that area: order demand, alternative coverage, capacity, and service performance matter to the decision.

## Performance and polygon comparison

The public app displays delivery time and fictional T1–T4 components, alongside cost and distance. Times are in minutes and ground distances are in meters. These generated timings demonstrate the charts and calculations; they do not encode production event definitions or business-line policies.

The polygon scatter compares average cost and delivery time, with order volume and polygon class supplying additional context. It is an exploratory view. It is not an optimization algorithm, a causal estimate, or a forecast of savings.

## Validation before publication

The pipeline validates the synthetic generation before making it current:

- There must be a nonempty order dataset with unique order identifiers.
- H3 cells and their derived parents must be valid and consistent.
- Aggregate order counts, known-cost counts, and cost sums must reconcile to their expected fact totals.
- The manifest records the generation metadata and validation information.

These checks address concrete data-contract risks. They do not certify every possible business interpretation, and the synthetic demo is not evidence of production latency or savings.

## Visual provenance

The runnable application uses fully synthetic records and service areas. The case-study cover intentionally includes an original dashboard map with numerical cost values hidden, alongside a synthetic scatter plot. The original map still shows actual geography and relative spatial patterns; it is not labeled as synthetic. Further detail is in [publishing notes](publishing-notes.md).
