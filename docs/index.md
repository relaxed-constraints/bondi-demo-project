# BONDI Demo Project

How does the choice of indexes affect the performance of a MongoDB workload? Does the indexing strategy that performs best overall also benefit every individual query?

In this hands-on tutorial, we'll investigate those questions using a dataset of electric
vehicle registrations from New York State. Along the way, we'll learn two complementary skills:

  1. how to **run a database benchmark with [BONDI](https://relaxed-constraints.github.io/bondi/)**
  2. how to **organise a research codebase** for experimentation, reproducibility and publication.

## The experiment

Imagine searching through roughly 189,000 vehicle registrations. One query
might ask for all vehicles of a particular make. Another might narrow the
search to a particular make and model year. Would a single index on both
fields help more than separate indexes on each field?

A **benchmark** measures performance under specified conditions. For ours,
we'll generate a **workload** of 100 queries and measure how long it takes our
Python application to execute the workload and retrieve the results under
three different indexing strategies.

| Strategy | Additional indexes |
| --- | --- |
| Baseline | None |
| Single-field | Five separate indexes, one each on make, model year, city, state and colour |
| Compound | Four indexes that each cover several fields, such as make and model year together |

!!! info "MongoDB's default `_id` index"
    MongoDB automatically creates an index on the unique identifier (`_id`) of each document in our collection. We keep that index in all three runs and vary only the secondary indexes.


## How the experiment works

The experiment flow is illustrated in the diagram below.

```mermaid
flowchart LR
    A[Prepare database] --> B[Generate workload]
    B --> C[Baseline]
    B --> D[Single-field indexes]
    B --> E[Compound indexes]
    C --> F[Analyse results]
    D --> F
    E --> F
```


After database preparation, we generate the queries once and save them. Each branch runs **the same
queries on the same data**. If we generated fresh queries for every run,
one strategy might appear faster simply because it got easier queries.

Finally, we'll compare the timings for the whole workload and then look at
individual query patterns. A strategy that performs well overall can still
leave some queries slower.

![Measured workload times for one example sweep](images/workload-times.png)

In this example, single-field indexes gave a 3.28× speedup over the baseline.
Each dot represents one measured pass. Since queries are generated randomly,
your queries and results may differ. The [optional investigation](6_investigation.md)
shows how to find out which patterns account for most of the time in your own run.

## What you'll learn

### Run a database benchmark with BONDI

[BONDI](https://relaxed-constraints.github.io/bondi/) is a Python toolkit for
database research. We'll use it to [prepare a local MongoDB database](2_preparation.md),
[generate queries](3_workload.md) from the data and
[benchmark the three index sets](4_benchmark.md). You'll see how to go from
a research question to measurements you can examine query by query.

### Organise reproducible research

Additionally, we'll emphasise software development practices that make our research reproducible
and easier to extend.

- **Reuse code.** We'll see how small Python functions fit together in the
  [project's core package](1_overview.md). Experiment scripts call these
  functions, and automated tests check them independently.
- **Track experiments.** We'll use [Yanex](https://relaxed-constraints.github.io/yanex/)
  to run experiment scripts from the command line and record their settings and outputs.
  We'll trace each benchmark back to the workload and dataset it used.
- **Explore results.** In two interactive [Jupyter notebooks](https://jupyter.org/),
  we'll [analyse the saved measurements](5_analysis.md) without running the
  benchmark again. We'll use [pandas](https://pandas.pydata.org/docs/) to
  group timings by query pattern and [Matplotlib](https://matplotlib.org/stable/)
  to plot the differences.

## Where to start

This tutorial assumes basic familiarity with programming and databases.
You can follow along even if you've never written a benchmark or used
Python's package management tools.

- **To run the experiment**, start with [Installation](installation.md).
- **To read through it first**, go straight to the [Tutorial overview](1_overview.md)
  to learn more about the data, the experiment design and how the code implements the benchmark.

## Beyond the tutorial

Starting your own research project? Use [BONDI Empty Project](https://relaxed-constraints.github.io/bondi-empty-project/),
a minimal template with the same project structure.

For a larger, completed research project, explore
[BONDI JSON Bench](https://relaxed-constraints.github.io/bondi-json-bench/).
