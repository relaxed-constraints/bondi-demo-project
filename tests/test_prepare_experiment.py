"""Exercise preparation with the real configuration and simulated database calls."""

import runpy
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yaml
import yanex
from bondi import MongoConnection
from bondi.data import LoadDataResult
from bondi.mongodb import MongoCollectionRef

SCRIPT = Path(__file__).resolve().parents[1] / "experiments" / "prepare_db.py"


@pytest.fixture
def preparation():
    params = yaml.safe_load((SCRIPT.parent / "configs/prepare.yaml").read_text())
    deployment = MagicMock(uri="mongodb://127.0.0.1:27019/", image="mongo:test")
    deployment.name = "bondi-demo"
    deployment.connection = MongoConnection(deployment.uri)
    with (
        patch.object(yanex, "get_params", return_value=params),
        patch.object(yanex, "save_artifact") as save,
        patch.object(yanex, "log_metrics") as metrics,
        patch("bondi.deployment.deploy_mongodb", return_value=deployment) as deploy,
        patch("bondi.data.load_hf_dataset", autospec=True) as load,
    ):
        yield params, deploy, load, save, metrics
        deployment.stop.assert_not_called()
        deployment.remove.assert_not_called()


@pytest.mark.parametrize("custom", [False, True])
def test_prepare_from_config(preparation, custom):
    params, deploy, load, save, metrics = preparation
    if custom:
        params.update(
            port=27019,
            mongodb_version="8.0.15",
            database="custom_demo",
            collection="vehicles.snapshot",
            dataset_repo="example/vehicles",
            dataset_config="trucks",
            dataset_split="test",
            mode="create",
            batch_size=10,
        )

    namespace = f"{params['database']}.{params['collection']}"
    count = 42 if custom else 189010
    load.return_value = LoadDataResult("mongodb", destinations={namespace: count})
    runpy.run_path(str(SCRIPT), run_name="__main__")

    deployment = deploy.return_value
    deploy.assert_called_once_with(
        "bondi-demo", port=params["port"], version=params["mongodb_version"]
    )
    load.assert_called_once_with(
        params["dataset_repo"],
        dataset=params["dataset_config"],
        split=params["dataset_split"],
        connection=deployment.connection,
        collection=MongoCollectionRef(params["database"], params["collection"]),
        mode=params["mode"],
        batch_size=params["batch_size"],
    )
    save.assert_called_once_with(
        {
            "dataset_repo": params["dataset_repo"],
            "dataset_config": params["dataset_config"],
            "dataset_split": params["dataset_split"],
            "namespace": namespace,
            "population": count,
            "uri": deployment.uri,
            "deployment_name": deployment.name,
            "deployment_image": deployment.image,
        },
        "dataset_manifest.json",
    )
    metrics.assert_called_once_with({"imported_records": count})


@pytest.mark.parametrize(
    "failure",
    [ValueError("collection already exists"), RuntimeError("write failed"), KeyboardInterrupt()],
)
def test_failed_import_prevents_publication(preparation, failure):
    _, _, load, save, metrics = preparation
    load.side_effect = failure
    with pytest.raises(type(failure)) as raised:
        runpy.run_path(str(SCRIPT), run_name="__main__")
    assert raised.value is failure
    load.assert_called_once()
    save.assert_not_called()
    metrics.assert_not_called()
