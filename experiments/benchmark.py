"""Benchmark one index set against an existing workload experiment."""

from statistics import median

import yanex
from bondi import IndexSet, MongoConnection, create_indexes
from bondi.workload import Workload

from bondi_demo.benchmark import benchmark_workload


def main():
    # Here we fail fast if the experiment does not have the required workload dependency
    yanex.assert_dependency("workload.py", "workload")

    # Next we load the workload and dataset manifest
    # Yanex will search through the dependency chain for the required artifacts
    workload = yanex.load_artifact("workload.jsonl", loader=Workload.load)
    manifest = yanex.load_artifact("dataset_manifest.json")

    database, collection = manifest["namespace"].split(".", 1)
    connection = MongoConnection(manifest["uri"])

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

    # Index creation is setup, not part of the measured query execution time.
    names = create_indexes(connection, database=database, indexes=indexes, replace=True)
    yanex.save_artifact(names, "index_names.json")
    print(f"> Applied indexes for index set '{index_set}'")
    for index in indexes[collection]:
        print(f"  {index}")

    # run the benchmark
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


if __name__ == "__main__":
    main()
