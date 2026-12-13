import yanex
from bondi.deployment import deploy_mongodb

from bondi_demo import data


def main():

    # load yanex parameters
    port = yanex.get_param("port", 27017)
    database = yanex.get_param("database", "bondi_demo")
    collection = yanex.get_param("collection", "electric_vehicles")
    reset = yanex.get_param("reset", True)

    # create a mongodb deployment, we keep it running at the end
    deployment = deploy_mongodb("bondi-demo", port=port)
    print(f"> Deployed MongoDB at {deployment.uri}")

    # load the EV dataset into the specified MongoDB collection
    print(f"> Loading {data.DATASET_CONFIG} from Hugging Face {data.DATASET_REPO}")

    count = data.load_ev_dataset(deployment.connection, database, collection, reset=reset)
    print(f"> Imported {count} records into {database}.{collection}")

    manifest = {
        "dataset_repo": data.DATASET_REPO,
        "dataset_config": data.DATASET_CONFIG,
        "dataset_split": data.DATASET_SPLIT,
        "namespace": f"{database}.{collection}",
        "population": count,
        "uri": deployment.uri,
        "deployment_name": deployment.name if deployment else None,
        "deployment_image": deployment.image if deployment else None,
    }

    # Store yanex artifact and log metrics
    yanex.save_artifact(manifest, "dataset_manifest.json")
    yanex.log_metrics({"imported_records": count})


if __name__ == "__main__":
    main()
