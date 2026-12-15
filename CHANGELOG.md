# Changelog

## Unreleased

- Change `generate_workload()` to accept a BONDI `MongoConnection` and
  `MongoCollectionRef` in place of a PyMongo collection. Use BONDI's
  executor for sampling in both the experiment and notebook example.

- Replace the results notebook with a core comparison and an optional
  investigation of query performance. Include executed examples and
  matching tutorial pages for both notebooks.

- Default to ten measured workload repetitions after one warm-up. Report
  available index sets from the configuration when a selection is missing
  or unknown. Walk through benchmark measurements and Yanex sweeps.

- Move dataset selection, batch size and MongoDB version
  into `experiments/configs/prepare.yaml`. Replace `reset` with BONDI's
  `mode` setting and remove `bondi_demo.data`. The preparation script now
  calls BONDI directly and records the reported count without requiring a
  known dataset size. Update Prepare data to walk through both files.

- Upgrade to BONDI `>=0.4.3,<0.5.0`. Pass `MongoConnection` settings through
  dataset loading and benchmarking, use executor `from_connection()`, and
  use the workload generator's `collection=` argument.

- Upgrade relcon-docs to 0.1.7 and apply shared Markdown defaults, including SmartSymbols arrows.

- Inherit shared image lightboxes and allow relcon-docs updates within
  `>=0.1.0,<1.0.0`, retaining the lockfile for reproducible documentation builds.

- Inline BONDI index replacement in the benchmark experiment and remove the
  redundant `apply_indexes` wrapper.

- Upgrade to BONDI 0.3.8 and its renamed index lifecycle APIs.


- Install relcon-docs 0.1.0 from PyPI and enable shared heading permalinks.

- Update relcon-docs to inherit alphabetical API members and exclude private members.

- Adopt pinned relcon-docs defaults, assets and reusable deployment workflow;
  preserve tutorial navigation and remove duplicate theme configuration and CSS.

- Add a Zensical documentation scaffold, API reference and GitHub workflows.
- Upgrade to BONDI 0.3.1 and Yanex 0.7.0.
- Update BONDI deployment commands to the current CLI.
