"""Measure a saved workload, independently of Yanex."""

from bondi import MongoConnection
from bondi.mongodb import MongoExecutor
from bondi.workload import Workload


def benchmark_workload(
    connection: MongoConnection,
    workload: Workload,
    *,
    warmups: int = 1,
    repetitions: int = 10,
    timeout_seconds: float = 60,
    verbose: bool = False,
) -> list[dict]:
    """Return per-query measurements, fully consuming results without retaining them.

    Timings are client-observed milliseconds, including fetching result rows.
    Warm-up passes are excluded; measured failures are retained for inspection.

    Args:
        connection: BONDI connection settings for the MongoDB instance.
        workload: The workload to benchmark.
        warmups: The number of warm-up passes to execute before measurement.
        repetitions: The number of measured repetitions to execute.
        timeout_seconds: The maximum time to wait for each query.
        verbose: Whether to print progress messages.

    Returns:
        A list of dictionaries containing per-query measurements. Each dictionary includes:

            - repetition: The repetition index.
            - query_id: The query index within the workload.
            - pattern_id: The pattern ID of the query.
            - elapsed_ms: The observed execution time in milliseconds.
            - row_count: The number of rows returned.
            - status: The query status.
            - error: The error message if the query failed, otherwise None.
    """
    if warmups < 0 or repetitions < 1:
        raise ValueError("warmups must be nonnegative and repetitions must be positive")

    rows = []

    with MongoExecutor.from_connection(
        connection,
        concurrency=1,
        continue_on_error=True,
        timeout_seconds=timeout_seconds,
    ) as executor:
        # Execute warm-up passes
        for w in range(warmups):
            if verbose:
                print(f"> Executing warm-up pass {w + 1}/{warmups}")
            results = executor.run_workload(workload)
            if any(result.error is not None for result in results):
                raise RuntimeError("Warm-up query failed; check the workload and database")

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
