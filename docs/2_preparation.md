# Prepare data

We'll use BONDI to deploy **MongoDB 8.0.16** and import the
[electric vehicle registrations](1_overview.md#dataset). We'll also learn
how to configure a Yanex experiment and record enough information for
the next experiment to find the data.

## Files used in this chapter

Open these two files in your editor to follow along.

| File | Purpose |
| --- | --- |
| [`experiments/configs/prepare.yaml`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/experiments/configs/prepare.yaml) | Selects the dataset, database and import settings |
| [`experiments/prepare_db.py`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/experiments/prepare_db.py) | Deploys MongoDB, loads the data and records the results |

Note that the included implementation is already complete.
The blocks labelled with filenames
below are excerpts to read. You don't need to copy or edit them.
When you're ready, [run the experiment](#run-your-first-experiment) from
the terminal, then try a few queries yourself.

!!! tip "When should we write our own reusable functions?"

    Whether to combine several operations into a reusable function depends
    on the complexity of the task and whether we expect to perform it in
    other contexts, such as an interactive notebook, an automated test or
    another experiment.

    In this preparation step, deploying MongoDB and loading a dataset are
    straightforward operations already provided by BONDI's API. We can
    call these functions directly from the experiment script. If our data
    preparation involved additional steps, such as cleaning, transforming
    or validating the data, we might choose to encapsulate those steps in
    a reusable function in the `bondi_demo` package.

    In [Generate workloads](3_workload.md), we'll combine sampling,
    schema inference and query generation into a single procedure that
    we may also want to run interactively in a notebook. That's where
    we'll introduce our first reusable function in `bondi_demo`.

## Understand the configuration

Start with `prepare.yaml`. YAML is a text format for configuration files.
Each setting pairs a parameter name with its value. Lines beginning with
`#` are comments.

```yaml title="experiments/configs/prepare.yaml" linenums="1"
# MongoDB deployment
port: 27017
mongodb_version: "8.0.16"

# Destination
database: bondi_demo
collection: electric_vehicles

# Hugging Face dataset
dataset_repo: origami-ml/jsynth-data
dataset_config: electric_vehicles
dataset_split: train

# Loading
mode: replace  # Replace existing documents and retain indexes.
batch_size: 1000
```

The first two groups describe **where the data goes**. We'll run MongoDB
on port `27017` and put the registrations in the `electric_vehicles`
collection of the `bondi_demo` database. If another service uses that port,
choose an available one before creating the deployment.

The next group describes **which data to load**.
[Hugging Face](https://huggingface.co/docs/hub/datasets) hosts the version
of the dataset we'll use. Three settings identify the records we want.

| Setting | Value | What it selects |
| --- | --- | --- |
| Repository | [`origami-ml/jsynth-data`](https://huggingface.co/datasets/origami-ml/jsynth-data) | A published group of datasets |
| Configuration | `electric_vehicles` | The vehicle registrations within that repository |
| Split | `train` | The subset containing the 189,010 records |

The name `train` comes from the way the publisher organised the data for machine learning tasks (`train` and `test` splits).
Here we're using just the `train` records to benchmark queries.

The final two settings control how BONDI writes the documents.

??? tip "Why store parameters in a separate config file?"

    A good practice when designing experiments is to keep any parameter
    that we might want to change during our research in a configuration
    file rather than hard-coding it in the source code.

    This allows us to run the same experiment with different settings
    without modifying the implementation. We can either edit the YAML
    file or override individual parameters on the command line using
    Yanex's `--param` option.

    Separating parameters from code also helps with **reproducibility**.
    Yanex records the parameter values used in each experiment, including
    any command-line overrides. Even if we change the configuration file
    later, we can still look up the exact settings used in an earlier run
    and compare them across experiments.

    If we hard-coded these values and edited the source code between
    runs, keeping track of which settings produced which results would
    be considerably more difficult.

## Walk through the experiment script

Now switch to `experiments/prepare_db.py`. We'll follow its `main()`
function in execution order.

### Read the parameters

```python title="experiments/prepare_db.py" linenums="3"
import yanex
from bondi.data import load_hf_dataset
from bondi.deployment import deploy_mongodb
from bondi.mongodb import MongoCollectionRef


def main():
    params = yanex.get_params()
```

[Yanex](https://relaxed-constraints.github.io/yanex/) reads the configuration
file when we run the experiment. `get_params()` returns the parameters as
a Python dictionary. For example, `params["port"]` gives us `27017`.
Yanex also records these settings with the run, so we can look them up later
even if we change the file.

### Deploy MongoDB

```python title="experiments/prepare_db.py" linenums="13"
deployment = deploy_mongodb(
    "bondi-demo",
    port=params["port"],
    version=params["mongodb_version"],
)
print(f"> Deployed MongoDB at {deployment.uri}")
```

BONDI's [`deploy_mongodb()`](https://relaxed-constraints.github.io/bondi/reference/deployment/#bondi.deployment.deploy_mongodb)
uses Docker to start a local MongoDB server and waits until it's ready.
We give the deployment a name so we can return to it later. If a matching
deployment already exists, BONDI reuses it.

The function returns a [`Deployment`](https://relaxed-constraints.github.io/bondi/reference/deployment/#bondi.deployment.Deployment)
object. Its `uri` attribute gives us the address of the server, and
`image` identifies the Docker image used for this run.

??? question "What happens when the script finishes?"

    MongoDB keeps running in its Docker container. This lets us generate
    queries and benchmark indexes in later experiments. We can stop the
    deployment between sessions and start it again with its data intact.

    Removing a deployment deletes its data by default. For this tutorial,
    leave the deployment in place. See [Managing deployments](https://relaxed-constraints.github.io/bondi/deployment/)
    for more on the lifecycle.

### Identify the destination collection

```python title="experiments/prepare_db.py" linenums="20"
collection = MongoCollectionRef(params["database"], params["collection"])
namespace = f"{collection.database}.{collection.collection}"
```

A single MongoDB server can host several databases, each containing several
collections. To tell BONDI where to write the registrations, we need two
pieces of information.

- [`deployment.connection`](https://relaxed-constraints.github.io/bondi/reference/deployment/#bondi.deployment.Deployment.connection)
  gives us a [`MongoConnection`](https://relaxed-constraints.github.io/bondi/reference/connection/#bondi.MongoConnection)
  with the settings a client needs to reach the server.
- [`MongoCollectionRef`](https://relaxed-constraints.github.io/bondi/reference/mongodb/queries/#bondi.mongodb.MongoCollectionRef)
  identifies the database and collection on that server. Creating this
  reference doesn't write any data.

Notice the difference between `bondi-demo` (the deployment name) and
`bondi_demo` (the database name). Together, the database and collection
names form the **namespace** `bondi_demo.electric_vehicles`.

### Load the dataset from Hugging Face

```python title="experiments/prepare_db.py" linenums="24"
result = load_hf_dataset(
    params["dataset_repo"],
    dataset=params["dataset_config"],
    split=params["dataset_split"],
    connection=deployment.connection,
    collection=collection,
    mode=params["mode"],
    batch_size=params["batch_size"],
)
```

[`load_hf_dataset()`](https://relaxed-constraints.github.io/bondi/reference/data/#bondi.data.load_hf_dataset)
brings the two halves of the configuration together. The repository,
configuration and split select the source records. The connection and
collection specify their destination.

BONDI downloads and decodes the records, then writes them in batches of up
to 1,000 documents. Batching reduces the number of trips to the server.
The loading mode determines what happens if we repeat the experiment.

| Mode | Behaviour |
| --- | --- |
| `replace` | Replace the existing documents and preserve the indexes |
| `create` | Refuse to load into a collection that already contains documents |

### Report the number of imported documents

The loader returns a [`LoadDataResult`](https://relaxed-constraints.github.io/bondi/reference/data/#bondi.data.LoadDataResult).
Its `destinations` mapping gives us the number of acknowledged writes for
each destination. We can look up our collection by its namespace.

```python title="experiments/prepare_db.py" linenums="34"
count = result.destinations[namespace]
print(f"> Imported {count} records into {namespace}")
```

### Record the results

The next experiment needs to know which collection to sample. We record
its location alongside the source settings, count and deployment details
in a dictionary called `manifest`.

```python title="experiments/prepare_db.py" linenums="37"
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
```

We save two outputs for different purposes.

- **Metric.** `imported_records` lets us compare dataset sizes across runs.
- **Artifact.** `dataset_manifest.json` is a file the next experiment can
  read to find the collection without copying connection details by hand.

??? question "How can we write tests for this script without starting MongoDB?"

    [`tests/test_prepare_experiment.py`](https://github.com/relaxed-constraints/bondi-demo-project/blob/main/tests/test_prepare_experiment.py)
    substitutes simulated deployment and loading calls for the real ones. This is called **mocking**.
    We can check that a different configuration reaches BONDI and that the
    script saves no metric or manifest if the loader raises an error.

## Run your first experiment

Complete [Installation](installation.md), activate the project's Python
environment and make sure Docker is running. Start in the project root.

Run these commands in your terminal.

```sh
cd experiments
yanex run prepare_db.py --config configs/prepare.yaml --name "1-prepare"
```

The first command takes you into the directory containing the scripts.
Keep this terminal open for the next chapter.

| Part of the command | Purpose |
| --- | --- |
| `yanex run prepare_db.py` | Run the script and track the experiment |
| `--config configs/prepare.yaml` | Read the parameters from our configuration file |
| `--name "1-prepare"` | Give the run a name that's easy to recognise |

The first run may take a few minutes while Docker downloads the MongoDB
image and Hugging Face caches the dataset. Look for output like this.

```text
> Imported 189010 records into bondi_demo.electric_vehicles
✓ Experiment completed successfully: 15067bff
```

!!! tip "`yanex run` help"

    Run `yanex run --help` to see all available options for the `yanex run` command.
    It will also show short notations for the options, such as `-c` for `--config`,
    which we'll use in the subsequent steps.


!!! tip "Keep your experiment ID"

    `1-prepare` is the name we chose. `15067bff` is an example of the
    unique ID Yanex assigns to a run. Substitute **your own ID** in the
    examples below. We'll use it again when we generate the workload.


## Inspect the results

### Check the collection directly

In the same terminal, enter `python` to start an interactive Python session.
Use [PyMongo](https://pymongo.readthedocs.io/en/stable/), the MongoDB driver for Python,
to count the documents independently of the loader. The example uses the
default port and namespace. Adjust them if you changed the configuration.
**Try this in the Python session** or in a notebook using the project's environment.

```python
from pymongo import MongoClient

with MongoClient("mongodb://127.0.0.1:27017/") as client:
    collection = client.bondi_demo.electric_vehicles
    print(collection.count_documents({}))
    print(collection.find_one())
```

Press Enter on a blank line to finish the `with` block. The empty filter
`{}` matches every document, so the count should match the number printed
by the preparation script. Compare
the fields in the document with the [example in the Overview](1_overview.md#dataset).
You may see a different vehicle. Enter `exit()` to return to the terminal.

??? tip "Prefer the MongoDB shell?"

    If you have [mongosh](https://www.mongodb.com/docs/mongodb-shell/) installed,
    start it with `mongosh` for the default local port. At its prompt, run

    ```javascript
    use bondi_demo
    db.electric_vehicles.countDocuments()
    db.electric_vehicles.findOne()
    ```

    Enter `exit` to leave the shell.

### Inspect the Yanex run

Run these commands in your terminal, replacing `15067bff` with your ID.

```sh
yanex list
yanex show 15067bff
yanex open 15067bff
```

Use `list` to find your run, `show` to check its parameters and the
`imported_records` metric, and `open` to browse its directory. Look in
`artifacts/` for `dataset_manifest.json`. With the default settings it
will look similar to this.

```json
{
  "dataset_repo": "origami-ml/jsynth-data",
  "dataset_config": "electric_vehicles",
  "dataset_split": "train",
  "namespace": "bondi_demo.electric_vehicles",
  "population": 189010,
  "uri": "mongodb://127.0.0.1:27017/",
  "deployment_name": "bondi-demo",
  "deployment_image": "mongo:8.0.16"
}
```

## Exercises

Try these in a Python session or notebook using the project's environment.
The examples assume you use your own experiment ID and the default deployment.

1. Retrieve the manifest using `get_experiment()`, `load_artifact()` and `get_metric()` from the [Yanex Results API](https://relaxed-constraints.github.io/yanex/api/results/).
   Does its `population` match the `imported_records` metric?

    ??? tip "Show one solution"

        ```python
        import yanex.results as yr

        experiment = yr.get_experiment("15067bff")
        manifest = experiment.load_artifact("dataset_manifest.json")
        recorded_count = experiment.get_metric("imported_records")
        print(manifest["population"], recorded_count)
        ```

2. Use the manifest from exercise 1 to connect to MongoDB. How many
   registrations match the Tesla filter from the Overview?

    ??? tip "Show one solution"

        ```python
        from pymongo import MongoClient

        database, name = manifest["namespace"].split(".", 1)
        with MongoClient(manifest["uri"]) as client:
            print(client[database][name].count_documents({"Make": "TESLA"}))
        ```

3. Optional practice with deployment management. Stop the demo deployment via Python
   using [BONDI's Deployment API](https://relaxed-constraints.github.io/bondi/reference/deployment/),
   then restart it from the terminal (using the `bondi` CLI) and check the count again.

    ??? tip "Show one solution"

        Use [`get_deployment()`](https://relaxed-constraints.github.io/bondi/reference/deployment/#bondi.deployment.get_deployment)
        to retrieve the deployment and [`stop()`](https://relaxed-constraints.github.io/bondi/reference/deployment/#bondi.deployment.Deployment.stop)
        to stop it without deleting the data.

        ```python
        from bondi.deployment import get_deployment

        demo = get_deployment(manifest["deployment_name"])
        demo.stop()
        ```

        Return to the terminal and restart the deployment.

        ```sh
        bondi deployment start bondi-demo
        ```

        Repeat the collection count above to confirm that the data is still there.

## Next steps

Leave MongoDB running. In [Generate workloads](3_workload.md), we'll use
your preparation experiment ID to retrieve the manifest and generate queries
against the collection you just populated.
