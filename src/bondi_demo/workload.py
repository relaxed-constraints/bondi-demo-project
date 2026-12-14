"""Generate a workload from observed values in a MongoDB collection."""

from bondi.mongodb import (
    MongoCollectionRef,
    MongoGenerationConfig,
    MongoQueryPattern,
    MongoWorkloadGenerator,
)
from bondi.schema import Schema
from bondi.workload import Workload
from pymongo.collection import Collection


def generate_workload(
    collection: Collection,
    *,
    num_patterns: int = 5,
    instances_per_pattern: int = 20,
    min_predicates: int = 1,
    max_predicates: int = 3,
    sample_size: int = 10000,
    include_fields: list[str] | None = None,
    seed: int = 42,
) -> tuple[Workload, list[MongoQueryPattern]]:
    """Sample schema values and generate find queries without selectivity constraints.

    Args:
        collection: The MongoDB collection to generate the workload from.
        num_patterns: The number of query patterns to generate.
        instances_per_pattern: The number of query instances per pattern.
        min_predicates: The minimum number of predicates per query.
        max_predicates: The maximum number of predicates per query.
        sample_size: The number of documents to sample for schema inference.
        include_fields: A list of fields to include in the queries.
        seed: The random seed for workload generation.

    Returns:
        A tuple containing the generated workload and the list of query patterns.
    """

    # sample documents from the MongoDB collection to infer the schema
    with collection.aggregate([{"$sample": {"size": sample_size}}]) as documents:
        schema = Schema.from_documents(documents, values="distinct")

    # generate a random workload
    generator = MongoWorkloadGenerator(
        collection=MongoCollectionRef(collection.database.name, collection.name),
        schema=schema,
        config=MongoGenerationConfig(
            min_predicates=min_predicates,
            max_predicates=max_predicates,
            include_fields=include_fields,
            limit_probability=0.7,  # fixed for these experiments
            sort_probability=0.5,  # fixed for these experiments
        ),
    )
    workload, patterns = generator.generate(
        num_patterns=num_patterns,
        instances_per_pattern=instances_per_pattern,
        seed=seed,
        return_patterns=True,
    )

    return workload, patterns
