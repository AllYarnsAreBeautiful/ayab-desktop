# AYAB - All Yarns Are Beautiful

This is the GUI interface for AYAB.

For information on how to install the release version of the software, see
[http://manual.ayab-knitting.com](http://manual.ayab-knitting.com)

## Branching Model

| Branch | Purpose | Releases |
|---|---|---|
| `main` | Development of the latest features, and production: every merge into it can make a release | Every merge with a `fix`/`feat` commit makes a release (`1.2.0`) |
| `feat/...`, `fix/...`, `chore/...` | Work in progress, merged into `main` through pull requests | None; the packages built by the CI for each push can be downloaded from the workflow run |
| `<version>-maint` (e.g. *0.95-maint*) | Bug fixes, security patches and backports for an older release | Not automated |

Branch off `main` and open the pull request against `main`.

Versions are computed from the commit messages, which follow [Conventional Commits](https://www.conventionalcommits.org): see [Releases](#releases) and [CONTRIBUTING.md](CONTRIBUTING.md).

## Running from Source & Development

The AYAB desktop software runs using Python 3.11.

The development toolchain (Python and [uv](https://docs.astral.sh/uv/)) is managed by
[mise](https://mise.jdx.dev), and the Python dependencies are managed by uv:

* `mise.toml` pins the Python and uv versions.
* `pyproject.toml` declares the dependencies: the application dependencies, plus a `build`
  group (PyInstaller) and a `dev` group (pytest, mypy, pre-commit…).
* `uv.lock` pins the exact version of every package, including indirect dependencies. It is
  the single source of truth for dependency versions, locally and in CI.

### Platform-Specific Setup
<details>
    <summary>
        Linux
    </summary>

For flashing the firmware, avrdude has to be available on your system.
To build or run the application, you will also need the system libraries required by Qt 6; installing the Qt 6 development tools is a concise (if heavy-handed) way of bringing in these dependencies.

#### Debian/Ubuntu
```bash
    sudo apt install libasound2-dev avrdude qt6-tools-dev-tools build-essential
```
#### openSUSE
```bash
    sudo zypper install libasound2 alsa-devel avrdude qt6-tools-dev-tools build-essential
```
#### All Distributions

To be able to communicate with your Arduino, it might be necessary to add the
rights for USB communication by adding your user to some groups.
```bash
    sudo usermod -aG tty [userName]
    sudo usermod -aG dialout [userName]
```
</details>

<details>
    <summary>
        Windows
    </summary>

AYAB requires Windows version 10 or later.

Install [Git for Windows](https://git-scm.com/download/win) and mise, for instance with
winget:
```powershell
    winget install Git.Git jdx.mise
```
Then **open a new terminal** (PowerShell, `cmd` or Git Bash): a terminal opened before
the installation does not see the updated `PATH`.
</details>

<details>
<summary>
macOS
</summary>

Install the Xcode command line tools (they also provide Git) and mise, for
instance with Homebrew:
```bash
    xcode-select --install
    brew install mise
```
Python itself is installed by mise (see below): there is no need to install it separately.

The Python installed by mise is not universal2, so a local `mise run build` produces an
app for your Mac's architecture only. Universal2 release builds are done in CI.
</details>

### Universal Setup Steps
Once platform-specific setup is complete (on Linux,
[install mise](https://mise.jdx.dev/getting-started.html) too), you can optionally
[activate mise in your shell](https://mise.jdx.dev/getting-started.html#activate-mise)
so that the right Python and the project virtual environment are picked up automatically
when you enter the repository.

Download the git repository:
```bash
    git clone https://github.com/AllYarnsAreBeautiful/ayab-desktop
    cd ayab-desktop
```
Install Python and uv, then set up the development environment:
```bash
    mise trust
    mise install
    mise run setup
```
`mise run setup` fetches the example patterns (git submodule), creates the virtual
environment (`.venv`) with all dependencies from `uv.lock`, generates the Python modules
for the Qt `.ui`/`.qrc` files and the translation files (`scripts/generate.py`), and
installs the [pre-commit](https://pre-commit.com/) git hooks.

Re-run `mise run generate` whenever a `.ui`, `.qrc` or translation file changes (e.g. after
a `git pull`).

Finally, start AYAB with
```bash
    mise run start
```
It regenerates the UI files first if needed, so you can also use it right after a
`git pull`.

Common tasks are defined in `mise.toml` (`mise tasks` lists them):
```bash
    mise run start    # run AYAB (regenerates the UI files first if needed)
    mise run ci       # lint, tests and type checking, as in the "Python Tests" workflow
    mise run build    # generate UI files, freeze the app and create the installer
```
To run other commands in the project environment, prefix them with `mise exec --` (e.g.
`mise exec -- uv run pytest -k pattern`); the prefix is not needed if mise is activated in
your shell.

### Managing dependencies

Edit dependencies with uv rather than by hand, so that `uv.lock` stays up to date:
```bash
    uv add <package>==<version>             # application dependency
    uv add --group dev <package>==<version> # development tool
    uv lock --upgrade-package <package>     # upgrade a single package
```
A pre-commit hook checks that `uv.lock` is up to date with `pyproject.toml` when you commit.

## CI/CD on GitHub

### Releases

Releases are automated with [semantic-release](https://semantic-release.gitbook.io) (workflow `.github/workflows/release.yml`, configuration `release.config.mjs`). When pull requests are merged into `main` (see [Branching Model](#branching-model)), their [Conventional Commits](https://www.conventionalcommits.org) decide whether a new version is released and its number (`fix` → patch, `feat` → minor, breaking change → major; see [CONTRIBUTING.md](CONTRIBUTING.md)). A release:

* adds its notes to [CHANGELOG.md](CHANGELOG.md),
* tags the release commit with the version (e.g. `1.2.0`),
* creates a draft GitHub release, to which the Windows, macOS and Linux packages are attached once built.

A maintainer then checks the draft release and publishes it.

If a release run fails after pushing its tag (e.g. while creating the GitHub release), the next runs do not retry it, as the tag marks that version as released. Run the Release workflow by hand (*Actions → Release → Run workflow*) with that tag: it creates the draft release if it is missing and builds the packages. The update check of the application only announces published, non pre-release versions.

The version number is not written anywhere in the code: the build takes it from the git tag (`git describe`) and writes it into the packages.

### Test builds

Every push and pull request is built for Windows, macOS and Linux by the Build workflow: the packages can be downloaded from the artifacts of the workflow run, without any tag.

### Choosing the firmware release to be bundled with the build

The CI automatically downloads a given firmware release from the [ayab-firmware repo](https://github.com/AllYarnsAreBeautiful/ayab-firmware) and packs it into the Desktop release. The name of the firmware release is chosen in [this manifest file](https://github.com/AllYarnsAreBeautiful/ayab-desktop/blob/1.0.0-dev/src/main/resources/base/ayab/firmware/manifest.txt) in the ayab-desktop repo.

Whenever building from source, you should ensure that the firmware is available as a compiled hex file is available at `main/resources/base/ayab/firmware/firmware.hex`. You can either compile the firmware and upload it through other means (e.g. VSCode with PlatformIO), or compile and then drop it into the right path in the desktop directory, making it available for the flash through AYAB desktop.
