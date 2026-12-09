---
title: Git Bundle Transfer
description: Send committed Git history to an OpenSandbox sandbox and bring the resulting commits back for review.
---

# Transfer Git Commits with Bundles

Use the OpenSandbox file and command APIs to send a Git bundle to a sandbox and bring back the agent's commits. The client transfers both bundles through execd. The sandbox clones from a local file and needs neither a route to the Git host nor a source-control credential.

## Prerequisites

- An OpenSandbox server and a reachable execd endpoint. On Docker, configure [bridge networking and `dns+nft` egress enforcement](/guides/network-security) for this example's default-deny policy.
- `git` on the client and a Linux sandbox image with `git` and Bash. The included Dockerfile builds the default image. To use an image available to your deployment, pass its name with `--image`.
- The Python Sandbox SDK. Set `SANDBOX_DOMAIN` and, when required, `SANDBOX_API_KEY` in the client environment. For HTTPS, set `SANDBOX_PROTOCOL=https`.

## Run the example

Build the image on the Docker daemon used by OpenSandbox Server, then point the example at a local repository whose checked-out commit you want to send. Use a repository that does not already contain `opensandbox-result.txt` at its root.

```shell
docker build -t opensandbox-git-bundle:local examples/git-bundle
uv run --with 'opensandbox>=1.3.0' python examples/git-bundle/main.py /path/to/local/repo ./sandbox-result.bundle
```

The script bundles the history reachable from `HEAD`, uploads it as a file, and creates one demonstration commit in the sandbox. The return bundle contains the `sandbox-work` branch and only the objects added since the original commit. The script verifies that the receiving repository has the required objects and saves the result at the path you supplied.

Bundle contents include committed history, which may include files deleted in later commits. Only send history that the sandbox is allowed to read. Uncommitted and untracked files are outside the bundle.

## Review the returned commits

From the original repository, fetch the named ref from the local result bundle and inspect it. Use an absolute path if you saved the bundle outside that repository.

```shell
git -c fetch.fsckObjects=true fetch --no-tags /path/to/sandbox-result.bundle refs/heads/sandbox-work
git log --oneline HEAD..FETCH_HEAD
git diff HEAD...FETCH_HEAD
```

Fetching writes `FETCH_HEAD` and imports the objects for review. When you are satisfied with the changes, you can integrate them and push through your usual local Git workflow. For an agent integration, replace the demonstration edit with the agent's work and ask it to commit before producing the return bundle.

See [the example source](https://github.com/opensandbox-group/OpenSandbox/tree/main/examples/git-bundle) and the [Git bundle reference](https://git-scm.com/docs/git-bundle).
