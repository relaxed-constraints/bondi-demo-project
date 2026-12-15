"""Exercise real BONDI generation and serialization using a tiny sample."""

import json
import runpy
from collections import Counter
from pathlib import Path
from unittest.mock import MagicMock, patch

import yanex
from bondi import MongoConnection
from bondi.mongodb import (
    MongoAggregateQuery,
    MongoCollectionRef,
    MongoExecutor,
    MongoFindQuery,
    MongoQueryPattern,
)
from bondi.workload import Workload, WorkloadEntry

from bondi_demo.workload import generate_workload


def test_generate_workload():
    connection = MongoConnection("mongodb://localhost:27019/")
    collection = MongoCollectionRef("bondi_demo", "electric_vehicles")
    executor = MagicMock(spec=MongoExecutor)
    executor.run.return_value.documents = [
        {"Make": "TESLA", "Model Year": 2020, "Range": 300},
        {"Make": "FORD", "Model Year": 2023, "Range": 200},
        {"Make": "BMW", "Model Year": 2021, "Range": 250},
    ]
    with patch.object(MongoExecutor, "from_connection") as connect:
        connect.return_value.__enter__.return_value = executor
        workload, patterns = generate_workload(connection, collection, sample_size=3)

    connect.assert_called_once_with(connection)
    executor.run.assert_called_once_with(
        MongoAggregateQuery(collection=collection, pipeline=[{"$sample": {"size": 3}}]),
        collect_results=True,
    )
    assert all(entry.query.collection == collection for entry in workload)
    assert Counter(entry.pattern_id for entry in workload) == dict.fromkeys(range(5), 20)
    assert all(1 <= len(entry.query.filter) <= 3 for entry in workload)


def test_workload_experiment(tmp_path):
    connection = MongoConnection("mongodb://localhost:27019/")
    collection = MongoCollectionRef("bondi_demo", "electric_vehicles")
    queries = [MongoFindQuery(collection, {"Make": make}) for make in ("FORD", "BMW")]
    workload = Workload([WorkloadEntry(query, pattern_id=0) for query in queries])
    patterns = [MongoQueryPattern.from_query(queries[0])]

    manifest = {
        "uri": connection.uri,
        "namespace": "bondi_demo.electric_vehicles",
    }
    artifact = tmp_path / "workload.jsonl"

    saved = {}

    def save(obj, filename, *, saver=None):
        if filename == "workload.jsonl":
            saver(obj, artifact)
        else:
            saved[filename] = json.loads(json.dumps(obj))

    with (
        patch.object(yanex, "assert_dependency") as assert_dependency,
        patch.object(yanex, "load_artifact", return_value=manifest) as load_artifact,
        patch.object(yanex, "get_params", return_value={"seed": 42}),
        patch.object(yanex, "save_artifact", side_effect=save),
        patch.object(yanex, "log_metrics") as metrics,
        patch(
            "bondi_demo.workload.generate_workload", return_value=(workload, patterns)
        ) as generate,
    ):
        script = Path(__file__).resolve().parents[1] / "experiments/workload.py"
        runpy.run_path(str(script), run_name="__main__")

    assert_dependency.assert_called_once_with("prepare_db.py", "prepare")
    load_artifact.assert_called_once_with("dataset_manifest.json")
    generate.assert_called_once_with(connection=connection, collection=collection, seed=42)
    assert metrics.call_args.args[0]["query_count"] == 2
    assert metrics.call_args.args[0]["pattern_count"] == 1
    assert [MongoQueryPattern.from_dict(row) for row in saved["patterns.jsonl"]] == patterns
    restored = Workload.load(artifact)
    assert [entry.query.to_json() for entry in restored] == [
        entry.query.to_json() for entry in workload
    ]
    assert [entry.pattern_id for entry in restored] == [entry.pattern_id for entry in workload]
