export interface ReleaseTag {
  major: number;
  minor: number;
  patch: number;
}

const TAG_PATTERN = /^v(\d+)\.(\d+)\.(\d+)$/;

export function parseReleaseTag(tag: string): ReleaseTag | null {
  const match = TAG_PATTERN.exec(tag);
  if (match === null) {
    return null;
  }
  return {
    major: Number.parseInt(match[1], 10),
    minor: Number.parseInt(match[2], 10),
    patch: Number.parseInt(match[3], 10),
  };
}

export function formatReleaseTag(version: ReleaseTag): string {
  return `v${version.major}.${version.minor}.${version.patch}`;
}
