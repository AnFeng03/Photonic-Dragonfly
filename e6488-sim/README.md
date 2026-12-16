# ELEN E6488 simulation image

## Introduction

This repository provides a ready-to-use environment and example experiments for
ELEN E6488: Optical Interconnects. You will use simulation tools to explore how computing systems and
networks perform by changing model settings and comparing results, without
needing access to the actual large computing systems being modeled.

The tools cover several kinds of experiments:

- [ASTRA-sim](https://astra-sim.github.io/astra-sim-docs/): models distributed AI workloads and communication between computing devices. The starter examples compare the time needed to combine data across devices using different network layouts and communication algorithms.
- [Calculon](https://github.com/calculon-ai/calculon): estimates large language model training performance for different hardware specifications, model architectures, and ways of dividing the work across devices. The starter examples explore training time under different network bandwidths, memory configurations, and ways of distributing the model.
- [SST](https://sst-simulator.org/SSTPages/SSTMainDocumentation/): simulates computing systems using configurable models of processors, memory, and networks. The starter code includes examples of communication between servers using SST’s network models and our group’s custom optical circuit switch (OCS) components.

These tools run in a **Linux environment**: the Linux operating system's tools,
libraries, and command-line interface used to run the experiments. **Docker**
provides this environment on your computer so everyone can use the same software
setup. A Docker **image** is a packaged template containing the tools and their
required software; a **container** is an instance of that image in which you run
commands and experiments. The repository's `Dockerfile` is the recipe for building
the image. You can download the prepared image using the instructions below.
For optional background, see Docker's guides to
[images](https://docs.docker.com/get-started/docker-concepts/the-basics/what-is-an-image/),
[containers](https://docs.docker.com/get-started/docker-concepts/the-basics/what-is-a-container/),
and [getting started](https://docs.docker.com/get-started/).

Start by getting the image, then run a container and try one of the starter
experiments below. The table lists the software versions and where each tool is
installed inside the container.

| Tool | Version | Location |
|---|---|---|
| ASTRA-sim, analytical backends (congestion-unaware and congestion-aware), with Chakra | commit 4ce9ecf (Sep 2026) | `/opt/astra-sim` |
| Calculon | commit caa4b11 | `/opt/calculon`, command `calculon` |
| SST core and elements (Merlin, Ember, Firefly, memHierarchy, ...) | 16.0.0 | `/opt/sst` |
| OCS element `reconfig`: `matching_switch`, `matching_schedule_controller`, `matching_switch_endpoint`, `segmented_trace_endpoint` | group code | `/opt/e6488/ocs-element` |
| Starters | | `/opt/e6488/starters` |

## Install Docker Desktop

Docker Desktop supplies the `docker` command and the engine that runs containers.
These instructions use Docker Desktop on Windows and macOS. Install
[Git](https://git-scm.com/downloads) if you do not already have it.
[VS Code](https://code.visualstudio.com/) is an optional editor. Run the commands
below in **PowerShell on Windows** or **zsh on macOS**, either in a standalone
terminal or in VS Code's integrated terminal.

### Windows

1. Install **WSL 2** (Windows Subsystem for Linux). Open **PowerShell as Administrator** and run:

   ```powershell
   wsl --install --no-distribution
   ```

   Restart Windows if prompted, then open PowerShell again and run:

   ```powershell
   wsl --update
   wsl --set-default-version 2
   ```

   If WSL is already installed, skip the installation command and run the two
   commands above.

   > **Optional Ubuntu installation:** Running `wsl --install` without
   > `--no-distribution` also installs Ubuntu by default. Ubuntu is not required
   > for this course setup because Docker Desktop provides its own Linux
   > environment, but you can install it if you would like a separate Linux
   > environment to use outside Docker. See
   > [Microsoft's WSL guide](https://learn.microsoft.com/en-us/windows/wsl/install).

2. Download and install [Docker Desktop for Windows](https://docs.docker.com/desktop/setup/install/windows-install/),
   following its installation guide. Use the **WSL 2 based engine** and **Linux containers**.
3. Start Docker Desktop and wait for its engine to be running. Keep it running
   while using containers.

### macOS

1. Download [Docker Desktop for Mac](https://docs.docker.com/desktop/setup/install/mac-install/),
   choosing **Apple silicon** or **Intel** to match your Mac, and follow its installation guide.
2. Open Docker from Applications, complete setup, and wait for its engine to be
   running. Keep it running while using containers.

## Get the image

1. Send your GitHub username to the TAs, then accept the invitation to `github.com/ELENE6488-Fall2026/e6488-sim`.
2. Open the course repository on GitHub and select **Fork > Create a new fork**.
   Choose **your personal GitHub account** as the owner, then click **Create fork**.
3. If you have not set up SSH access to GitHub, follow
   [GitHub's SSH setup guide](https://docs.github.com/en/authentication/connecting-to-github-with-ssh).
4. Clone your fork from a terminal, replacing `YOUR_GITHUB_USERNAME` with your username:

   ```text
   git clone git@github.com:YOUR_GITHUB_USERNAME/e6488-sim.git
   ```

   Change into the cloned repository:

   ```text
   cd e6488-sim
   ```

   If using VS Code, open this folder with **File > Open Folder** and select
   **Terminal > New Terminal**. Keep your terminal in the repository folder for
   the remaining commands.
5. **(Optional) Check that Docker works in your terminal:**

   ```text
   docker --version
   docker run --rm hello-world
   ```

   The first command checks the Docker client; the second checks that the engine
   can download and run an image. If `docker` is not found after installing Docker
   Desktop, close and reopen your terminal; if using VS Code, fully restart it.
6. Create a GitHub personal access token for downloading the private image:

   - Click your **profile picture > Settings**.
   - Select **Developer settings** at the bottom of the sidebar.
   - Select **Personal access tokens > Tokens (classic)**.
   - Select **Generate new token > Generate new token (classic)**.
   - Set a **Note** (for example, `E6488 image download`) and an **Expiration** date.
   - Select only the **`read:packages`** scope, then click **Generate token**.
   - **Copy the token and save it securely! GitHub only shows it once, and you
     will need it as the password in the next step.** Do not put it in the repository.

7. Run these commands in your terminal (the same commands work on Windows
   and macOS), replacing `YOUR_GITHUB_USERNAME` with your username. At the login
   password prompt, paste your **saved token**, not your GitHub password. Then
   download the image (about 600 MB) and give it the short name `e6488-sim`:

   ```text
   docker login ghcr.io -u YOUR_GITHUB_USERNAME
   docker pull ghcr.io/elene6488-fall2026/e6488-sim:latest
   docker tag ghcr.io/elene6488-fall2026/e6488-sim:latest e6488-sim
   ```

The image is built for x86-64 (Intel and AMD) computers; Apple-silicon Macs run it
through emulation, which is slower.

## Run

Using your file manager or editor, manually create a folder named `work` inside
your cloned repository. From the repository folder in your terminal, run:

**Windows (PowerShell):**

```powershell
docker run --rm -it -v "${PWD}/work:/work" e6488-sim
```

**macOS (zsh):**

```sh
docker run --rm -it -v "$PWD/work:/work" e6488-sim
```

**You have now entered the container!** Your terminal is running a Bash shell
inside an Ubuntu Linux environment, with the simulation tools and their required
software already installed. You start in `/work`, which connects to the `work`
folder on your computer. **Only files under `/work` are kept on your computer after the container exits.**

The container includes:

- **Simulation tools:** ASTRA-sim and Chakra in `/opt/astra-sim`, Calculon in
  `/opt/calculon`, and SST Core and its component libraries in `/opt/sst`.
  Our group's custom OCS component code is in `/opt/e6488/ocs-element`.
- **Python and data-analysis packages:** NumPy, pandas, and Matplotlib for
  processing results and plotting graphs.
- **Development utilities:** C/C++ compilers, `make`, CMake, and Git for working
  with code.
- **Starter experiments:** ready-to-run examples in `/opt/e6488/starters`.

These tools run inside the container, so you do not need to install them
separately on your computer. Use `/work` for your own code, experiment inputs,
and results; `/opt` contains the supplied software.

If you are new
to Linux, see Ubuntu's
[Linux command line for beginners](https://ubuntu.com/tutorials/command-line-for-beginners)
for basics such as `pwd` (show your current folder), `ls` (list files), and `cd`
(change folders).

## Starters

For background, model details, output explanations, and a guided change, read
the individual starter guides:
[ASTRA-sim](starters/astra-sim/README.md),
[Calculon](starters/calculon/README.md),
[SST/Ember](starters/sst-ember/README.md), and
[SST/OCS](starters/sst-ocs/README.md).

Each starter writes its results to `/work/out/<starter>`.

| Starter | Command | What it runs |
|---|---|---|
| ASTRA-sim | `/opt/e6488/starters/astra-sim/run.sh` | 1 MB all-reduce on 8-NPU ring, switch and fully connected networks, and on 16 NPUs in 4 rings joined by a switch |
| Calculon | `/opt/e6488/starters/calculon/run.sh [--search]` | Megatron-1T training time per batch on 3,072 A100s, with more scale-up or scale-out bandwidth, and with activations in offload memory at 2 and 32 GB/s. `--search` finds the best parallelization of Turing-530B on 5,128 GPUs |
| SST, Ember | `/opt/e6488/starters/sst-ember/run.sh` | all-reduce and halo-exchange motifs on a 32-node Dragonfly, minimal and UGAL routing |
| SST, OCS | `/opt/e6488/starters/sst-ocs/run.sh` | all-to-all among 8 servers through one optical circuit switch that cycles through 7 circuit maps, with 10 µs and 5 µs slots |

For the Dragonfly project overview, including the course image, ASTRA-Sim,
ns-3, photonic network model, and workloads, see
[DRAGONFLY-OVERVIEW.md](./DRAGONFLY-OVERVIEW.md). For run commands, see
[DRAGONFLY-RUNBOOK.md](./DRAGONFLY-RUNBOOK.md); for the full setup and
workflow guide, see [DRAGONFLY.md](./DRAGONFLY.md).

## Edit files

To edit a starter, copy it into `/work` from inside the container. For example:

```bash
cp -r /opt/e6488/starters/sst-ocs /work/
```

Edit the copied files locally in your repository's `work/sst-ocs` folder using VS Code or any editor. Saved changes automatically appear in the container's `/work/sst-ocs` folder too. Rerun the copied starter from `/work` to use your changes. There is no need to restart the container.

To leave the container, type `exit`. Start it again with the same [`docker run` command](#run). Your files in `work` are kept and you do not need to copy the starter again for each session.

**Saving your work:** your files in `work/` stay on your computer. If you want a backup, you can also upload them to your fork on GitHub (`git commit`, then `git push`), but this is optional. Results in `work/out/` and built libraries in `work/sst-lib/` are not uploaded. Your fork is private, and GitHub deletes it if you lose access to the course repository, so don't keep your only copy there.

**OCS components:** our group's OCS components (`/opt/e6488/ocs-element`, `ocs-element/` in this repository, and any copies or modified versions you make) are shared for use in this course only. Do not publish them, share them outside the course, or keep them after the course.

## New SST components

Develop components in a folder under `/work`, so they are kept when the container exits:

```bash
mkdir -p /work/my-element
cp /opt/e6488/ocs-element/Makefile /work/my-element/
```

Put your `.cc` and `.h` files in that folder. In the copied `Makefile`, list the `.cc` files in `SRCS` and set
`LIB` to the library name used in your `SST_ELI_REGISTER_COMPONENT` lines, then run `make install`. This copies
the library into `/work/sst-lib`, which SST searches in every container, so nothing needs to be registered. Run
`make install` again after each change, and check your components with `sst-info <LIB>`.

To modify the group's OCS components, copy `/opt/e6488/ocs-element` to `/work` and run `make install` there;
SST then uses your copy instead of the built-in one.

## Help

Further questions can be emailed to the TAs.
