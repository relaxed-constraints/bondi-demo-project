# Overview

In this tutorial, we'll approach our research project from two complementary
perspectives.

First, we'll look at **how to design a database experiment**. We'll introduce
the dataset, define the queries and indexing strategies we want to investigate,
and establish what we measure and under which conditions.

Second, we'll look at **how to organise the research code**. When we start
investigating a research question, we rarely know exactly what our final
experiments will look like. We might begin by interactively exploring a
dataset in a Jupyter notebook, try out different approaches, and gradually
develop these into a series of systematic experiments. We'll see how
structuring our code around small, reusable functions supports this process
and keeps our codebase manageable as the research evolves.

This overview introduces both perspectives before we start implementing
and running the experiments in the next chapter, [Prepare data](2_preparation.md).

## Designing the database experiment

**How does the choice of indexes affect query execution time in MongoDB?**
Let's start with one vehicle registration and work our way up to a benchmark.

### Dataset

Our data comes from New York State's [Electric Vehicle Registrations dataset](https://data.ny.gov/Transportation/Electric-Vehicle-Registrations/3vp6-cxmr/about_data).
For this experiment, we'll use a version of the dataset from a previous
publication. It's available on [Hugging Face](https://huggingface.co/datasets),
and we'll work with 189,010 records (about 80.8 MB).

BONDI makes it easy to load datasets from Hugging Face directly into MongoDB.
We'll see how in [Prepare data](2_preparation.md).

Here's what one registration looks like after loading it into MongoDB.

```javascript
{
  "_id": ObjectId("6ae2bf2d5e66d345c5bc1fb5"),
  "Record Type": "VEH",
  "Registration Class": "PAS",
  "City": "BROOKLYN",
  "State": "NY",
  "Zip": "11217",
  "County": "KINGS",
  "Model Year": 2021,
  "Make": "TESLA",
  "Body Type": "SUBN",
  "Unladen Weight": 4416,
  "Maximum Gross Weight": null,
  "Passengers": null,
  "Reg Valid Date": Long('1722297600000'),
  "Reg Expiration Date": Long('1792972800000'),
  "Color": "GY",
  "Scofflaw Indicator": "N",
  "Suspension Indicator": "N",
  "Revocation Indicator": "N"
}
```

??? question "How do I read a MongoDB document?"

    MongoDB stores a group of documents in a *collection*. If you're
    familiar with relational databases, think of a collection as roughly
    equivalent to a table and a document as a row. Documents in the same
    collection can have different fields.

    Each field has a name and a value. Here, `Make` holds a string and
    `Model Year` holds a number. The MongoDB shell uses `ObjectId(...)`
    for the document identifier and `Long(...)` for 64-bit integers.
    The registration dates are measured in milliseconds since the Unix epoch.

### MongoDB queries

In this context, we consider a MongoDB **query** as a single read request using MongoDB's `find()` interface.
Generally, a `find()` query can contain a **filter**, **sort** criteria, **skip** and **limit** options, and a **projection** that
specifies which fields to include or exclude in the results. In our experiments, we generate queries containing filters, sort and limit for simplicity, and omit skip and projection.

We'll also introduce the concept of **query patterns** and **query instances** below.

#### Filters

A MongoDB **filter** describes which documents a query should return.
We'll focus on five fields from the document above. Try predicting whether
the example registration matches each of these filters.

**Find all Teslas.** A field paired with a value tests for equality.

```json
{ "Make": "TESLA" }
```

