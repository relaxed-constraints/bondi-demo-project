# Generate workloads

Which queries should we run against our vehicle registrations? We'll use
BONDI to generate **five query patterns with 20 instances each**. We'll
save the resulting 100 queries once so that every indexing strategy faces
exactly the same workload.

This chapter also introduces our first reusable function under `src/bondi_demo`.
We'll see how to explore a few queries in a notebook and then use the same
code to generate the full workload in a tracked Yanex experiment.

## Files used in this chapter

There are two files called `workload.py`. Open them side by side in your
editor and notice what each one is responsible for.

| File | Purpose |
| --- | --- |
| [`src/bondi_demo/workload.py`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/src/bondi_demo/workload.py) | Defines how we generate queries from a MongoDB collection |
| [`experiments/configs/workload.yaml`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/experiments/configs/workload.yaml) | Selects the fields, sample size and workload size for this experiment |
| [`experiments/workload.py`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/experiments/workload.py) | Finds the prepared collection, calls the function and saves the results |

Note that the included implementation is already complete. Read the excerpts below labelled with filenames
as you follow along. The [notebook preview](#preview-a-workload-in-a-notebook)
is optional. The [tracked experiment](#run-the-experiment) is the step that
produces the workload for the next chapter.

## Why put the generator in a Python package?

In [Prepare data](2_preparation.md), BONDI already provided the operations
we needed. We could also put all the steps for generating queries directly
in the experiment script. To see why we chose a different approach here,
imagine you're still deciding what to benchmark.

You might start in a notebook with just a few queries. Do they use the
fields you intended? Do any include a sort? Once you're happy with the
procedure, you want to run it on a larger scale and record the results.

If you copy the generation code from the notebook into the script, you
now have two implementations to maintain. Suppose you later change how
often queries include a sort. It's easy to update one copy and overlook
the other. You could end up inspecting one kind of workload and benchmarking
another.

Even in this small demo, sampling documents, inferring a schema and
configuring a generator form a procedure we'll want to use as a whole.
Putting it in [`generate_workload()`](reference.md#bondi_demo.workload.generate_workload)
gives us one place to change that procedure as the research evolves.

```mermaid
flowchart BT
    F["bondi_demo.workload<br/>generate_workload()"] --> N["Notebook<br/>Inspect a few queries"]
    F --> E["Yanex script<br/>Save a full workload"]
    F --> T["Automated tests<br/>Check the behaviour"]
```

Each caller decides which collection and settings to supply and what to
do with the result. The function itself needs no Yanex experiment ID,
configuration file or output directory.

## Walk through the reusable function

### Inputs and outputs

Start in `src/bondi_demo/workload.py`. The function signature tells us
what a caller can control.

```python title="src/bondi_demo/workload.py" linenums="16"
def generate_workload(
    connection: MongoConnection,
    collection: MongoCollectionRef,
    *,
    num_patterns: int = 5,
    instances_per_pattern: int = 20,
    min_predicates: int = 1,
    max_predicates: int = 3,
    sample_size: int = 10000,
    include_fields: list[str] | None = None,
    seed: int = 42,
) -> tuple[Workload, list[MongoQueryPattern]]:
```

The first two arguments are familiar from [Prepare data](2_preparation.md).
A [`MongoConnection`](https://relaxed-constraints.github.io/bondi/reference/connection/#bondi.MongoConnection)
tells BONDI how to reach the server. A
[`MongoCollectionRef`](https://relaxed-constraints.github.io/bondi/reference/mongodb/queries/#bondi.mongodb.MongoCollectionRef)
identifies the database and collection to sample. The function can use
these settings whether we're working in a notebook or running an experiment.

The `*` makes the remaining arguments keyword-only. Writing `num_patterns=5`
makes the meaning of that number clear at the call site.

The type annotation after `->` describes the pair of objects we get back.

- A [`Workload`](https://relaxed-constraints.github.io/bondi/reference/queries/#bondi.workload.Workload)
  contains the concrete queries we can run.
- A list of [`MongoQueryPattern`](https://relaxed-constraints.github.io/bondi/reference/mongodb/generation/#bondi.mongodb.MongoQueryPattern)
  objects describes the patterns used to generate them.

Recall the [Tesla example](1_overview.md). In shorthand, `Make = ? AND Model Year > ?`
is a pattern. Choosing `TESLA` and `2021` gives us one instance.
Keeping both outputs lets us later group timings by the kind of query.

### Sample documents and infer a schema

We want to ground the generated queries in the actual data. BONDI provides
a [schema parser](https://relaxed-constraints.github.io/bondi/schemas/) that
can infer the structure and distinct values from a sample of documents.

First, describe the sample we want with a
[`MongoAggregateQuery`](https://relaxed-constraints.github.io/bondi/reference/mongodb/queries/#bondi.mongodb.MongoAggregateQuery).
Our aggregation pipeline has a single stage. MongoDB's `$sample` selects
a random sample of documents. Our default sample size is 10,000.

```python title="src/bondi_demo/workload.py" linenums="46"
query = MongoAggregateQuery(
    collection=collection,
    pipeline=[{"$sample": {"size": sample_size}}],
)
```

Creating the query describes the operation. To run it, we give a
[`MongoExecutor`](https://relaxed-constraints.github.io/bondi/reference/mongodb/executors/#bondi.mongodb.MongoExecutor)
the connection settings and pass the query to
[`run()`](https://relaxed-constraints.github.io/bondi/reference/mongodb/executors/#bondi.mongodb.MongoExecutor.run).

```python title="src/bondi_demo/workload.py" linenums="50"
with MongoExecutor.from_connection(connection) as executor:
    result = executor.run(query, collect_results=True)
```

The executor reads all the results. With `collect_results=True`, it also
keeps the sampled documents in memory on the returned
[`ExecutionResult`](https://relaxed-constraints.github.io/bondi/reference/results/#bondi.execution.ExecutionResult).
The `with` block closes the executor when we're done. We can now infer
the schema from `result.documents` without an open connection.

```python title="src/bondi_demo/workload.py" linenums="54"
schema = Schema.from_documents(result.documents, values="distinct")
```

[`Schema.from_documents()`](https://relaxed-constraints.github.io/bondi/reference/schema/#bondi.schema.Schema.from_documents)
also retains distinct values when we pass `values="distinct"`. For example,
if the sample contains vehicles made by Tesla, `TESLA` becomes a candidate
value for `Make`. A rare make may be missing from the sample altogether.

### Configure the generator

```python title="src/bondi_demo/workload.py" linenums="56"
generator = MongoWorkloadGenerator(
    collection=collection,
    schema=schema,
    config=MongoGenerationConfig(
        min_predicates=min_predicates,
        max_predicates=max_predicates,
        include_fields=include_fields,
        limit_probability=0.7,  # fixed for these experiments
        sort_probability=0.5,  # fixed for these experiments
    ),
)
```

The [`MongoWorkloadGenerator`](https://relaxed-constraints.github.io/bondi/reference/mongodb/generation/#bondi.mongodb.MongoWorkloadGenerator)
uses the collection reference to identify the target of each query and
the inferred schema to choose fields and values.

[`MongoGenerationConfig`](https://relaxed-constraints.github.io/bondi/reference/mongodb/generation/#bondi.mongodb.MongoGenerationConfig)
controls the shape of the queries. The caller can restrict the eligible
fields and the number of distinct fields in each filter. For this study
we keep two settings fixed across callers. We request limits for roughly
70% of patterns and sorts for roughly 50%. With just five patterns, the
actual proportions can differ.

??? question "Will every query match a document?"

    A sample might contain a Tesla in one city and a Ford in another.
    Both the make and the city are real values, but combining them in a
    filter doesn't guarantee a match. We haven't constrained how many
    documents each query should return. Some may match none and others
    may match many.

    The `MongoWorkloadGenerator` does support specifying a selectivity
    range for its queries. For simplicity, we haven't used this feature
    in our examples. If you'd like to explore this approach further, refer to
    the [documentation for `MongoWorkloadGenerator`](https://relaxed-constraints.github.io/bondi/reference/mongodb/generation/#bondi.mongodb.MongoWorkloadGenerator.generate) and its `min_selectivity` and
    `max_selectivity` parameters.

### Generate the queries

```python title="src/bondi_demo/workload.py" linenums="68"
workload, patterns = generator.generate(
    num_patterns=num_patterns,
    instances_per_pattern=instances_per_pattern,
    seed=seed,
    return_patterns=True,
)

return workload, patterns
```

[`generate()`](https://relaxed-constraints.github.io/bondi/reference/mongodb/generation/#bondi.mongodb.MongoWorkloadGenerator.generate)
creates the requested patterns and fills in values for each instance.
Passing `return_patterns=True` gives us the patterns alongside the workload.

## Preview a workload in a notebook

**Optional exercise.** Before running the full experiment, try generating
just six queries. Start the `bondi-demo` deployment if you stopped it after
preparation. You can skip ahead to [Configure the full workload](#configure-the-full-workload)
if you'd prefer to go straight to the experiment.

To try this in [VS Code](https://code.visualstudio.com/docs/datascience/jupyter-notebooks),
open the project folder and make sure the Python and Jupyter extensions are installed.

1. In the Explorer, right-click the `notebooks/` folder and select **New File**.
2. Name the file `explore_workload.ipynb` and press Enter to open it as a notebook.
3. Click **Select Kernel** in the top right and choose the project's Python
   environment (`bondi-demo-project`). If it isn't listed, choose
   **Select Another Kernel → Python Environments** and look for the
   project's `.venv` folder. The kernel runs the Python code in your notebook.
4. Use **+ Code** until you have two Python code cells. Paste one example
   into each cell and run them in order using the ▶ button beside each cell.

**Cell 1 — Generate six queries.** This uses the default port and namespace
from [Prepare data](2_preparation.md). Adjust them if you changed those settings.

```python
from bondi import MongoConnection
from bondi.mongodb import MongoCollectionRef

from bondi_demo.workload import generate_workload

connection = MongoConnection("mongodb://127.0.0.1:27017/")
collection = MongoCollectionRef("bondi_demo", "electric_vehicles")

queries, patterns = generate_workload(
    connection=connection,
    collection=collection,
    num_patterns=2,
    instances_per_pattern=3,
    include_fields=["City", "State", "Make", "Model Year", "Color"],
)
```

**Cell 2 — Inspect the queries.** This prints the patterns and queries from the first
cell.

```python
print("Patterns:")
for pattern in patterns:
    print(pattern)

print("\nQueries:")
for entry in queries:
    query = entry.query
    print(
        f"Pattern ID: {entry.pattern_id}, \nFilter: {query.filter}, "
        f"\nSort: {query.sort}, \nLimit: {query.limit}\n"
    )
```

Find two entries with the same pattern ID. Which fields and operators do
they share? Which values change? Try setting `max_predicates=1` in the
function call and rerun both cells.

This preview reads from MongoDB without creating a Yanex run. The full
experiment below calls the same function with its own settings.

## Configure the full workload

Open `experiments/configs/workload.yaml`. Notice how each setting matches
a keyword argument of `generate_workload()`.

```yaml title="experiments/configs/workload.yaml" linenums="1"
num_patterns: 5
instances_per_pattern: 20
min_predicates: 1
max_predicates: 3
# Documents sampled for schema inference and candidate filter values.
sample_size: 10000
seed: 42
include_fields:
  - City
  - State
  - Make
  - Model Year
  - Color
```

The five eligible fields are the ones we'll index in the benchmark.
Each filter uses between one and three fields. We'll generate 20 instances
of each of five patterns, giving us 100 queries.

!!! tip "Save the workload even when you specify a seed"

    The seed controls BONDI's random choices. MongoDB chooses the initial
    sample independently, so the available values can change between runs.
    To compare indexes on identical queries, reuse the saved workload from
    one run across all three configurations.

## Walk through the experiment script

Switch to `experiments/workload.py`. The script imports the same function
we used interactively.

```python title="experiments/workload.py" linenums="10"
from bondi_demo.workload import generate_workload
```

### Find the prepared collection

```python title="experiments/workload.py" linenums="15"
yanex.assert_dependency("prepare_db.py", "prepare")

# Load the dataset manifest from the preparation experiment
manifest = yanex.load_artifact("dataset_manifest.json")
database, collection = manifest["namespace"].split(".", 1)
```

Yanex checks that we supplied a run of `prepare_db.py` under the dependency
name `prepare`. The script then reads that run's `dataset_manifest.json`.
For our default namespace, splitting at the first dot gives us the database
`bondi_demo` and the collection `electric_vehicles`.

This is why we recorded the manifest. The notebook preview needed an
explicit address and collection. The experiment can retrieve both from
the preparation run.

### Call the reusable function

```python title="experiments/workload.py" linenums="21"
started = monotonic()
workload, patterns = generate_workload(
    connection=MongoConnection(manifest["uri"]),
    collection=MongoCollectionRef(database, collection),
    **yanex.get_params(),
)

for i, pattern in enumerate(patterns):
    print(f"> Pattern {i}: {pattern}")
```

The script builds the same two BONDI objects we used in the notebook.
The reusable function opens the executor to sample the collection.
`**yanex.get_params()` expands the configuration dictionary into keyword
arguments. For example, `num_patterns: 5` becomes `num_patterns=5`.
The script prints the patterns so we can inspect them as the experiment runs.

### Save the workload and patterns

```python title="experiments/workload.py" linenums="32"
yanex.save_artifact(workload, "workload.jsonl", saver=Workload.save)

# For the patterns, we serialize them as a list of dictionaries and save as `.jsonl` format.
yanex.save_artifact([p.to_dict() for p in patterns], "patterns.jsonl")

# Finally we log some metrics
yanex.log_metrics(
    {
        "query_count": len(workload),
        "pattern_count": len(patterns),
        "generation_seconds": monotonic() - started,
    }
)
```

The script records two artifacts in JSON Lines format, with one record per line.

| Artifact | How we'll use it |
| --- | --- |
| `workload.jsonl` | Load the exact query instances for each benchmark using BONDI's [`Workload.save()`](https://relaxed-constraints.github.io/bondi/reference/queries/#bondi.workload.Workload.save) and [`Workload.load()`](https://relaxed-constraints.github.io/bondi/reference/queries/#bondi.workload.Workload.load) pair |
| `patterns.jsonl` | Look up the pattern behind a query using its pattern ID as the zero-based position in the list |

The metrics record the number of queries, the number of patterns and
the elapsed time from opening the connection through saving the artifacts.
We'll measure query execution separately in the benchmark.

## Run the experiment

In your terminal, activate the project environment and work from the
`experiments/` directory. If you stopped MongoDB, restart it with
`bondi deployment start bondi-demo`. Yanex records the dependency without
rerunning preparation.

Use `yanex list` to find your completed preparation run. **Replace
`15067bff` with your preparation ID** and run this command.

```sh
yanex run workload.py -c configs/workload.yaml -D prepare=15067bff --name "2-workload"
```

The new option `-D prepare=15067bff` (`-D` is short for `--depends-on`) assigns that run to the `prepare`
dependency checked by the script. Look for five printed patterns and
the following message.

```text
> Saved 100 queries (based on 5 patterns) to workload.jsonl
```

!!! tip "Keep the new workload ID"

    Yanex assigns this run its own ID. Save it for all three benchmark
    runs. The preparation ID identifies the database import. The workload
    ID identifies the queries we generated from it.

## Inspect the saved queries

Run `yanex list` to see both runs and their IDs.
Run `yanex show` followed by the workload ID to check the metrics.
Use `yanex open` with the same ID to browse the artifacts. You can also
inspect them in Python without contacting MongoDB.

In a notebook or Python session, replace the placeholder with the **workload ID**
and run the following example.

```python
import yanex.results as yr
from bondi.workload import Workload

experiment = yr.get_experiment("<workload-id>")
workload = experiment.load_artifact("workload.jsonl", loader=Workload.load)

print(len(workload))
for entry in list(workload)[:3]:
    print(entry.pattern_id, entry.query.filter)
```

You should see a count of 100 and three filters. Each entry contains a
[`MongoFindQuery`](https://relaxed-constraints.github.io/bondi/reference/mongodb/queries/#bondi.mongodb.MongoFindQuery).
Try inspecting its `sort`, `projection`, `skip` and `limit` attributes too.

## Exercises

1. Use the `experiment` object above to read `patterns.jsonl` and restore
   the patterns with [`MongoQueryPattern.from_dict()`](https://relaxed-constraints.github.io/bondi/reference/mongodb/generation/#bondi.mongodb.MongoQueryPattern.from_dict).
   Which pattern produced the first query?

    ??? tip "Show one solution"

        ```python
        from bondi.mongodb import MongoQueryPattern

        rows = experiment.load_artifact("patterns.jsonl")
        patterns = [MongoQueryPattern.from_dict(row) for row in rows]
        first = next(iter(workload))
        print(patterns[first.pattern_id])
        print(first.query.filter)
        ```

2. Generate another workload with a single filter field per query.
   Override `max_predicates` with the `--param` option from the terminal
   without editing the YAML. How do the patterns compare with the original run?

    ??? tip "Show one solution"

        Substitute your **preparation ID** again.

        ```sh
        yanex run workload.py -c configs/workload.yaml -D prepare=15067bff --param max_predicates=1 --name "single-field-filters"
        ```

        Inspect the new run's artifacts. Keep the original `2-workload`
        ID for the main comparison. You can delete the new run with `yanex delete <id>`
        if you no longer need it.

## Next steps

In [Benchmark indexes](4_benchmark.md), we'll use the same saved workload
to compare three indexing strategies.
