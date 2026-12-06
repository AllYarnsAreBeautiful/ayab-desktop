// Conventional Commits, checked on every pull request (.github/workflows/commitlint.yml).
// The commit types drive semantic-release: fix -> patch, feat -> minor,
// "!" or a "BREAKING CHANGE:" footer -> major; the other types make no release.
export default {
  extends: ["@commitlint/config-conventional"],
  rules: {
    // Long URLs and trailers are common in bodies and footers.
    "body-max-line-length": [0],
    "footer-max-line-length": [0],
  },
};