**Find Teslas with a model year after 2021.** Both conditions must hold.
The [`$gt` operator](https://www.mongodb.com/docs/manual/reference/operator/query/gt/)
means *greater than*, so it excludes 2021 itself.

```json
{ "Make": "TESLA", "Model Year": { "$gt": 2021 } }
```

**Find grey vehicles in any of three cities.** The
[`$in` operator](https://www.mongodb.com/docs/manual/reference/operator/query/in/)
accepts any value in the list. The colour condition still applies to all three cities.

```json
{ "City": { "$in": ["BROOKLYN", "BUFFALO", "ALBANY"] }, "Color": "GY" }
```

??? tip "Which filters match our example?"

    The first and third match. Our Tesla is registered in Brooklyn and its
    colour code is `GY`. The second filter excludes it because its model year
    is exactly 2021. Changing `"NY"` in the `State` field wouldn't affect
    any of these filters.

#### Sorting and limiting

A MongoDB query can include an optional sort specification to order the results, and a limit to restrict the number of documents returned.

For example, to find the first five Teslas sorted by model year in descending order. The query includes the filter `{ "Make": "TESLA" }`
with sort `{"Model Year": -1}` and limit `5`. Here the `-1` indicates descending order, so the newest Teslas appear first.


#### Query patterns

We can turn the second example into a **query pattern** by replacing its
values with placeholders. In shorthand, the pattern is `Make = ? AND Model Year > ?`.
Choosing a make and a year gives us a **query instance**. Changing the values
gives us another instance of the same pattern.

We'll use [BONDI](https://relaxed-constraints.github.io/bondi/) to sample
the collection and generate **five random patterns with 20 instances each**.
Together, those 100 queries form our **workload**. The filters above
illustrate the idea. The generated queries may use different fields and
operators, and may also sort or limit the results.

### Choosing indexes

MongoDB creates an index on `_id` by default. We'll keep it throughout
the experiment and vary the additional indexes.

| Strategy | Additional indexes |
| --- | --- |
| Baseline | None |
| Single-field | `Make`, `Model Year`, `City`, `State`, `Color` |
| Compound | `(Make, Model Year)`, `(City, Color, Model Year)`, `(State, Color)`, `(Make, City)` |

Consider the query for Teslas newer than 2021. With single-field indexes,
MongoDB can use an index on `Make` to locate Teslas and then check their
model years. The compound index on `(Make, Model Year)` orders entries by
make and, within each make, by year. That gives MongoDB a way to narrow
the search to the relevant years within the Tesla entries.

!!! question "What would you predict?"

    What if we removed the condition on `Make` and asked for **all** vehicles
    newer than 2021? Would you still choose the same index? How might your
    answer change if almost every vehicle matched?

### Measuring performance

For this experiment, we want to know how long our Python application waits
for each query. We've therefore chosen **client-side elapsed time** as our
performance metric. We start timing when the application issues a query
and stop when it has fetched all the results.

Other research questions call for different metrics. If we wanted to know
how many queries the system can complete per second, we'd measure
**throughput**. If we wanted to focus on the time MongoDB spends executing
each query, we'd measure **server-side execution time**.

We'll generate the workload once, then run the same queries against the
same collection with each index set. For each configuration we'll do the following.

1. Create the indexes before starting the timer.
2. Run the workload once to warm up the database. We discard these timings.
3. Run the workload ten more times, one query at a time, and record
   the elapsed time for each query.
4. Sum the 100 query times for each repetition. Use the **median of the
   ten totals** as our summary measure. To calculate it, sort the totals
   from fastest to slowest and average the fifth and sixth values.

We'll keep the individual timings too. A faster overall result might hide
a slowdown for one query pattern.

??? question "What can we conclude from this benchmark?"

    We can compare the three index sets for this workload on this machine.
    Cache state and other activity can still affect the timings. Repeating
    the measurements helps us see how much they vary.

    A faster index set overall doesn't tell us which individual index
    MongoDB used. We also haven't measured the time to build the indexes,
    the storage they require or the cost of maintaining them during updates.

## Organising the research project

We now have a plan for our database experiment. We could implement the
entire experiment in a single Python script, from loading the dataset,
executing the workloads, logging results, saving artifacts to plotting
the graphs.

This might work well for a small, one-off experiment and perhaps be sufficient for this demo project.
However, research projects tend to evolve. We may want to change the workload, investigate
additional indexing strategies, repeat individual measurements or apply
the same methodology to another dataset.

In the remainder of this tutorial, we'll explore how to organise our code
and experiments to support this kind of iterative research, demonstrating the process that can
scale to larger and evolving research projects.

### Finding your way around the project

| Directory | What you'll find there |
| --- | --- |
| [`src/bondi_demo/`](https://github.com/relaxed-constraints/bondi-demo-project/tree/main/src/bondi_demo) | The Python package containing our reusable functions |
| [`experiments/`](https://github.com/relaxed-constraints/bondi-demo-project/tree/main/experiments) | Scripts that run experiments and record their results |
| [`experiments/configs/`](https://github.com/relaxed-constraints/bondi-demo-project/tree/main/experiments/configs) | Settings we can change without editing the scripts |
| [`tests/`](https://github.com/relaxed-constraints/bondi-demo-project/tree/main/tests) | Automated checks for the functions and scripts |
| [`notebooks/`](https://github.com/relaxed-constraints/bondi-demo-project/tree/main/notebooks) | Jupyter notebooks for analysing benchmark results and investigating individual query performance |
| [`docs/`](https://github.com/relaxed-constraints/bondi-demo-project/tree/main/docs) | The documentation you're reading |

### Writing reusable code

[BONDI](https://relaxed-constraints.github.io/bondi/) provides the core database
operations like setting up a deployment, inserting data and executing workloads.
[Yanex](https://relaxed-constraints.github.io/yanex/) manages experiment runs,
logs results and stores artifacts. It also provides utilities to access the results.
Our experiment scripts bring the two together.

In this diagram, each arrow points from a tool or package to code that uses it.

```mermaid
flowchart BT
    B[BONDI] --> P["Core functionality: bondi_demo package"]
    P --> T[Automated tests]
    P --> I[Interactive notebook during development]
    P --> E[Experiment scripts]
    B --> E
    Y[Yanex] --> E
    Y --> N[Analysis notebooks]
```

For [data preparation](2_preparation.md), the script calls BONDI directly.
We introduce functions in `bondi_demo` when we combine operations into a
procedure we want to reuse independently of Yanex.
For example, the project contains two files named `workload.py`.
They have different jobs.

- [`src/bondi_demo/workload.py`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/src/bondi_demo/workload.py)
  defines a function `generate_workload()` that takes connection settings, a collection
  reference and generation settings.
  It samples the collection, uses BONDI to generate queries and returns
  the workload and patterns.
- [`experiments/workload.py`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/experiments/workload.py)
  reads the dataset manifest and generation settings from Yanex, calls
  the function and saves the outputs.

Here's how you could call the same function in a notebook once you have
prepared the collection using the default settings.

```python
from bondi import MongoConnection
from bondi.mongodb import MongoCollectionRef

from bondi_demo.workload import generate_workload

workload, patterns = generate_workload(
    connection=MongoConnection("mongodb://127.0.0.1:27017/"),
    collection=MongoCollectionRef("bondi_demo", "electric_vehicles"),
    num_patterns=5,
    instances_per_pattern=20,
    include_fields=["Make", "Model Year", "City", "State", "Color"],
)
```

!!! tip "Keep file handling in the caller"

    When practical, pass inputs to reusable functions as arguments and
    return the results as Python objects. Let the calling script read configuration files
    and decide what to save to disk. A test can then inspect the returned
    workload directly, and a notebook can explore it without creating an
    experiment directory.

### Tracking experiments with Yanex

Imagine coming back to a plot a month later. Which queries did you run?
Which indexes did you create? Where are the original measurements?

Yanex gives each recorded execution of a script an **experiment ID** and a
separate experiment directory where all outputs and artifacts of that run are stored.
We can use that ID to look up a run and trace its inputs.

| Concept | Meaning | Example from a benchmark run |
| --- | --- | --- |
| Parameter | A setting we choose | `index_set = compound` |
| Metric | A result we measure or calculate | Median workload time in milliseconds |
| Artifact | A file saved by the run | `query_results.jsonl` with individual timings |
| Dependency | An earlier run that provides inputs | The run that generated the workload |

### Connecting experiments

The previous diagram showed which code uses which tools. Here the arrows
show **how outputs from one run become inputs to the next**. Yanex allows us to chain together
experiment runs by specifying dependencies between them. The script names correspond
to the files under `experiments/` in the project directory.

```mermaid
flowchart LR
    A[prepare_db.py] --> B[workload.py]
    B --> C["benchmark.py<br/>baseline"]
    B --> D["benchmark.py<br/>single"]
    B --> E["benchmark.py<br/>compound"]
    C --> F["Analysis notebooks"]
    D --> F
    E --> F
    style F stroke-dasharray: 5 5
```

Preparation saves a **dataset manifest**, a file that tells later scripts
where to find the populated collection. Workload generation reads that
manifest and saves the queries in `workload.jsonl`.

We run **one benchmark script three times** with different `index_set` configurations (baseline, single, compound).
All three runs depend on the same workload run. Yanex can follow that
dependency back another step to retrieve the original dataset manifest too.

Suppose we want to try a fourth index set. As long as the database is
available and the data hasn't changed, we can reuse the saved workload
and run just one more benchmark.

The **dataset manifest** records which dataset we loaded and where to
find the collection. A **snapshot** would preserve the data as it was
when we loaded it. We only save the manifest, so if someone changes the
collection, the same saved queries could return different results.

### Exploring results interactively

The dashed box represents two [Jupyter notebooks](https://jupyter.org/).
We can run its Python code one section at a time, inspect the output visually
as tables and charts, and interact with the result data dynamically.

Each notebook reads the saved results independently through Yanex. We'll use
[pandas](https://pandas.pydata.org/docs/) to group timings by query pattern
and [Matplotlib](https://matplotlib.org/stable/) to plot the differences.
We can revisit the analysis even after shutting down MongoDB.

## How to follow the tutorial

Each chapter pairs a database task with a research practice.

| Chapter | Database experimentation | Organising the research |
| --- | --- | --- |
| [Prepare data](2_preparation.md) | Deploy MongoDB and load the registrations | Configure a run and record its inputs |
| [Generate workloads](3_workload.md) | Generate patterns and query instances | Reuse an earlier run and save artifacts |
| [Benchmark indexes](4_benchmark.md) | Create indexes and time queries | Vary parameters and record metrics |
| [Analyse results](5_analysis.md) | Compare workload times | Summarise and visualise repeated measurements |
| [Investigate performance](6_investigation.md) (optional) | Identify expensive patterns and individual queries | Match observations and design a follow-up experiment |

Let's [prepare the database](2_preparation.md) and load the vehicle registrations.
