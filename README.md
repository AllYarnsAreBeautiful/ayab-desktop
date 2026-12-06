# AYAB - All Yarns Are Beautiful

This is the GUI interface for AYAB.

For information on how to install the release version of the software, see
[http://manual.ayab-knitting.com](http://manual.ayab-knitting.com)

## Branching Model

| Branch | Purpose | Releases |
|---|---|---|
| `main` | Production: the released version, plus the fixes and small features that are ready for the next release | Every merge with a `fix`/`feat` commit makes a release (`1.2.0`) |
| `next/<feature>` (e.g. `next/multi-color`) | One branch per big upcoming feature that needs a test period before going to production | Every merge with a `fix`/`feat` commit makes a prerelease named after the branch (`1.3.0-multi-color.1`, `.2`...) |
| `feat/...`, `fix/...`, `chore/...` | Work in progress, merged through pull requests | None; the packages built by the CI for each push can be downloaded from the workflow run |
| `<version>-maint` (e.g. *0.95-maint*) | Bug fixes, security patches and backports for an older release | Not automated |

- Fixes and small features: branch off `main` and open the pull request against `main`.
- Big features: a maintainer creates a `next/<feature>` branch from `main`; work on the feature is merged into it through pull requests.
  Use lowercase letters, digits and hyphens in `<feature>` (other characters are turned into hyphens in the version), and do not create a branch named just `next`: git cannot have both `next` and `next/...` branches.
- A `next/<feature>` branch is regularly updated from `main` (merge `main` into it), so that it contains the latest fixes.
- When the feature is ready, its branch is merged into `main` with a **merge commit**; this releases the final version (e.g. `1.3.0`), whose changelog lists everything that went through the branch. The branch can then be deleted.

Versions are computed from the commit messages, which follow [Conventional Commits](https://www.conventionalcommits.org): see [Releases](#releases) and [CONTRIBUTING.md](CONTRIBUTING.md).

## Running from Source & Development

The AYAB desktop software runs using Python 3.11.  
The Python module dependencies are split across **runtime dependencies**, which are in *requirements.build.txt* and **development dependencies**, found in *requirements.txt*.

This repository uses [pre-commit](https://pre-commit.com/) hooks.
After cloning the repo and installing the development dependencies, you should run
`pre-commit install` to set up the git hook scripts.
### Platform-Specific Setup
<details>
    <summary>
        Linux
    </summary>

For flashing the firmware, avrdude has to be available on your system.
To build or run the application, you will also need the system libraries required by Qt 6; installing the Qt 6 development tools is a concise (if heavy-handed) way of bringing in these dependencies.

#### Debian/Ubuntu
```bash
    sudo add-apt-repository -y ppa:deadsnakes/ppa
    sudo apt update
    sudo apt install python3.11 python3.11-dev python3.11-venv
    sudo apt install libasound2-dev avrdude qt6-tools-dev-tools build-essential
```
#### openSUSE
```bash
    sudo zypper install python311 python311-pip python311-virtualenv python311-devel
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

Run Anaconda Powershell as administrator and install git.
```ps
    conda install git
```
Now you can download the git repository with:
```ps
    git clone https://github.com/AllYarnsAreBeautiful/ayab-desktop
    cd ayab-desktop
```
Next, create a virtual environment for AYAB:
```ps
    conda create --name ayab -c conda-forge python=3.11 pip
```
Activate the virtual environment. The command prompt should now display
`(ayab)` at the beginning of each line.
```ps
    conda activate ayab
```
(You may skip the virtual environment setup below.)

You will also need to download and install Perl from [https://www.perl.org/get.html](https://www.perl.org/get.html).
</details>

<details>
<summary>
macOS
</summary>

You can install Git using Homebrew:
```bash
    brew install git
```
You will also need the Xcode command line tools:
```bash
    xcode-select --install
```
Install python from [the official universal2 installer](https://www.python.org/ftp/python/3.11.8/python-3.11.8-macos11.pkg). (Conda does not produce universal binaries)  

If you encounter the pip `SSL:TLSV1_ALERT_PROTOCOL_VERSION` problem:
```bash
    curl https://bootstrap.pypa.io/get-pip.py | python
```
</details>

### Universal Setup Steps
Once platform-specific setup is complete, download the git repository:
```bash
    git clone https://github.com/AllYarnsAreBeautiful/ayab-desktop
    cd ayab-desktop
```
Create a virtual environment for AYAB:
```bash
    python3.11 -m venv .venv 
```
Now activate the virtual environment. The command prompt should now display
`(.venv)` at the beginning of each line.
```bash
    source .venv/bin/activate
```
Install the remaining prerequisites with:
```bash
    python -m pip install --upgrade pip
    pip install --upgrade setuptools
    pip install -r requirements.txt
```

Next, convert the PySide6 `.ui` files and generate the translation files:
```bash
    bash ./setup-environment.ps1
```

Finally, you can start AYAB with
```bash
    fbs run
```

## CI/CD on GitHub

### Releases

Releases are automated with [semantic-release](https://semantic-release.gitbook.io) (workflow `.github/workflows/release.yml`, configuration `release.config.mjs`). When pull requests are merged into `main` or a `next/<feature>` branch (see [Branching Model](#branching-model)), their [Conventional Commits](https://www.conventionalcommits.org) decide whether a new version is released and its number (`fix` → patch, `feat` → minor, breaking change → major; see [CONTRIBUTING.md](CONTRIBUTING.md)). A release:

* on `main` only, adds its notes to [CHANGELOG.md](CHANGELOG.md) (prereleases are not listed there),
* tags the release commit with the version (`1.2.0` on `main`, `1.3.0-multi-color.1` on `next/multi-color`),
* creates a draft GitHub release (flagged as a pre-release for `next/...` branches), to which the Windows, macOS and Linux packages are attached once built.

A maintainer then checks the draft release and publishes it. The update check of the application only announces published, non pre-release versions.

The version number is not written anywhere in the code: the build takes it from the git tag (`git describe`) and writes it into the packages.

### Test builds

A test build can still be made by pushing a tag starting with `test`, suffixed with the current date in the YYMMdd format (e.g. `test230517`). If there is already an existing test build for a single day, attach a letter.
The test tags and releases will be manually removed from time for a better overview.

### Choosing the firmware release to be bundled with the build

The CI automatically downloads a given firmware release from the [ayab-firmware repo](https://github.com/AllYarnsAreBeautiful/ayab-firmware) and packs it into the Desktop release. The name of the firmware release is chosen in [this manifest file](https://github.com/AllYarnsAreBeautiful/ayab-desktop/blob/1.0.0-dev/src/main/resources/base/ayab/firmware/manifest.txt) in the ayab-desktop repo.

Whenever building from source, you should ensure that the firmware is available as a compiled hex file is available at `main/resources/base/ayab/firmware/firmware.hex`. You can either compile the firmware and upload it through other means (e.g. VSCode with PlatformIO), or compile and then drop it into the right path in the desktop directory, making it available for the flash through AYAB desktop.
