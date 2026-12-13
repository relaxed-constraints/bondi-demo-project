# Installation

Use Python 3.11 or newer and Git. Install Docker with Compose v2 if you plan to
run database experiments.

## Clone the project

```sh
git clone https://github.com/relaxed-constraints/bondi-demo-project.git
cd bondi-demo-project
```

## Create an environment and install

=== "uv"

    Install [uv](https://docs.astral.sh/uv/getting-started/installation/) first.

    ```sh
    uv sync --locked
    source .venv/bin/activate
    ```

=== "pip"

    ```sh
    python -m venv .venv
    source .venv/bin/activate
    python -m pip install --upgrade pip
    python -m pip install -e .
    ```

    pip reads dependencies from `pyproject.toml`. It does not use `uv.lock`.

On Windows PowerShell, use `.venv\Scripts\Activate.ps1` to activate the environment.
The examples assume an activated environment and commands run from the repository root.

Continue with the [Quickstart](quickstart.md).
