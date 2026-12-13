"""Download the EV dataset into a MongoDB collection."""

from bondi import MongoConnection
from bondi.data import load_hf_dataset
from bondi.mongodb import MongoCollectionRef

DATASET_REPO = "origami-ml/jsynth-data"
DATASET_CONFIG = "electric_vehicles"
DATASET_SPLIT = "train"
EXPECTED_RECORDS = 189010
BATCH_SIZE = 1000


def load_ev_dataset(
    connection: MongoConnection,
    database: str,
    collection: str,
    *,
    reset: bool = False,
) -> int:
    """Load the EV training split through BONDI and verify its reported count.

    Args:
        connection: BONDI connection settings for the destination MongoDB instance.
        database: Name of the MongoDB database to use.
        collection: Name of the MongoDB collection to use.
        reset: Replace existing documents while preserving indexes when True.
            Defaults to False, which requires an empty collection.

    Returns:
        The number of inserted records reported by BONDI, verified against
        EXPECTED_RECORDS (189010).

    Raises:
        ValueError: If the demo collection is nonempty and reset is False, or BONDI's
            reported insertion count does not match EXPECTED_RECORDS.
    """

    result = load_hf_dataset(
        DATASET_REPO,
        connection=connection,
        collection=MongoCollectionRef(database, collection),
        dataset=DATASET_CONFIG,
        split=DATASET_SPLIT,
        mode="replace" if reset else "create",
        batch_size=BATCH_SIZE,
    )

    insert_count = result.destinations[f"{database}.{collection}"]

    if insert_count != EXPECTED_RECORDS:
        raise ValueError(
            f"Expected {EXPECTED_RECORDS} records, but only {insert_count} were inserted."
        )

    return insert_count
