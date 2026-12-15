# Benchmark indexes

We have a collection of electric vehicle registrations and a saved workload
of 100 queries. **Which index set lets us run this workload fastest?**

We'll use BONDI to replace the indexes on our collection and measure query
execution times. We'll also learn how to run a **parameter sweep** with
Yanex. One command will run the same experiment script three times, each
time with a different indexing strategy.

## Files used in this chapter

| File | Responsibility |
| --- | --- |
| [`experiments/configs/benchmark.yaml`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/experiments/configs/benchmark.yaml) | Defines the candidate index sets and measurement settings |
| [`src/bondi_demo/benchmark.py`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/src/bondi_demo/benchmark.py) | Implements the measurement procedure shared by all strategies |
| [`experiments/benchmark.py`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/experiments/benchmark.py) | Retrieves the inputs, applies one index set, calls the benchmark function and records the results |

The implementation is complete. Open the files in your editor and follow
the numbered excerpts below. You can leave all three files unchanged
until the optional exercise. When you're ready to execute the comparison,
[run the parameter sweep](#run-the-parameter-sweep).

## Design the comparison

Imagine that we regenerate our queries for each index set. If the second
run finishes faster, did the indexes help, or did we happen to generate
easier queries? To rule out that explanation, we'll give every run the
**same saved workload** from [Generate workloads](3_workload.md).

| What we vary | What we keep fixed |
| --- | --- |
| Index set (baseline, single-field or compound) | MongoDB deployment, collection contents, queries and measurement procedure |

Here's what happens **within one experiment**.

```mermaid
flowchart LR
    A[Apply indexes] --> B["Warm up<br/>1 pass"]
    B --> C["Measure<br/>10 passes"]
    C --> D["Save 1,000<br/>query measurements"]
    D --> E[Summarise]
```

As discussed in the [Overview](1_overview.md#measuring-performance), we
measure **client-side elapsed time**. For each query, we include the time
to fetch its results. We exclude index construction and the warm-up pass.

??? question "Why warm up the database?"

    The first pass may bring data and index pages into memory and populate
    the query plan cache. We want to measure repeated use of the workload,
    so we give each strategy one unmeasured pass before collecting timings.

    One pass doesn't guarantee identical cache conditions. Earlier runs on
    the same server can still influence later ones. If we wanted to study
    performance immediately after a restart, we'd need a different procedure.

## Configure the benchmark

Start with `experiments/configs/benchmark.yaml`. The `indexes` mapping
defines all the candidates. The `index_set` parameter selects one for the
current run. We'll override that selection from the command line.

```yaml title="experiments/configs/benchmark.yaml" linenums="1"
# default index set to use from below
index_set: "baseline"

# Each scenario lists BONDI definitions for the prepared collection.
# fields is shorthand for an ascending FieldIndex, including names with spaces.
indexes:
  baseline: []
  single:
    - fields: [City]
    - fields: [Model Year]
    - fields: [Make]
    - fields: [State]
    - fields: [Color]
  compound:
    - fields: [Make, Model Year]
    - fields: [City, Color, Model Year]
    - fields: [State, Color]
    - fields: [Make, City]
```

The **baseline** is an empty list. MongoDB keeps the default `_id` index
in every configuration.

Compare lines 10–11 with line 15. Under `single`, `Model Year` and `Make`
appear in separate list entries, so MongoDB builds two independent indexes
for those fields. Under `compound`, one entry lists both fields. The
resulting index orders entries by make and then by model year within each make.

!!! question "Predict the effect of field order"

    Recall the [query for Teslas with a model year after 2021](1_overview.md).
    Which field has an equality condition? Which has a range condition?
    Would you expect the same index to help if we asked for all vehicles
    newer than 2021, regardless of make?

??? tip "How do I specify an index direction?"

    The `fields` shorthand creates an ascending [`FieldIndex`](https://relaxed-constraints.github.io/bondi/reference/indexes/#bondi.FieldIndex).
    For example, `fields: [Make, Model Year]` is equivalent to
    `keys: [[Make, 1], [Model Year, 1]]`. Use `-1` for descending order.
    See [BONDI index definitions](https://relaxed-constraints.github.io/bondi/indexes/)
    for native options and [MongoDB indexes](https://www.mongodb.com/docs/manual/indexes/)
    for background on how MongoDB uses indexes.

The last three settings apply to every strategy. The timeout is per query.

```yaml title="experiments/configs/benchmark.yaml" linenums="20"
warmups: 1
repetitions: 10
timeout_seconds: 60
```

## Walk through the reusable benchmark function

Open `src/bondi_demo/benchmark.py`. In the previous chapter we shared a
generator between a notebook and a script. Here we have another reason
to write a reusable function. We want every strategy to go through the
**same measurement procedure**. For example, if we change how we handle
timeouts, one edit applies to every configuration.

### What goes in and what comes back?

```python title="src/bondi_demo/benchmark.py" linenums="8"
def benchmark_workload(
    connection: MongoConnection,
    workload: Workload,
    *,
    warmups: int = 1,
    repetitions: int = 10,
    timeout_seconds: float = 60,
    verbose: bool = False,
) -> list[dict]:
```

[`benchmark_workload()`](reference.md#bondi_demo.benchmark.benchmark_workload)
receives connection settings, a workload and the measurement parameters.
It returns a list of dictionaries, one per measured query execution.
The caller decides which indexes to install and where to save the results.
The measurement function can run independently of Yanex.

### Create a MongoDB executor

In [Generate workloads](3_workload.md#sample-documents-and-infer-a-schema),
we used `MongoExecutor.run()` to execute one aggregation query and collect
the sampled documents. Here we'll use `run_workload()` to execute a whole
pass and record timings without retaining the returned documents.

```python title="src/bondi_demo/benchmark.py" linenums="46"
with MongoExecutor.from_connection(
    connection,
    concurrency=1,
    continue_on_error=True,
    timeout_seconds=timeout_seconds,
) as executor:
```

BONDI's [`MongoExecutor.from_connection()`](https://relaxed-constraints.github.io/bondi/reference/mongodb/executors/#bondi.mongodb.MongoExecutor.from_connection)
creates an [executor](https://relaxed-constraints.github.io/bondi/reference/mongodb/executors/#bondi.mongodb.MongoExecutor)
that runs queries and reports their outcomes. The `with` block manages its
lifetime and closes it when we're finished.

- `concurrency=1` runs one query at a time. Each query finishes before the next begins.
- `continue_on_error=True` lets us collect outcomes for later queries even if one fails.
- `timeout_seconds` sets the per-query timeout to 60 seconds in this experiment.

### Run the warm-up

```python title="src/bondi_demo/benchmark.py" linenums="52"
# Execute warm-up passes
for w in range(warmups):
    if verbose:
        print(f"> Executing warm-up pass {w + 1}/{warmups}")
    results = executor.run_workload(workload)
    if any(result.error is not None for result in results):
        raise RuntimeError("Warm-up query failed; check the workload and database")
```

[`run_workload()`](https://relaxed-constraints.github.io/bondi/reference/mongodb/executors/#bondi.mongodb.MongoExecutor.run_workload)
executes the saved queries and returns a result for each one. By default,
BONDI fetches all the matching documents the query returns and discards
them after counting them. This lets us measure the cost of retrieving
results without retaining every vehicle record in memory.

A failed warm-up stops the experiment. Otherwise we discard these timings
and reuse the executor for the measured passes.

### Collect the measurements

```python title="src/bondi_demo/benchmark.py" linenums="60"
    # Execute measured repetitions
    for repetition in range(repetitions):
        if verbose:
            print(f"> Executing repetition {repetition + 1}/{repetitions}")

        results = executor.run_workload(workload)
        for query_id, (entry, result) in enumerate(zip(workload, results)):
            rows.append(
                {
                    "repetition": repetition,
                    "query_id": query_id,
                    "pattern_id": entry.pattern_id,
                    "elapsed_ms": result.elapsed_ms,
                    "row_count": result.row_count,
                    "status": result.status,
                    "error": str(result.error) if result.error else None,
                }
            )

return rows
```

The outer loop repeats the workload. Inside it, `zip(workload, results)`
pairs each original query with its outcome. This lets us connect each
timing to both a particular query and its pattern.

For example, here are three **illustrative** rows from a successful run,
with times in milliseconds and the error column omitted.

| `repetition` | `query_id` | `pattern_id` | `elapsed_ms` | `row_count` | `status` |
| ---: | ---: | ---: | ---: | ---: | --- |
| 0 | 0 | 2 | 12.4 | 16 | success |
| 0 | 1 | 4 | 51.8 | 302 | success |
| 1 | 0 | 2 | 11.9 | 16 | success |

The first and third rows describe the same query on different passes.
We can use `query_id` to follow it across index sets, `pattern_id` to
group similar queries and `row_count` to investigate whether larger
results tend to take longer to fetch.

## Walk through the experiment script

Switch to `experiments/benchmark.py`. This file handles the parts of the
experiment that depend on Yanex and the chosen indexing strategy.

### Retrieve the workload and the dataset manifest

```python title="experiments/benchmark.py" linenums="14"
yanex.assert_dependency("workload.py", "workload")

# Next we load the workload and dataset manifest
# Yanex will search through the dependency chain for the required artifacts
workload = yanex.load_artifact("workload.jsonl", loader=Workload.load)
manifest = yanex.load_artifact("dataset_manifest.json")

database, collection = manifest["namespace"].split(".", 1)
connection = MongoConnection(manifest["uri"])
```

Why can we load two artifacts when we only declared one dependency?
The workload run has a dependency of its own. Yanex follows that chain
to find the dataset manifest. This is a **transitive dependency**.

```mermaid
flowchart LR
    A[Prepare data] --> B[Generate workloads]
    B --> C[Benchmark indexes]
    A -. "dataset_manifest.json" .-> C
    B -. "workload.jsonl" .-> C
```

The solid arrows show the experiment dependencies. The dashed arrows
show which run supplied each file. [`Workload.load`](https://relaxed-constraints.github.io/bondi/reference/queries/#bondi.workload.Workload.load)
restores the queries. The manifest tells us where to connect. We still
need the original collection to be available and unchanged.

### Select and apply the indexes

```python title="experiments/benchmark.py" linenums="24"
params = yanex.get_params()
strategies = params["indexes"]
index_set = params.get("index_set")
if index_set not in strategies:
    problem = "Missing index_set" if index_set is None else f"Unknown index set '{index_set}'"
    raise ValueError(f"{problem}. Available index sets: {', '.join(strategies)}")

# Bind the selected definitions to the collection recorded by preparation.
definitions = strategies[index_set]
indexes = IndexSet.from_dict({collection: definitions})
yanex.save_artifact(indexes, "indexes.json", saver=IndexSet.save)
```

Suppose `index_set` is `compound`. The script looks up the four compound
index definitions, then associates them with the collection named in the
manifest. If the selection is missing or unknown, the script lists the
strategies defined in the YAML file before it changes any indexes.
[`IndexSet.from_dict()`](https://relaxed-constraints.github.io/bondi/reference/indexes/#bondi.IndexSet.from_dict)
converts this mapping into a BONDI index set.
[`IndexSet.save()`](https://relaxed-constraints.github.io/bondi/reference/indexes/#bondi.IndexSet.save)
records the requested definitions before we change the database.

```python title="experiments/benchmark.py" linenums="37"
names = create_indexes(connection, database=database, indexes=indexes, replace=True)
yanex.save_artifact(names, "index_names.json")
print(f"> Applied indexes for index set '{index_set}'")
for index in indexes[collection]:
    print(f"  {index}")
```

The key argument to [`create_indexes()`](https://relaxed-constraints.github.io/bondi/reference/indexes/#bondi.create_indexes)
is `replace=True`. Suppose we ran `single` and then added the compound
indexes without removing the single-field indexes. MongoDB could use
either set during the compound run. We'd be testing a different strategy
from the one we intended.

BONDI removes the collection's secondary indexes and waits for the selected
indexes to build. This also explains how the empty baseline works. Applying
an empty list leaves only the default `_id` index.

### Run the benchmark and handle failures

```python title="experiments/benchmark.py" linenums="44"
rows = benchmark_workload(
    connection,
    workload,
    warmups=params["warmups"],
    repetitions=params["repetitions"],
    timeout_seconds=params["timeout_seconds"],
    verbose=True,
)

# Keep failures visible in the artifact, and never report a failed run as a winner.
yanex.save_artifact(rows, "query_results.jsonl")
if any(row["status"] != "success" for row in rows):
    raise RuntimeError("Some queries failed; inspect query_results.jsonl")
```

The script saves the individual measurements before checking for failures.
If an expensive query times out, adding up only the successful queries could
make an incomplete run look unusually fast. We keep the diagnostic rows in
`query_results.jsonl` and mark the run as failed before reporting any
summary metrics.

### Summarise the workload times

```python title="experiments/benchmark.py" linenums="58"
totals = [
    sum(row["elapsed_ms"] for row in rows if row["repetition"] == repetition)
    for repetition in range(params["repetitions"])
]

# log metrics for the workload
yanex.log_metrics(
    {
        "query_count": len(workload),
        "workloads_ms": totals,  # list of workload times for each repetition
        "median_workload_ms": median(totals),  # median of workload times
    }
)
print(f"> {index_set}: median workload time {median(totals):,.1f} ms")
```

For each repetition we sum the 100 individual query times. These totals
exclude the time the script spends between queries. We keep all ten totals
in `workloads_ms` and report their median as `median_workload_ms`.
`query_count` is the size of the workload (100).

The three artifacts let us investigate a result later without repeating
the benchmark.

| Artifact | What we can look up |
| --- | --- |
| `indexes.json` | The requested index definitions |
| `index_names.json` | The names returned after index creation |
| `query_results.jsonl` | Individual measurements, including any failed queries and their errors |

For instance, if the compound strategy wins overall, the individual timings
let us check whether it helped every pattern or just one particularly
expensive group of queries.

## Run the parameter sweep

Make sure the prepared MongoDB deployment is running. Open a terminal in
`experiments/` with the project environment activated. Run `yanex list`
and find the ID of your original **workload generation** run (`2-workload`).

!!! warning "Execute the benchmark runs sequentially"

    Yanex supports both sequential and parallel execution of experiments.
    The default is sequential, which we need to use for this benchmark to
    avoid conflicts between the different index sets.

    Always consider whether it is safe to run experiments in parallel or
    whether it could cause conflicts or impact the metrics you are trying to measure.


Replace `a1b2c3d4` with your **workload ID** and run this command.

```sh
yanex run benchmark.py -c configs/benchmark.yaml -D workload=a1b2c3d4 -p index_set=baseline,single,compound --name "3-benchmark"
```

The comma-separated values after `-p index_set=` tell Yanex to run the
script once for each strategy. All three runs use the same workload ID.
Keep the name `3-benchmark` so the analysis notebook can find the runs.

| Level | How many? | Purpose |
| --- | ---: | --- |
| Yanex experiments | 3 | Vary the index set |
| Measured passes per experiment | 10 | Observe variation between repetitions |
| Queries per pass | 100 | Execute the same saved workload |

Across the sweep we collect **3,000 measured query executions**, plus
three unmeasured warm-up passes of 100 queries each.

## Inspect the recorded experiments

Run these commands in the same terminal.

```sh
yanex list
yanex compare --name "3-benchmark*"
```

Look for three completed runs with different `index_set` values. The
asterisk matches any suffix, so previous sweeps may appear too. Check
that the three runs you're comparing share the same workload dependency.

Compare `median_workload_ms`. Which strategy was fastest? How large is the
difference compared with the variation you see in `workloads_ms`?
These timings tell us how the workload performed under each configuration.
To establish which indexes MongoDB actually used, we'd need to inspect
the query plans.

## Optional exercise — design a fourth strategy

1. Open the workload experiment's `patterns.jsonl` artifact with `yanex open`
   followed by its ID. Pick a pattern and identify the fields used for
   equality, range comparisons and sorting.
2. Predict which index might help that pattern. Write down your reasoning
   before measuring the result.
3. **Edit `experiments/configs/benchmark.yaml`**. Add a strategy called
   `mine` under `indexes`, alongside `compound`. Choose your own fields
   or try the example below.

    ```yaml
    mine:
      - fields: [City, Make]
      - fields: [Model Year, Make]
    ```

4. Run the command below with the same workload ID as before.

```sh
yanex run benchmark.py -c configs/benchmark.yaml -D workload=a1b2c3d4 -p index_set=mine --name "3-benchmark-mine"
```

Repeat `yanex compare --name "3-benchmark*"`. Did your strategy improve
the median workload time? Even if the overall result was slower, your
chosen pattern might have benefited. Keep that prediction for the next
chapter.

## Next steps

We'll [analyse the results](5_analysis.md) in a Jupyter notebook and
investigate how the indexing strategies affected different query patterns.
