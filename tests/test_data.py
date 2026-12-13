"""Verify the EV loader's BONDI arguments and record-count validation."""

from unittest.mock import patch

import pytest
from bondi import MongoConnection
from bondi.data import LoadDataResult
from bondi.mongodb import MongoCollectionRef

from bondi_demo import data

DATABASE = "custom_demo"
COLLECTION = "vehicles.snapshot"


@pytest.fixture
def loading():
    connection = MongoConnection("mongodb://example", username="researcher", password="p@ss:/%")
    receipt = LoadDataResult(
        "mongodb", destinations={f"{DATABASE}.{COLLECTION}": data.EXPECTED_RECORDS}
    )
    with patch.object(data, "load_hf_dataset", autospec=True, return_value=receipt) as load:
        yield connection, load


@pytest.mark.parametrize("reset,mode", [(False, "create"), (True, "replace")])
def test_bondi_receives_source_and_destination(loading, reset, mode):
    connection, load = loading
    assert (
        data.load_ev_dataset(connection, DATABASE, COLLECTION, reset=reset) == data.EXPECTED_RECORDS
    )
    load.assert_called_once_with(
        data.DATASET_REPO,
        connection=connection,
        collection=MongoCollectionRef(DATABASE, COLLECTION),
        dataset="electric_vehicles",
        split="train",
        mode=mode,
        batch_size=data.BATCH_SIZE,
    )


def test_default_mode_requires_a_new_collection(loading):
    connection, load = loading
    data.load_ev_dataset(connection, DATABASE, COLLECTION)
    assert load.call_args.kwargs["mode"] == "create"


@pytest.mark.parametrize(
    "failure",
    [ValueError("collection already exists"), RuntimeError("write failed"), KeyboardInterrupt()],
)
def test_bondi_failures_propagate(loading, failure):
    connection, load = loading
    load.side_effect = failure
    with pytest.raises(type(failure)) as raised:
        data.load_ev_dataset(connection, DATABASE, COLLECTION)
    assert raised.value is failure
    load.assert_called_once()


@pytest.mark.parametrize("count", [0, data.EXPECTED_RECORDS - 1, data.EXPECTED_RECORDS + 1])
def test_wrong_insert_count_is_rejected(loading, count):
    connection, load = loading
    load.return_value = LoadDataResult("mongodb", destinations={f"{DATABASE}.{COLLECTION}": count})
    with pytest.raises(ValueError, match=rf"Expected {data.EXPECTED_RECORDS} records"):
        data.load_ev_dataset(connection, DATABASE, COLLECTION)
