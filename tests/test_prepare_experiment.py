"""Check the thin Yanex layer without starting Docker or a real experiment."""

import runpy
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
import yanex
from bondi import MongoConnection

from bondi_demo import data

SCRIPT = Path(__file__).resolve().parents[1] / "experiments" / "prepare_db.py"


@pytest.mark.parametrize("reset", [False, True])
@pytest.mark.parametrize("fail", [False, True])
def test_manifest_only_saved_after_success(fail, reset):
    deployment = MagicMock(uri="mongodb://127.0.0.1:27019/", image="mongo:test")
    deployment.name = "bondi-demo"
    deployment.connection = MongoConnection(deployment.uri)
    with (
        patch.object(
            yanex,
            "get_param",
            side_effect=lambda key, default=None: {
                "port": 27019,
                "database": "custom_demo",
                "collection": "vehicles.snapshot",
                "reset": reset,
            }.get(key, default),
        ),
        patch.object(yanex, "save_artifact") as save,
        patch.object(yanex, "log_metrics") as metrics,
        patch.object(
            data, "load_ev_dataset", autospec=True, return_value=data.EXPECTED_RECORDS
        ) as importer,
        patch("bondi.deployment.deploy_mongodb", return_value=deployment) as deploy,
    ):
        if fail:
            importer.side_effect = ValueError("wrong count")
            with pytest.raises(ValueError, match="wrong count"):
                runpy.run_path(str(SCRIPT), run_name="__main__")
            save.assert_not_called()
            metrics.assert_not_called()
        else:
            runpy.run_path(str(SCRIPT), run_name="__main__")
            save.assert_called_once_with(
                {
                    "dataset_repo": data.DATASET_REPO,
                    "dataset_config": "electric_vehicles",
                    "dataset_split": "train",
                    "namespace": "custom_demo.vehicles.snapshot",
                    "population": data.EXPECTED_RECORDS,
                    "uri": deployment.uri,
                    "deployment_name": "bondi-demo",
                    "deployment_image": "mongo:test",
                },
                "dataset_manifest.json",
            )
            metrics.assert_called_once_with({"imported_records": data.EXPECTED_RECORDS})
        importer.assert_called_once_with(
            deployment.connection, "custom_demo", "vehicles.snapshot", reset=reset
        )
        deploy.assert_called_once_with("bondi-demo", port=27019)
        deployment.stop.assert_not_called()
        deployment.remove.assert_not_called()
