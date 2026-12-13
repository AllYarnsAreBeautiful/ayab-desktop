# Contributing to AYAB

We want to make contributing to this project as easy and transparent as possible, whether it's:

- Reporting a bug
- Discussing the current state of the code
- Submitting a fix
- Proposing new features
- Becoming a maintainer

## We Develop with Github
We use github to host code, to track issues and feature requests, as well as accept pull requests.

## We Use [Github Flow](https://docs.github.com/en/get-started/quickstart/github-flow), So All Code Changes Happen Through Pull Requests
Pull requests are the best way to propose changes to the codebase (we use [Github Flow](https://docs.github.com/en/get-started/quickstart/github-flow)). We actively welcome your pull requests:

1. Fork the repo and create your branch from `main`; open the pull request against `main`. See the [branching model](README.md#branching-model).
2. If you've added code that should be tested, add tests.
3. If you've changed APIs, update the documentation.
4. Ensure the test suite passes.
5. Make sure your code lints.
6. Issue that pull request!

## Write Commit Messages Following Conventional Commits
Releases are automated: when a pull request is merged into `main`, the version number and the release tag are derived from the commit messages by [semantic-release](https://semantic-release.gitbook.io), and so is the [changelog](CHANGELOG.md). Commit messages must therefore follow [Conventional Commits](https://www.conventionalcommits.org); this is checked on every pull request by [commitlint](https://commitlint.js.org) (rules in `commitlint.config.mjs`).

```
<type>(<optional scope>): <description>

<optional body>

<optional footer(s)>
```

| Type | Use for | Release |
|---|---|---|
| `fix` | a bug fix | patch (1.1.0 → 1.1.1) |
| `feat` | a new feature | minor (1.1.0 → 1.2.0) |
| `perf` | a performance improvement | patch |
| `revert` | reverting an earlier commit (`revert: ...`, or the `Revert "..."` message of `git revert`) | patch (see below for a merge commit) |
| `docs`, `style`, `refactor`, `test`, `build`, `ci`, `chore` | everything else | none |

A breaking change (`feat!: ...`, or a `BREAKING CHANGE: ...` footer) makes a major release (1.1.0 → 2.0.0).

The message that `git revert -m 1` writes when reverting a merge commit (`Revert "Merge pull request ..."`) is not recognized and makes no release: reword it as `revert: <what is reverted>` (e.g. with `git commit --amend`).

Examples: `fix(firmware): retry the upload after a timeout`, `feat(patterns): add the Silver Reed stitch world patterns`.

To check your commits before opening a pull request (needs Node.js 24), give the `main` branch of the AYAB repository as `--from` (here through the `upstream` remote): only the commits that are not on it are checked, as in the CI.

```bash
# Once, if your clone has no upstream remote yet (e.g. a clone of your fork)
git remote add upstream https://github.com/AllYarnsAreBeautiful/ayab-desktop.git

git fetch upstream
npm ci --ignore-scripts
./node_modules/.bin/commitlint --from upstream/main --to HEAD
```

Each release is created as a draft on GitHub, with the Windows, macOS and Linux packages attached; a maintainer publishes it after checking it.

## Any contributions you make will be under the license of this repository
In short, when you submit code changes, your submissions are understood to be under the same [GPL-3.0 License](https://choosealicense.com/licenses/gpl-3.0/) that covers the project. Feel free to contact the maintainers if that's a concern.

## Report bugs using Github's [issues](https://github.com/AllYarnsAreBeautiful/ayab-desktop/issues)
We use GitHub issues to track public bugs. Report a bug by [opening a new issue](https://github.com/AllYarnsAreBeautiful/ayab-desktop/issues/new); it's that easy!

## Write bug reports with detail, background, and sample code

**Great Bug Reports** tend to have:

- A quick summary and/or background
- Steps to reproduce
  - Be specific!
  - Give sample code if you can.
- What you expected would happen
- What actually happened
- Notes (possibly including why you think this might be happening, or stuff you tried that didn't work)

People *love* thorough bug reports. I'm not even kidding.

## Use a Consistent Coding Style

- Please match the style of your contribution to the rest of the code
- Python code is linted with flake8

## License
By contributing, you agree that your contributions will be licensed under the GPL-3.0 License.

## References
This document was adapted from the open-source contribution guidelines for [Transcriptase](https://gist.github.com/briandk/3d2e8b3ec8daf5a27a62)
