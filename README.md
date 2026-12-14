# BONDI Demo Project

How much faster can MongoDB answer a query if we add an index? Does the
indexing strategy that performs best overall help every query?

In this hands-on tutorial, you'll learn how to:

1. **Run a database benchmark with [BONDI](https://relaxed-constraints.github.io/bondi/).**
   Prepare a dataset, generate queries and measure how indexing affects performance.
2. **Organise a research codebase for reproducible experiments.**
   Write reusable Python functions, track experiments with [Yanex](https://relaxed-constraints.github.io/yanex/)
   and explore the results in Jupyter notebooks.

**[Read the tutorial →](https://relaxed-constraints.github.io/bondi-demo-project/)**

## The experiment

We generate a workload of 100 queries from roughly 189,000 electric vehicle
registrations in New York State. We save the workload once so we can run
**the same queries on the same data** under three indexing strategies.

MongoDB creates an index on `_id` by default. We keep it in all three runs.

| Strategy | Additional indexes |
| --- | --- |
| Baseline | None |
| Single-field | Five indexes, one each on make, model year, city, state and colour |
| Compound | Four indexes covering combinations of fields, such as make and model year together |

After one warm-up pass, we run the workload ten times per strategy. We measure
elapsed time at the client, including the time it takes to fetch the results.

![Workload times in milliseconds for ten measured passes per indexing strategy](docs/images/workload-times.png)

In this example, single-field indexes reduced the median workload time from
7,353 ms to 2,242 ms, a **3.28× speedup**. Each dot represents one measured
pass. Your queries and timings may differ.

## Getting started

The tutorial assumes basic familiarity with programming and databases.
You can follow along even if you've never written a benchmark or used
Python's package management tools.

- **[Run the experiment](https://relaxed-constraints.github.io/bondi-demo-project/installation/)** — Set up Docker and a Python environment using either `pip` or `uv`.
- **[Read through the experiment](https://relaxed-constraints.github.io/bondi-demo-project/1_overview/)** — Explore the dataset and experimental design. Both [analysis notebooks](notebooks/) include saved outputs you can inspect on GitHub without installing anything.

## Tutorial

| Chapter | What you'll learn |
| --- | --- |
| [1. Overview](https://relaxed-constraints.github.io/bondi-demo-project/1_overview/) | Design the experiment and see how the research code fits together. |
| [2. Prepare data](https://relaxed-constraints.github.io/bondi-demo-project/2_preparation/) | Deploy MongoDB, load the dataset and record where it came from. |
| [3. Generate workloads](https://relaxed-constraints.github.io/bondi-demo-project/3_workload/) | Generate and save queries using the structure and values of the data. |
| [4. Benchmark indexes](https://relaxed-constraints.github.io/bondi-demo-project/4_benchmark/) | Compare three indexing strategies under the same conditions and record the measurements. |
| [5. Analyse results](https://relaxed-constraints.github.io/bondi-demo-project/5_analysis/) | Compare execution times, speedups and variation across repeated passes. |
| [6. Investigate performance](https://relaxed-constraints.github.io/bondi-demo-project/6_investigation/) (optional) | Find out which queries benefited and use the results to design a follow-up experiment. |

## Repository structure

The experiment scripts call the same Python functions you can explore in
a notebook or test independently. When you change how the workload is
generated, for example, you only need to update one implementation.

| Location | Purpose |
| --- | --- |
| [`src/bondi_demo/`](src/bondi_demo/) | Reusable Python functions for generating workloads and benchmarking queries |
| [`experiments/`](experiments/) | Yanex scripts that run each stage and record its inputs and outputs |
| [`experiments/configs/`](experiments/configs/) | YAML settings for the dataset, workload and index sets |
| [`analyse_results.ipynb`](notebooks/analyse_results.ipynb) | Compare workload times and variability across passes |
| [`investigate_performance.ipynb`](notebooks/investigate_performance.ipynb) | Explore individual query timings, patterns and result sizes |
| [`tests/`](tests/) | Automated tests for the reusable functions, experiment scripts and project setup |
| [`docs/`](docs/) | Source files for the tutorial and API reference |

## Related projects

- **[BONDI](https://relaxed-constraints.github.io/bondi/)** is the Python toolkit for database research used throughout this tutorial.
- **[BONDI Empty Project](https://relaxed-constraints.github.io/bondi-empty-project/)** is the starting point for your own research project. It provides the same structure and tooling with a minimal example.
- **[BONDI JSON Bench](https://relaxed-constraints.github.io/bondi-json-bench/)** shows how to use BONDI in a larger, completed research project.

<details>
<summary><strong>Development checks and local documentation</strong></summary>

Run these commands from the repository root. The checks run without a database.

```sh
uv sync --locked --group docs
uv run --group docs pytest
uv run --group docs ruff check .
uv run --group docs ruff format --check .
uv run --group docs relcon-docs configure --check
uv run --group docs zensical build --strict
```

Preview the documentation locally with `uv run --group docs zensical serve`.

</details>
