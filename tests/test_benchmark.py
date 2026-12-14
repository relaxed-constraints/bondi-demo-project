"""Test index replacement and the measurement boundary without a database."""

import runpy
from pathlib import Path
from unittest.mock import MagicMock, call, patch

import pytest
import yanex
from bondi import FieldIndex, IndexSet, MongoConnection
from bondi.execution import ExecutionResult
from bondi.mongodb import MongoCollectionRef, MongoFindQuery
from bondi.workload import Workload, WorkloadEntry

from bondi_demo.benchmark import benchmark_workload


@pytest.fixture
def workload():
    return Workload(
        [
            WorkloadEntry(
                MongoFindQuery(MongoCollectionRef("demo", "cars"), {"Make": "FORD"}), pattern_id=0
            )
        ]
    )


def test_config_index_sets_roundtrip(tmp_path):
    import yaml

    root = Path(__file__).resolve().parents[1]
    config = yaml.safe_load((root / "experiments/configs/benchmark.yaml").read_text())
    expected = {"baseline": 0, "single": 5, "compound": 4}
    for name, count in expected.items():
        indexes = IndexSet.from_dict({"cars": config["indexes"][name]})
        indexes.save(tmp_path / "indexes.json")
        assert IndexSet.load(tmp_path / "indexes.json").to_dict() == indexes.to_dict()
        assert len(indexes["cars"]) == count
        assert all(type(index) is FieldIndex for index in indexes["cars"])
    compound = IndexSet.from_dict({"cars": config["indexes"]["compound"]})
    assert compound["cars"][0].keys == (("Make", 1), ("Model Year", 1))


def test_warmup_excluded_and_failures_retained(workload):
    executor = MagicMock()
    executor.run_workload.side_effect = [
        [ExecutionResult(100, row_count=2)],
        [ExecutionResult(5, row_count=2)],
        [ExecutionResult(10, error=TimeoutError("too slow"))],
    ]
    connection = MongoConnection("mongodb://localhost", username="researcher", password="p@ss:/%")
    with patch("bondi_demo.benchmark.MongoExecutor.from_connection", autospec=True) as connect:
        connect.return_value.__enter__.return_value = executor
        rows = benchmark_workload(connection, workload, repetitions=2)
    assert [row["elapsed_ms"] for row in rows] == [5, 10]
    assert [row["status"] for row in rows] == ["success", "timeout"]
    assert rows[1]["error"] == "too slow"
    assert rows[0]["pattern_id"] == 0
    connect.assert_called_once_with(
        connection, concurrency=1, continue_on_error=True, timeout_seconds=60
    )
    connect.return_value.__exit__.assert_called_once()


@pytest.mark.parametrize("failed", [False, True])
def test_experiment_saves_measurements_before_reporting(workload, failed, tmp_path):
    rows = [{"repetition": 0, "elapsed_ms": 5, "status": "error" if failed else "success"}]
    with (
        patch.object(yanex, "assert_dependency") as assert_dependency,
        patch.object(
            yanex,
            "load_artifact",
            side_effect=[workload, {"uri": "mongodb://localhost", "namespace": "demo.cars"}],
        ) as load_artifact,
        patch.object(
            yanex,
            "get_params",
            return_value={
                "indexes": {"baseline": []},
                "warmups": 0,
                "repetitions": 1,
                "timeout_seconds": 60,
                "index_set": "baseline",
            },
        ),
        patch.object(yanex, "save_artifact") as save,
        patch.object(yanex, "log_metrics") as log,
        patch("bondi.create_indexes", return_value={"cars": []}) as create,
        patch("bondi_demo.benchmark.benchmark_workload", return_value=rows) as benchmark,
    ):
        script = Path(__file__).resolve().parents[1] / "experiments/benchmark.py"
        if failed:
            with pytest.raises(RuntimeError, match="Some queries failed"):
                runpy.run_path(str(script), run_name="__main__")
            log.assert_not_called()
        else:
            runpy.run_path(str(script), run_name="__main__")
            assert log.call_args.args[0]["median_workload_ms"] == 5
        assert_dependency.assert_called_once_with("workload.py", "workload")
        assert load_artifact.call_args_list == [
            call("workload.jsonl", loader=Workload.load),
            call("dataset_manifest.json"),
        ]
        connection = create.call_args.args[0]
        assert isinstance(connection, MongoConnection)
        assert connection.uri == "mongodb://localhost"
        benchmark.assert_called_once_with(
            connection,
            workload,
            warmups=0,
            repetitions=1,
            timeout_seconds=60,
            verbose=True,
        )
        assert benchmark.call_args.args[0] is connection
        saved_indexes = save.call_args_list[0]
        assert saved_indexes.args[1] == "indexes.json"
        saved_indexes.kwargs["saver"](saved_indexes.args[0], tmp_path / "indexes.json")
        assert IndexSet.load(tmp_path / "indexes.json").to_dict() == {"cars": []}
        assert save.call_args_list[1] == call({"cars": []}, "index_names.json")
        assert save.call_args_list[2] == call(rows, "query_results.jsonl")
        assert create.call_args.kwargs["database"] == "demo"
        assert create.call_args.kwargs["replace"] is True
        assert create.call_args.kwargs["indexes"].to_dict() == {"cars": []}
        assert create.call_args.args[0].uri == "mongodb://localhost"


def test_default_measurement_schedule(workload):
    with patch("bondi_demo.benchmark.MongoExecutor.from_connection") as connect:
        executor = connect.return_value.__enter__.return_value
        executor.run_workload.return_value = [ExecutionResult(5, row_count=2)]
        rows = benchmark_workload(MongoConnection("mongodb://localhost"), workload)

    assert executor.run_workload.call_args_list == [call(workload)] * 11
    assert [row["repetition"] for row in rows] == list(range(10))


@pytest.mark.parametrize(
    "selection, problem",
    [({}, "Missing index_set"), ({"index_set": "typo"}, "Unknown index set 'typo'")],
)
def test_invalid_selection_lists_configured_strategies(workload, selection, problem):
    params = {"indexes": {"baseline": [], "mine": [{"fields": ["Make"]}]}, **selection}
    with (
        patch.object(yanex, "assert_dependency"),
        patch.object(
            yanex,
            "load_artifact",
            side_effect=[workload, {"uri": "mongodb://localhost", "namespace": "demo.cars"}],
        ),
        patch.object(yanex, "get_params", return_value=params),
        patch.object(yanex, "save_artifact") as save,
        patch("bondi.create_indexes") as create,
    ):
        script = Path(__file__).resolve().parents[1] / "experiments/benchmark.py"
        with pytest.raises(ValueError) as exc:
            runpy.run_path(str(script), run_name="__main__")
        assert str(exc.value) == f"{problem}. Available index sets: baseline, mine"
        create.assert_not_called()
        save.assert_not_called()
