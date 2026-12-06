import { readFileSync } from "node:fs";

const TAG_PATTERN = /^v(\d+)\.(\d+)\.(\d+)$/;

function fail(message) {
  console.error(message);
  process.exit(1);
}

const tag = process.env.GITHUB_REF_NAME ?? "";
if (!TAG_PATTERN.test(tag)) {
  fail(`release tag must match v<major>.<minor>.<patch>, received ${JSON.stringify(tag)}`);
}

const manifest = JSON.parse(
  readFileSync(new URL("../package.json", import.meta.url), "utf8"),
);
const expected = `v${manifest.version}`;
if (tag !== expected) {
  fail(`tag ${tag} does not match package.json version ${manifest.version}`);
}

console.log(`verified release tag ${tag}`);
