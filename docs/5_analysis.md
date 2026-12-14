# Analyse results

Which index set ran the saved workload fastest? We'll compare the median times,
then examine all the repetitions to see how much they varied.

Open [`notebooks/analyse_results.ipynb`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/notebooks/analyse_results.ipynb) in VS Code. Choose **Select Kernel** and the project’s `.venv` environment.

MongoDB can stay offline. The notebook reads the results saved by Yanex.
If you haven't run the experiments, you can still follow the analysis using the
saved outputs included in the notebook. They show one comparison on a previously
executed workload. Your machine, data sample and generated
queries may produce a different ordering. Use the headings below to find
the matching Markdown sections in the notebook. The code excerpts are
already there. Run each cell with **Shift+Enter** and inspect the output.

??? question "How does a notebook work?"

    Markdown cells explain the analysis. A Python kernel executes code cells
    and keeps variables available for later cells. If you edit an early step,
    rerun the following cells too. Before sharing results, restart the kernel
    and choose **Run All** to check everything works from a clean session.
    See [Jupyter in VS Code](https://code.visualstudio.com/docs/datascience/jupyter-notebooks).

## Setup

Use the Yanex Results API to read local runs, pandas to organise measurements
into tables and Matplotlib to draw figures.

```python title="analyse_results.ipynb — Setup"
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yanex.results as yr
from IPython.display import display

plt.rcParams.update(
    {
        "figure.dpi": 200,
        "savefig.dpi": 200,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.axisbelow": True,
    }
)
colors = {"baseline": "#586778", "single": "#1766ab", "compound": "#c7500e"}
```

The first cell imports the libraries and sets a resolution of 200 DPI among other plotting parameters.
See the [pandas tutorials](https://pandas.pydata.org/docs/getting_started/intro_tutorials/)
and [Matplotlib guides](https://matplotlib.org/stable/users/index.html).

## 1. Select the three benchmarks

Start with one completed [benchmark sweep](4_benchmark.md). We assume
the three runs used the same workload and measurement settings.

```python title="analyse_results.ipynb — 1. Select the three benchmarks"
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

The `filters` dictionary describes the runs we want. Python expands
`**filters` into keyword arguments, so we can pass the same criteria to
two functions in the [Yanex Results API](https://github.com/rueckstiess/yanex/blob/main/docs/results-api.md).

Here, `yr.get_experiments()` returns experiment objects. The wildcard in
`3-benchmark-*` matches any suffix. The loop then looks for exactly one
completed run with each standard name and stores it in `by_name`. For
example, `by_name["single"]` gives us the `3-benchmark-single` experiment.
The optional `3-benchmark-mine` run is left out.

Run the cell and compare the IDs it prints. Here's the output from our sweep.

```text
baseline ba23a660 workload fd00b8f2
single 75af067c workload fd00b8f2
compound 9ea28dc6 workload fd00b8f2
```

The first ID on each line identifies a different benchmark. **Check that
the workload ID at the end of each line is the same.** That's how we know
all three experiments used the same saved queries.

??? question "What if I ran the sweep more than once?"

    Run `yanex list` in your terminal. Find the three **benchmark IDs** from
    one sweep, uncomment the `"ids"` line in `filters` and replace the example
    IDs with yours. Rerun the selection cell and check the printed workload
    IDs before continuing. Use the same benchmark IDs in both notebooks.

## 2. Compare workload times

The [benchmark script](4_benchmark.md#summarise-the-workload-times) recorded
the median time to execute the entire workload. To compare those medians
side by side, we pass our filters to `yr.compare()`.

```python title="analyse_results.ipynb — 2. Compare workload times"
result = yr.compare(**filters, meta=["name"], params=["index_set"], metrics=["median_workload_ms"])
result = result.set_index("param:index_set").loc[order]

baseline_ms = result.loc["baseline", "metric:median_workload_ms"]
result["speedup"] = baseline_ms / result["metric:median_workload_ms"]
display(result.round(2))
```

Yanex returns a pandas DataFrame, a table with labelled rows and columns.
The column prefixes tell us where each value came from.

| Column | Meaning |
| --- | --- |
| `meta:name` | The experiment name assigned by Yanex |
| `param:index_set` | The indexing strategy selected for this run |
| `metric:median_workload_ms` | The median of the ten workload totals, in milliseconds |

`set_index()` makes the strategy names the row labels. This pandas *index*
lets us look up rows by name. It's unrelated to the MongoDB indexes we're
testing. `.loc[order]` selects the three rows in the order we chose earlier.

To calculate **speedup**, we look up the baseline median once and divide
it by each value in the timing column. Pandas applies this calculation to
the whole column. `round(2)` rounds the displayed table while keeping the
original precision in `result`.

| Index set | Median workload time (ms) | Speedup |
| --- | ---: | ---: |
| baseline | 7,352.50 | 1.00× |
| single | 2,242.25 | 3.28× |
| compound | 3,243.71 | 2.27× |

For example, 7,352.50 divided by 2,242.25 gives a speedup of **3.28×**.
A speedup of 2× means the workload took half as long. A value below 1×
means it took longer than the baseline.

## 3. Examine the distribution

How much did the timings vary from one pass to the next? The first cell
in this section retrieves all ten measured workload times for each strategy.
The warm-up was excluded during benchmarking.

```python title="analyse_results.ipynb — 3. Examine the distribution"
times = pd.DataFrame({s: by_name[s].get_metric("workloads_ms") for s in order})

stats = times.describe().T
stats["IQR"] = stats["75%"] - stats["25%"]
display(stats.round(3))
```

`get_metric("workloads_ms")` returns a list of times in milliseconds.
The dictionary pairs each strategy name with its list. Passing it to
`pd.DataFrame()` gives us a table called `times` with **one column per
strategy and one row per measured pass**. We'll use that layout for both
figures.

[`describe()`](https://pandas.pydata.org/docs/reference/api/pandas.DataFrame.describe.html)
summarises each column. We transpose the summary with `.T` so you can read
across one row per strategy. Start with the `50%` column. Its values should
match the medians from the previous section, apart from rounding.

??? question "How do I read the other statistics?"

    - `count` tells us how many measured passes contributed to the summary.
    - `mean` is the arithmetic average. `std` is the sample standard deviation.
    - `min` and `max` give the fastest and slowest observed times.
    - `25%` and `75%` are the first and third quartiles. Their difference,
      the **interquartile range** (IQR), measures the spread of the middle
      half of the timings.

    For the single-field strategy in our example, the quartiles were
    2,226.137 ms and 2,254.079 ms. The IQR was about 28 ms.

### Compare the spread visually

Run the second cell under **Examine the distribution**. The loop takes one
column at a time with `values = times[s]`. Matplotlib's `boxplot()` draws
the middle half of the observations as a box with a line at the median.
`scatter()` overlays every measured pass. The horizontal offsets help
separate nearby points. Only the vertical position represents time.

In this example, the boxes are barely visible because the execution times
for each strategy are very close together and consistent for each index set.

![Workload times for three strategies with ten measured passes each](images/workload-times.png)

The vertical axis shows workload time in milliseconds. The labels above the dots show the
speedups we calculated in section 2.

Compare the gap between strategies with the spread within each group.
In our example, even the slowest single-field pass finished before the
fastest compound pass. Do the ranges overlap in your results?

## 4. Check the order of measurements

A box plot hides the order in which we collected the measurements.
Did later passes get faster? To compare changes across strategies with
different execution times, express each pass as a percentage of its own
strategy's median.

```python title="analyse_results.ipynb — 4. Check the order of measurements"
relative = 100 * times / times.median()
relative.index = range(1, len(times) + 1)
ax = relative.plot(marker="o", color=colors, figsize=(7, 3.5))
ax.axhline(100, color="black", linewidth=0.8, linestyle="--")
ax.set(
    xlabel="Measured pass",
    ylabel="Time (% of strategy median)",
    title="Does performance change over successive passes?",
    xticks=relative.index,
)
ax.legend(title=None, loc="upper left", bbox_to_anchor=(1, 1))
plt.tight_layout()
plt.show()
```

`times.median()` returns one median per column. Pandas matches each column
to its own median when dividing. We number the passes from 1 to 10 and
draw a dashed line at 100%. A point at 105% means that pass took 5% longer
than the median for that strategy.

![Relative workload times in execution order](images/repetitions.png)

The horizontal axis shows the pass number within each run. The three
strategies ran sequentially. In our example, both indexed strategies had
their slowest measured pass first. Would you try another warm-up pass?
A single sweep can't establish how many warm-ups are sufficient.

## 5. Summarise your findings

Run the final cell. It sorts `result` by median workload time, then uses
the strategy name to retrieve the corresponding range from `stats` and
speedup from `result`.

For workload `fd00b8f2`, the single-field strategy had the lowest median
at 2,242 ms, with ten passes ranging from 2,211 to 2,291 ms. It achieved
a 3.28× speedup over the baseline. The compound strategy achieved 2.27×.
The observed ranges didn't overlap.

Write a short conclusion using your own figures. Identify the workload,
report the fastest strategy and its speedup, and describe the variation
you observed. Keep the scope of the comparison in mind. We measured
client-side query times on one deployment and excluded index construction
and write costs.

This completes the core tutorial. Did the fastest strategy help every
query? The [optional investigation](6_investigation.md) uses the individual
query measurements to explore that question.
