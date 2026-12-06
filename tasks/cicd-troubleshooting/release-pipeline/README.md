# Repair a reusable Release workflow

`platform-toolkit` is a TypeScript monorepo with two publishable packages. Releases are
supposed to run only for tags matching `v*`, verify the tag against `package.json`, build
and upload a bundle, and then publish through a reusable workflow. The current pipeline
publishes nothing because the caller and callee disagree on inputs, artifacts, and
permissions.

Fix `.github/workflows/release.yml`, `.github/workflows/publish.yml`, add
`scripts/verify-version.mjs`, and tighten `tsconfig.json` / root `package.json`. Do not
change package versions or the package source.

## Requirements

### `release.yml`

1. Triggers: `push` on tags matching `v*`. No `pull_request` trigger. `workflow_dispatch`
   is allowed.
2. Workflow permissions: `contents: write` and `packages: write`.
3. Concurrency: `group` contains `${{ github.ref }}` and `cancel-in-progress: true`.
4. Jobs `build`, `publish`, and `announce`.
   - `build` uploads an artifact named `dist-bundle` from `packages/*/dist`.
   - `publish` depends on `build` and calls `./.github/workflows/publish.yml`.
   - `announce` depends on both `build` and `publish`.
   - Every `needs` reference resolves; the graph is acyclic.
5. `build` uses `actions/checkout@v4`, `actions/setup-node@v4` with `node-version: "20"`,
   installs with `npm ci` (not `npm install`), runs `node scripts/verify-version.mjs`,
   then `npm run build`.
6. The reusable call passes exactly the inputs declared by the callee:
   `release_version: ${{ github.ref_name }}` and `artifact_name: dist-bundle`.

### `publish.yml`

7. Declares `on: workflow_call` with required string inputs `release_version` and
   `artifact_name`, and a required `NPM_TOKEN` secret.
8. The publish job uses `environment: release` and job permissions `contents: read` and
   `id-token: write`.
9. Downloads the artifact by the **input** name (`${{ inputs.artifact_name }}`), installs
   with `npm ci`, configures the npm registry via `registry-url`, and publishes with
   `npm publish --workspaces --access public --provenance`, passing
   `NODE_AUTH_TOKEN: ${{ secrets.NPM_TOKEN }}`.

### Version verification

10. `scripts/verify-version.mjs` reads `GITHUB_REF_NAME`, requires the `v<major>.<minor>.<patch>`
    shape, compares it to the root `package.json` version, and calls `process.exit(1)` on
    any mismatch.

### Repository configuration

11. The root `package.json` is `"private": true` with `workspaces: ["packages/*"]`, and a
    `package-lock.json` at lockfile version 3 exists (required by `npm ci`).
12. `tsconfig.json` enables `"strict": true`.
13. No job or step in either workflow may set `continue-on-error: true`.

The hidden suite parses the YAML and JavaScript statically; it does not install packages
or run GitHub Actions.
