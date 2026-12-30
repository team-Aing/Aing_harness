---
name: docker
description: Use when writing, fixing or slimming a Dockerfile, compose file or .dockerignore, or when an image build or container start fails. Do not use for Kubernetes or cloud deployment manifests, CI pipelines that only run an existing image, or application bugs that also happen outside containers.
---
# Docker

## 1. Read first

The dependency and lock files, runtime version files, how the app starts locally, the ports and
environment variables it reads, existing Docker files, and how CI or deployment consumes the image
(target platform, build args, user). For a failure, reproduce it with `--progress=plain` or
`docker logs` and fix the cause before restyling anything.

## 2. Build

- Multi-stage: compilers and dev dependencies stay in the build stage. Copy only the runtime
  artifacts into the final stage.
- Pin base images to the project's runtime version, never `latest`. Pin by digest if the project
  updates digests automatically.
- Check libc before choosing Alpine; native packages may lack musl builds. Do not copy compiled
  dependencies between different distributions.
- Order layers by change rate: copy dependency and lock files, install from the lock file
  (`npm ci`, `uv sync --frozen`, or the project's equivalent), then copy the source.
- Run `apt-get update` and `install` in one `RUN`, and clean package lists in that same layer.
- `.dockerignore` excludes `.git`, `.env*`, keys, local dependency folders, build output and data.
  Confirm the build does not need one of them first (version stamping often reads `.git`).

## 3. Secrets

Never put a secret in `ARG`, `ENV` or a copied file; layers and history keep it even if a later
step deletes it. Use `RUN --mount=type=secret,id=<id>` at build time and inject at run time.
`docker compose config` prints interpolated values, so do not paste its output unchecked.

## 4. Runtime

- Run as a non-root user with a numeric `USER`. Make only the written directories writable.
- Use the exec form `CMD ["app", "arg"]`. A shell wrapper swallows `SIGTERM`; end entrypoint
  scripts with `exec "$@"`. If the app spawns children or ignores signals as PID 1, add an init.
- Listen on `0.0.0.0` inside the container. In compose, publish development databases on
  `127.0.0.1` only.
- A health check must use a binary that exists in the final image and fail when the app cannot
  serve. Use `depends_on` with `condition: service_healthy` when startup order matters.
- Shell scripts need LF line endings; CRLF breaks the shebang. Record it in `.gitattributes`.

## 5. Verify

1. Build the image, for the deployment platform if it differs from this machine.
2. Run it, call the health or main endpoint, and read the logs.
3. `docker exec <name> id` shows a non-root user.
4. `time docker stop <name>` returns well before the grace period.
5. Record `docker image ls` size before and after, and check `docker history` for large layers
   and leaked values.
6. Change one source file and rebuild: the dependency layer stays cached.

Ask before pushing images, pruning, or `docker compose down -v`, which deletes volumes.

## 6. Report

What changed, the commands and results, image size before and after, and any step above that was
not run, for example because no Docker daemon was available.
