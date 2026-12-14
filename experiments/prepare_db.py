"""Prepare a MongoDB collection and record its location for subsequent experiments."""

import yanex
from bondi.data import load_hf_dataset
from bondi.deployment import deploy_mongodb
from bondi.mongodb import MongoCollectionRef


def main():
    params = yanex.get_params()

    # Leave MongoDB running for workload generation and benchmarking.
    deployment = deploy_mongodb(
        "bondi-demo",
        port=params["port"],
        version=params["mongodb_version"],
    )
    print(f"> Deployed MongoDB at {deployment.uri}")

    collection = MongoCollectionRef(params["database"], params["collection"])
    namespace = f"{collection.database}.{collection.collection}"

    print(f"> Loading {params['dataset_config']} from Hugging Face {params['dataset_repo']}")
    result = load_hf_dataset(
        params["dataset_repo"],
        dataset=params["dataset_config"],
        split=params["dataset_split"],
        connection=deployment.connection,
        collection=collection,
        mode=params["mode"],
        batch_size=params["batch_size"],
    )

    count = result.destinations[namespace]
    print(f"> Imported {count} records into {namespace}")

    manifest = {
        "dataset_repo": params["dataset_repo"],
        "dataset_config": params["dataset_config"],
        "dataset_split": params["dataset_split"],
        "namespace": namespace,
        "population": count,
        "uri": deployment.uri,
        "deployment_name": deployment.name,
        "deployment_image": deployment.image,
    }

    yanex.save_artifact(manifest, "dataset_manifest.json")
    yanex.log_metrics({"imported_records": count})


if __name__ == "__main__":
    main()
