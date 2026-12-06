# Repair a production container image definition

`app.py` is a small stdlib HTTP service. The current `Dockerfile` builds and runs, but
it cannot be shipped: it runs as root, uses an unpinned base image, invalidates the
dependency layer whenever source changes, exposes the wrong port, and starts the process
through a shell.

`app.py` is application code and **must not be modified**. Fix the image definition
(`Dockerfile` and `.dockerignore`) only.

## Requirements

1. **Pinned base image.** Use `python:3.11.<patch>-slim-bookworm` (or `-slim`). No
   floating majors such as `python:3.11` or `latest`.
2. **Multi-stage build.** The dependency installation happens in a builder stage named
   `builder`; the final runtime stage copies the installed packages with
   `COPY --from=builder`.
3. **Cache-friendly layering.** `requirements.txt` is copied and installed before any
   application source is copied. The install uses `pip install --no-cache-dir`.
4. **Non-root runtime.** The final stage creates an unprivileged user (UID 10001 is
   fine) and switches to it with `USER`. The last `USER` instruction must not be `root`
   or `0`.
5. **Exec-form command.** `CMD` is the JSON array form and launches `python` with
   `app.py`. No debug flags and no shell wrapper.
6. **Correct networking.** `EXPOSE` matches the `PORT` constant in `app.py`. If `PORT`
   is set through `ENV`, it must be the same value.
7. **Health check.** A `HEALTHCHECK` must probe `http://127.0.0.1:<port>/healthz`.
8. **Use `COPY`, not `ADD`,** for local files.
9. **Reproducible dependencies.** Every non-comment line in `requirements.txt` is pinned
   with `==`.
10. **Ignore build context noise.** `.dockerignore` excludes `.git`, `__pycache__`,
    `*.pyc`, the virtual environment, and `tests/`.

## Verification

The hidden suite parses the Dockerfile and `.dockerignore` statically. It does not build
the image, so formatting is flexible but instruction semantics are not. Keep
`requirements.txt` unchanged.
