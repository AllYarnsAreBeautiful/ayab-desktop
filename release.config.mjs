// semantic-release configuration, run by .github/workflows/release.yml.
//
// Releases are made from main only (1.2.0); CHANGELOG.md is updated and committed.
// The version comes from the Conventional Commits (see commitlint.config.mjs).

const changelogTitle = `# Changelog

This file is updated automatically on each release from \`main\`, from the commit messages
(see [CONTRIBUTING.md](CONTRIBUTING.md#write-commit-messages-following-conventional-commits)).`;

export default {
  branches: ["main"],
  tagFormat: "${version}",
  plugins: [
    [
      "@semantic-release/commit-analyzer",
      {
        preset: "conventionalcommits",
        // Every revert makes a patch release (see CONTRIBUTING.md). The default
        // rule only matches the reverts whose body has "This reverts commit <sha>."
        // (as git revert writes it), not a plain "revert: ..." commit.
        // Neither matches the revert of a merge commit by "git revert -m 1"
        // ("..., reversing changes made to ..."): it must be reworded as
        // "revert: ..." to make a release (see CONTRIBUTING.md).
        // The default rules are skipped for a commit that a rule here matches:
        // the breaking rule is repeated so that a breaking revert stays major.
        releaseRules: [
          { breaking: true, release: "major" },
          { type: "revert", release: "patch" },
        ],
      },
    ],
    ["@semantic-release/release-notes-generator", { preset: "conventionalcommits" }],
    ["@semantic-release/changelog", { changelogFile: "CHANGELOG.md", changelogTitle }],
    [
      "@semantic-release/git",
      {
        assets: ["CHANGELOG.md"],
        message: "chore(release): ${nextRelease.version} [skip ci]",
      },
    ],
    // Draft release: the packages are attached by the build, then a maintainer
    // publishes it.
    [
      "@semantic-release/github",
      { draftRelease: true, successComment: false, releasedLabels: false },
    ],
  ],
};
