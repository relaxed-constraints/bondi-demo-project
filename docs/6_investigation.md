# Investigate performance

In [Analyse results](5_analysis.md), the single-field indexes gave us a
3.28× speedup over the baseline. Did **every query** benefit? And where
did the database client still spend most of its time?

Open [`notebooks/investigate_performance.ipynb`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/notebooks/investigate_performance.ipynb)
in VS Code. Choose **Select Kernel** and the project’s `.venv` environment.
The notebook runs independently and MongoDB can stay offline.

Follow the matching Markdown headings below. The code is already in the
notebook. Run each cell with **Shift+Enter** to investigate your own results.
If you haven't run the experiments, follow along with the saved outputs
for workload `fd00b8f2`. Your generated patterns, query IDs and timings may differ.

## Setup

Run the setup cell to import the [Yanex Results API](https://github.com/rueckstiess/yanex/blob/main/docs/results-api.md),
pandas and Matplotlib. It sets the figure resolution to 200 DPI and reuses
the strategy colours from [Analyse results](5_analysis.md#setup).

## 1. Select the three benchmarks

Use the same three runs as in the first notebook. The first cell finds
one completed benchmark for each strategy and prints its workload ID.

```python title="investigate_performance.ipynb — 1. Select the three benchmarks"
filters = {
    "project": "bondi-demo-project",
    "name": "3-benchmark-*",
    "status": "completed",
    # "ids": ["ba23a660", "75af067c", "9ea28dc6"],
}

benchmarks = yr.get_experiments(**filters)

order = ["baseline", "single", "compound"]
by_name = {}
for strategy in order:
    matches = [run for run in benchmarks if run.name == f"3-benchmark-{strategy}"]
    if len(matches) != 1:
        raise ValueError(f"Expected one {strategy} run. Check yanex list and the ids filter.")
    by_name[strategy] = matches[0]
    print(strategy, matches[0].id, "workload", matches[0].get_dependency("workload").id)
```

**Check that the three workload IDs match.** We'll compare queries by their
position in the saved workload. Query 6 in a different workload could have
an entirely different filter.

??? question "What if I ran the sweep more than once?"

    Run `yanex list` in your terminal. Uncomment the `"ids"` line in `filters`
    and enter the three **benchmark IDs** from one sweep. Rerun the cell
    and check the workload IDs again. See [Select the three benchmarks](5_analysis.md#1-select-the-three-benchmarks)
    for example output.

The second cell passes the same filters to `yr.compare()` and divides the
baseline median by each strategy's median workload time.

```python title="investigate_performance.ipynb — 1. Select the three benchmarks"
result = yr.compare(**filters, meta=["name"], params=["index_set"], metrics=["median_workload_ms"])
result = result.set_index("param:index_set").loc[order]

baseline_ms = result.loc["baseline", "metric:median_workload_ms"]
result["speedup"] = baseline_ms / result["metric:median_workload_ms"]
display(result.round(2))
```

In our sweep, `single` had the lowest median at 2,242.25 ms, followed by
`compound` at 3,243.71 ms and `baseline` at 7,352.50 ms. Before looking at
individual timings, would you expect the same ordering for most queries?

## 2. Explore query timings

### Read the individual measurements

The [benchmark script](4_benchmark.md) saved both summary metrics and a
file called `query_results.jsonl`. The metrics gave us one total per pass.
The file lets us see how each query contributed to that total.

```python title="investigate_performance.ipynb — 2. Explore query timings"
frames = []
for strategy in order:
    rows = by_name[strategy].load_artifact("query_results.jsonl")
    frame = pd.DataFrame(rows)
    frame["strategy"] = strategy
    frames.append(frame)

queries = pd.concat(frames, ignore_index=True)
display(queries.head())
```

`load_artifact()` reads the saved rows from each benchmark. We add a
`strategy` column so we can tell which run each row came from after
`pd.concat()` stacks the three tables. Look at the first five rows.

| Column | What it tells us |
| --- | --- |
| `repetition` | Which measured pass this execution belongs to |
| `query_id` | Which concrete query we ran |
| `pattern_id` | Which pattern generated that query |
| `elapsed_ms` | Client-side elapsed time, including fetching the results |
| `row_count` | How many documents the query returned |

### Check the counts

```python title="investigate_performance.ipynb — 2. Explore query timings"
counts = queries.groupby("strategy").agg(
    measurements=("elapsed_ms", "count"),
    repetitions=("repetition", "nunique"),
    queries=("query_id", "nunique"),
    patterns=("pattern_id", "nunique"),
)
display(counts.loc[order])
display(queries["status"].value_counts())
```

`groupby("strategy")` splits the table into three groups. Within each
group, `count` counts recorded times and `nunique` counts distinct values.
With the tutorial defaults, each strategy should have 5 patterns, 100
queries and 10 measured passes, giving **1,000 executions per strategy**.
The warm-up is excluded.

Check the output of `value_counts()` too. Our sweep recorded 3,000 successes.
If you see failures or unexpected counts, investigate them before comparing times.

### How long did a typical execution take?

```python title="investigate_performance.ipynb — 2. Explore query timings"
stats = queries.groupby("strategy")["elapsed_ms"].describe(percentiles=[0.5, 0.9, 0.95])
display(stats.loc[order].round(3))
```

This time `describe()` summarises all 1,000 individual executions per
strategy. Each query contributes ten measurements. Compare the median
(`50%`) with the time by which roughly 95% of executions finished (`95%`).

| Strategy | 50% (ms) | 90% (ms) | 95% (ms) |
| --- | ---: | ---: | ---: |
| baseline | 49.620 | 71.374 | 178.788 |
| single | 0.672 | 9.899 | 97.590 |
| compound | 0.931 | 63.467 | 165.297 |

Both indexed strategies had a median below 1 ms. Their 90th percentiles
tell a different story. Suppose we wanted queries to finish within **10 ms**.
How often would each strategy meet that target?

```python title="investigate_performance.ipynb — 2. Explore query timings"
fig, ax = plt.subplots(figsize=(7, 3.6), layout="constrained")
for strategy in order:
    values = queries.loc[queries["strategy"] == strategy, "elapsed_ms"]
    ax.ecdf(values, label=strategy, color=colors[strategy], linewidth=2)

ax.set(xscale="log", xlabel="Query time (ms)", ylabel="Fraction completed")
ax.grid(alpha=0.2)
ax.legend()
plt.show()
```

Matplotlib's `ecdf()` draws the *empirical cumulative distribution function*.
For any time on the horizontal axis, the curve gives the fraction of
executions that finished within that time. Each major step along the
logarithmic time axis multiplies the time by ten.

![Fraction of executions completed by each time threshold for the three strategies](images/query-ecdf.png)

Start at 10 ms (`10¹`) and read up to each curve. In our example, about
90% of single-field executions and 80% of compound executions finished
within that time. Could the remaining executions account for most of a pass?

## 3. Compare query patterns

### Retrieve the patterns

All three benchmarks depend on the same [workload experiment](3_workload.md).
We can follow that dependency from the baseline to recover the patterns
that generated our queries.

```python title="investigate_performance.ipynb — 3. Compare query patterns"
from bondi.mongodb import MongoQueryPattern

workload_exp = by_name["baseline"].get_dependency("workload")
rows = workload_exp.load_artifact("patterns.jsonl")
patterns = [MongoQueryPattern.from_dict(row) for row in rows]

for pattern_id, pattern in enumerate(patterns):
    print(pattern_id, pattern)
```

[`MongoQueryPattern.from_dict()`](https://relaxed-constraints.github.io/bondi/reference/mongodb/generation/#bondi.mongodb.MongoQueryPattern.from_dict)
reconstructs each pattern. `enumerate()` prints its position alongside it.
That position is the `pattern_id` in our measurements. Look at the filter
operators, sort fields and result limits. Which patterns might return many documents?

### How much time does each pattern contribute?

```python title="investigate_performance.ipynb — 3. Compare query patterns"
pattern_times = queries.pivot_table(
    index=["strategy", "repetition"],
    columns="pattern_id",
    values="elapsed_ms",
    aggfunc="sum",
)
mean_times = pattern_times.groupby("strategy").mean().loc[order]
display(mean_times.round(2))
```

[`pivot_table()`](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.pivot_table.html)
creates one row per strategy and measured pass, with one column per
pattern. Each cell sums the times for all queries from that pattern in
that pass. We then average the ten rows for each strategy.

??? question "Why use the mean when we used the median earlier?"

    We want to break a pass into parts. Add the five pattern means and
    you get the mean workload time. Adding five medians generally won't
    give the median workload time, because different patterns can have
    their middle observations in different passes.

The next cell expresses each contribution as a percentage of its
strategy's mean workload time.

```python title="investigate_performance.ipynb — 3. Compare query patterns"
shares = 100 * mean_times.div(mean_times.sum(axis=1), axis=0)
display(shares.round(2))
```

`sum(axis=1)` adds the pattern times across each row. `div(..., axis=0)`
matches each strategy to its own total when dividing. The percentages in
each row add up to 100% before rounding.

Run the final cell in this section. It draws two stacked bar charts,
using the same colour for each pattern in both panels.

![Mean milliseconds per pass on the left and percentage of time by pattern on the right](images/pattern-shares.png)

Follow pattern 3 in red. With single-field indexes its mean time **fell
from 3,545 ms to 2,186 ms** per pass, yet its share **rose from 48.50%
to 97.45%**. The other four patterns sped up so much that they accounted
for very little of the remaining time. Which pattern would you investigate
next in your own workload?

## 4. Match individual queries

A pattern can generate queries with very different filter values. To
answer our opening question, compare each query with itself across the
three strategies.

```python title="investigate_performance.ipynb — 4. Match individual queries"
paired = queries.pivot_table(
    index=["pattern_id", "query_id"],
    columns="strategy",
    values="elapsed_ms",
    aggfunc="median",
)[order]
display(paired.head())
```

This pivot table has one row per query and one column per strategy.
Each entry is the median of ten executions of that particular query.
The next cell compares each indexed column with the baseline. Summing
the comparison counts one for each row where the indexed median was lower.

```python title="investigate_performance.ipynb — 4. Match individual queries"
for strategy in ["single", "compound"]:
    faster = (paired[strategy] < paired["baseline"]).sum()
    print(f"{strategy}: {faster} of {len(paired)} query medians below baseline")
```

```text
single: 100 of 100 query medians below baseline
compound: 98 of 100 query medians below baseline
```

In this sweep, **every query had a lower median with single-field indexes**.
The count gives the same weight to a tiny improvement and a large one.
Run the next cell to see the size of the differences.

![Median times for each query under single-field and compound indexes plotted against baseline medians](images/paired-times.png)

Each point represents one query. Read its baseline median horizontally
and its indexed median vertically. Points below the dashed diagonal were
faster with indexes. Points above it were slower. Small differences near
the line could reflect timing noise.

Both axes are logarithmic, so the distance below the diagonal shows the
*relative* improvement. Which queries saved the most *milliseconds*?

```python title="investigate_performance.ipynb — 4. Match individual queries"
strategy = "single"
saved_ms = paired["baseline"] - paired[strategy]

print("Largest savings (ms)")
display(saved_ms.nlargest(5))
print("Smallest savings (ms)")
display(saved_ms.nsmallest(5))
```

`nlargest(5)` and `nsmallest(5)` show the two ends of the ranking. A
negative saving means the indexed median was higher. In our example,
query 6 from pattern 3 saved the most time with single-field indexes,
about 145 ms. Change `strategy` to `"compound"` and rerun this cell.
Do the same queries appear at the top and bottom?

## 5. Investigate a query pattern

### Choose a pattern from your results

We chose pattern 3 because it accounted for most of the indexed workload
time. Replace `3` with a pattern ID from your own table. You can also use
`shares.loc["single"].idxmax()` to find the largest share for `single`.

```python title="investigate_performance.ipynb — 5. Investigate a query pattern"
pattern_id = 3
print(patterns[pattern_id])
```

Our pattern filters on `Color` and `Model Year`, sorts by `Model Year`
and has no result limit. How much does the number of matching documents
vary as the filter values change?

```python title="investigate_performance.ipynb — 5. Investigate a query pattern"
subset = queries[queries["pattern_id"] == pattern_id]
pattern_results = subset.groupby(["strategy", "query_id"])[["elapsed_ms", "row_count"]].median()
display(pattern_results.loc["baseline"])
```

The first line selects measurements for the chosen pattern. We calculate
the median time and document count for each strategy and query, then
display just the baseline rows. Here are two rows from our example.

| Query ID | Median time (ms) | Documents returned |
| ---: | ---: | ---: |
| 56 | 49.38 | 22 |
| 6 | 949.54 | 188,953 |

### Inspect a concrete query

Pick a `query_id` from **your baseline table** and replace `6` in the
next cell. The ID refers to the query's position in the full workload,
even though the table only shows one pattern.

```python title="investigate_performance.ipynb — 5. Investigate a query pattern"
from bondi.workload import Workload

query_id = 6
workload = workload_exp.load_artifact("workload.jsonl", loader=Workload.load)
print(list(workload)[query_id].query)
```

Yanex passes the saved file to BONDI's [`Workload.load()`](https://relaxed-constraints.github.io/bondi/reference/queries/#bondi.workload.Workload.load).
We can inspect the exact query the benchmark ran without regenerating it.
Our query 6 excludes the colour code `LT BK` and accepts model years up to
and including 2026. Those conditions matched 188,953 documents.

### Compare result size with elapsed time

Run the last plotting cell. It uses `pattern_results` to draw one point
per query and strategy for the entire selected pattern. For large result
sets the horizontal axis uses a logarithmic scale above one document and
a linear scale near zero so empty results remain visible.

![Median query time against documents returned for pattern 3, with one colour per strategy](images/result-size.png)

In our example, queries returning the most documents also took the longest
under all three strategies. Do you see a similar relationship? If your
queries all return about the same number of documents, try another
`pattern_id`, rerun the section and pick a query ID from the updated table.

## 6. Design a follow-up experiment

Our client-side measurements include fetching the results. The plot alone
can't tell us how much time MongoDB spent locating documents or how much
the client spent receiving and decoding them. We'd need to inspect the
query plan to see which index MongoDB used.

Choose one observation from your results and make a prediction you could
test. Here's one possible follow-up for our workload.

- **Hypothesis.** Returning large result sets accounts for much of the time
  spent on pattern 3.
- **Change.** Create a second version of the workload with a limit of 100
  documents on queries from that pattern. Keep the filters, sort order,
  dataset and measurement settings fixed.
- **Prediction.** Queries that originally returned thousands of documents
  will show a larger drop in elapsed time than those returning fewer than 100.

Run all three strategies on each saved workload. A limit can also change
how MongoDB executes a query, so inspect the plans before attributing a
speedup to reduced data transfer alone.

If a different pattern stands out, you might test another index order.
If no pattern dominates, try several independently generated workloads
and see whether the ranking of strategies holds.

This completes the tutorial. You've followed a benchmark back to its saved
workload, inspected the queries that contributed to its timings and used
those measurements to design another experiment. To start your own project,
use [BONDI Empty Project](https://relaxed-constraints.github.io/bondi-empty-project/).
