# Installation

We'll set up two things on your computer. **Docker** will run the MongoDB
server, and a **virtual Python environment** will contain the tools we use to run
experiments and analyse the results.

You only need to install the project once. If you've already done that,
skip to [Returning to the project](#returning-to-the-project).

## What you'll need

- [Docker](https://docs.docker.com/get-docker/) with Docker Compose
  for BONDI's local database deployments. BONDI will set up MongoDB for you.
- [Git](https://git-scm.com/install/) to download the project.
- **Either** [uv](https://docs.astral.sh/uv/) **or** [pip](https://pip.pypa.io/en/stable/)
  to install the Python packages. We'll choose one in step 3.
- A code editor. We recommend [Visual Studio Code](https://code.visualstudio.com/)
  for exploring the Python code and working with the analysis notebooks.

Open a terminal in the folder where you'd like to keep the project.
Run the commands below one line at a time, using the instructions for your
operating system.

??? question "New to the terminal?"

    A terminal lets you give your computer instructions by typing commands.
    Open Terminal on macOS, PowerShell on Windows, or your usual terminal
    application on Linux. In VS Code, choose **Terminal → New Terminal**.

    Each terminal has a current folder, also called the *working directory*.
    Try `pwd` to see where you are and `ls` to list what's there.
    Use `cd` to change folders. For example, `cd Documents` takes you into
    the Documents folder if it appears in the list. Use `cd ..` to go back
    up one level.

## 1. Install and start Docker

On **macOS or Windows**, [download Docker Desktop](https://docs.docker.com/get-docker/),
install it and open the application. Wait for the Docker engine to start.

On **Linux**, you can use Docker Desktop or install
[Docker Engine](https://docs.docker.com/engine/install/) with the
[Docker Compose plugin](https://docs.docker.com/compose/install/linux/).

Check that both are available from your terminal.

```sh
docker version
docker compose version
```

The first command should report both **Client** and **Server** versions.
The second should print a Docker Compose version. Keep Docker running while
you conduct the database experiments.

??? question "What is a Docker container?"

    A container runs an application with the software it needs in an isolated
    environment. In this tutorial, MongoDB runs in a container and our Python
    code runs on your computer. BONDI uses Docker to start and stop MongoDB
    and connect it to the experiment. This lets us choose a database version
    for the project without installing a system-wide MongoDB server.

??? failure "Docker reports a client version but cannot connect to the server"

    The command you typed runs the Docker client. It needs access to a
    running Docker engine. If you use Docker Desktop, open it and wait until
    it's ready, then try `docker version` again. On Linux, check that the
    service is running and that your account has
    [permission to use Docker](https://docs.docker.com/engine/install/linux-postinstall/).

## 2. Download the project

[Install Git](https://git-scm.com/install/) if you haven't already.
Git keeps track of changes to code. We'll use it to download a local copy
of the demo project.

```sh
git clone https://github.com/relaxed-constraints/bondi-demo-project.git
cd bondi-demo-project
```

The first command creates a folder called `bondi-demo-project`. The second
takes you into it. This is the **project root**. Unless we say otherwise,
run the remaining tutorial commands from here.


## 3. Install the Python project

Our experiment uses several Python **packages**, including BONDI to work
with MongoDB and Yanex to track experiments. We'll install these dependencies
together in a **virtual environment**, a folder called `.venv` that keeps
this project's Python packages separate from those of other projects.

??? question "Why use a virtual environment?"

    Imagine that an older Python project requires pandas 2 and a new one uses
    pandas 3. With a separate environment for each project, you can work on
    both without upgrading or downgrading pandas each time.

    **Creating** the environment sets up its own Python interpreter and a
    place to install packages. **Activating** it tells the current terminal
    to use that interpreter and the commands installed alongside it.
    The environment stays on disk when you close the terminal. Its folder
    may be hidden because its name begins with a dot.

    Learn more in the [Python tutorial on virtual environments](https://docs.python.org/3/tutorial/venv.html).

To create the virtual environment and install the dependencies, we need
to use a Python package manager. We recommend **uv** because it can install Python,
create the environment and install the package versions recorded for this
project in a single command. **pip** is Python's standard package installer.
If you already use it, you can create the environment with Python's `venv`
module and install the project with pip. The rest of the tutorial works
the same way with either choice.

??? question "Why does the choice matter for reproducibility?"

    The file `pyproject.toml` lists the packages we need and the versions
    we can use. For example, `bondi>=0.4.3,<0.5.0` accepts BONDI 0.4.3
    and later releases in the 0.4 series.

    The [lockfile](https://docs.astral.sh/uv/concepts/projects/layout/#the-lockfile),
    `uv.lock`, records the specific versions selected for the project,
    including packages that our dependencies use. With `uv sync --locked`,
    uv checks that the lockfile is up to date and installs from it.
    pip reads `pyproject.toml` and resolves compatible versions independently,
    so two installations made at different times may differ.

=== "uv (recommended)"

    Follow the [uv installation instructions](https://docs.astral.sh/uv/getting-started/installation/).
    If the installer asks you to reopen your terminal, return to the
    `bondi-demo-project` folder before continuing.

    Check that uv is available, then install the project.

    ```sh
    uv --version
    uv sync --locked
    ```

    The project requests Python 3.11 in `.python-version`. If needed, uv
    downloads a suitable interpreter and creates `.venv` for you.

    Activate the environment in this terminal.

    === "macOS / Linux"

        ```sh
        source .venv/bin/activate
        ```

    === "Windows PowerShell"

        ```powershell
        .\.venv\Scripts\Activate.ps1
        ```

=== "pip"

    [Install Python](https://www.python.org/downloads/) if needed. Check
    that the first command below reports **Python 3.11 or newer** before
    running the next two commands to create and activate the environment.

    === "macOS / Linux"

        ```sh
        python3 --version
        python3 -m venv .venv
        source .venv/bin/activate
        ```

    === "Windows PowerShell"

        ```powershell
        py --version
        py -m venv .venv
        .\.venv\Scripts\Activate.ps1
        ```

    With the environment active, update pip and install the project.

    ```sh
    python -m pip install --upgrade pip
    python -m pip install -e .
    ```

    ??? question "What does python -m pip install -e . mean?"

        - `python -m pip` runs the copy of pip associated with the active Python interpreter.
        - `install` tells pip to install a package and its dependencies.
        - `-e` means *editable*. You can change the project's Python source and use the changes the next time you run a script without reinstalling the project.
        - `.` tells pip to look for the project in the current directory.

        See the [Python Packaging User Guide](https://packaging.python.org/en/latest/guides/installing-using-pip-and-virtual-environments/) for more detail.

## 4. Verify the installation

Your terminal prompt may now start with `(.venv)`. Run these commands
in the same terminal, whichever installation method you chose.

```sh
python --version
python -c "import bondi, bondi_demo, yanex; print('Installation successful')"
yanex --version
```

You should see a Python version, the message **Installation successful**
and a Yanex version. The middle command asks Python to load BONDI, the
demo project's own code and Yanex.

??? failure "A command or Python package is missing"

    If your terminal cannot find `uv` after installation, open a new terminal
    and return to the project root. If `python` or `yanex` is missing, or
    Python reports `ModuleNotFoundError`, try activating the environment
    again using the commands below.

    To see which Python interpreter you're using, run the following command.

    ```sh
    python -c "import sys; print(sys.executable)"
    ```

    The path should point inside this project's `.venv` folder. If it
    does and a package is still missing, repeat the installation step
    for your chosen method and check for errors.

## Returning to the project

When you're finished, close the terminal or run `deactivate` to leave the
virtual environment. Your files and installed packages stay in place.

Next time, open a terminal **in the project root** and activate the
environment again. You can skip the download and installation steps.

=== "macOS / Linux"

    ```sh
    source .venv/bin/activate
    ```

=== "Windows PowerShell"

    ```powershell
    .\.venv\Scripts\Activate.ps1
    ```

Remember to start Docker if you'll be running database experiments.

Continue to the [Tutorial overview](1_overview.md) to explore the dataset and see how the project is organised.
