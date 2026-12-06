// semantic-release configuration, run by .github/workflows/release.yml.
//
// - main: production releases (1.2.0); CHANGELOG.md is updated and committed.
// - next/<feature>: one branch per big upcoming feature, released as prereleases
//   named after the branch (next/multi_color -> 1.2.0-multi-color.1, .2...);
//   CHANGELOG.md is left untouched there, so that the prereleases do not show up
//   in it once the branch is merged into main: the main release lists it all.
// The version comes from the Conventional Commits (see commitlint.config.mjs).

const changelogTitle = `# Changelog

This file is updated automatically on each release, from the commit messages
(see [CONTRIBUTING.md](CONTRIBUTING.md#write-commit-messages-following-conventional-commits)).`;

// GITHUB_REF_NAME is set by GitHub Actions; for a local --dry-run, set it by hand.
const isPrerelease = (process.env.GITHUB_REF_NAME ?? "").startsWith("next/");

export default {
  branches: [
    "main",
    {
      name: "next/*",
      // Prerelease identifier: the branch name without "next/", reduced to the
      // characters semver allows ([0-9A-Za-z-]).
      prerelease: "${name.replace(/^next\\//, '').replace(/[^0-9A-Za-z-]+/g, '-')}",
    },
  ],
  tagFormat: "${version}",
  plugins: [
    ["@semantic-release/commit-analyzer", { preset: "conventionalcommits" }],
    ["@semantic-release/release-notes-generator", { preset: "conventionalcommits" }],
    ...(isPrerelease
      ? []
      : [
          ["@semantic-release/changelog", { changelogFile: "CHANGELOG.md", changelogTitle }],
          [
            "@semantic-release/git",
            {
              assets: ["CHANGELOG.md"],
              message: "chore(release): ${nextRelease.version} [skip ci]",
            },
          ],
        ]),
    // Draft release: the packages are attached by the build, then a maintainer
    // publishes it (prereleases are flagged as such on GitHub).
    [
      "@semantic-release/github",
      { draftRelease: true, successComment: false, releasedLabels: false },
    ],
  ],
};
