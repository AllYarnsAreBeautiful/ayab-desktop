// Runs semantic-release (configuration: release.config.mjs) through its
// JavaScript API, to get the tag of the release it made from semantic-release
// itself, rather than guessing it from the git tags. Called by
// .github/workflows/release.yml.
//
// Writes "tag=<tag>" to $GITHUB_OUTPUT, or "tag=" when no release was made.
// semantic-release logs the details; any error fails the step.

import { appendFileSync } from "node:fs";
import semanticRelease from "semantic-release";

const result = await semanticRelease();
const tag = result ? result.nextRelease.gitTag : "";

if (process.env.GITHUB_OUTPUT) {
  appendFileSync(process.env.GITHUB_OUTPUT, `tag=${tag}\n`);
}
if (process.env.GITHUB_STEP_SUMMARY) {
  appendFileSync(process.env.GITHUB_STEP_SUMMARY, tag ? `Released ${tag}\n` : "No release\n");
}
