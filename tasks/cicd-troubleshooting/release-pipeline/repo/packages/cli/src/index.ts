import { parseReleaseTag } from "@platform/core";

export function describeTag(tag: string): string {
  const parsed = parseReleaseTag(tag);
  if (parsed === null) {
    return `invalid tag: ${tag}`;
  }
  return `major ${parsed.major}, minor ${parsed.minor}, patch ${parsed.patch}`;
}

if (process.argv[1]?.endsWith("index.js")) {
  console.log(describeTag(process.argv[2] ?? ""));
}
