# Copyright 2026 The OpenSandbox Authors
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Round-trip committed Git history through the sandbox file API."""

import argparse
import os
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from opensandbox import SandboxSync
from opensandbox.config import ConnectionConfigSync
from opensandbox.models.sandboxes import NetworkPolicy

INPUT_PATH = "/tmp/opensandbox-input.bundle"
OUTPUT_PATH = "/tmp/opensandbox-output.bundle"


def create_demo_commit(sandbox: SandboxSync) -> None:
    result = sandbox.commands.run(
        f"""
set -eu
git clone --no-tags -- {INPUT_PATH} /tmp/opensandbox-work
cd /tmp/opensandbox-work
git remote remove origin
base=$(git rev-parse HEAD)
git switch -c sandbox-work
test ! -e opensandbox-result.txt
test ! -L opensandbox-result.txt
printf '%s\\n' 'This commit was created inside OpenSandbox.' > opensandbox-result.txt
git add opensandbox-result.txt
git -c user.name='OpenSandbox Demo' -c user.email='demo@example.invalid' \\
    commit -m 'Add sandbox result'
git bundle create {OUTPUT_PATH} "$base..refs/heads/sandbox-work"
"""
    )
    if result.error or result.exit_code != 0:
        stderr = "".join(message.text for message in result.logs.stderr)
        raise RuntimeError(f"Sandbox Git command failed: {result.error or stderr}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "repository", type=Path, help="Local Git repository to bundle from HEAD"
    )
    parser.add_argument(
        "output_bundle", type=Path, help="New file for the returned bundle"
    )
    parser.add_argument("--image", default="opensandbox-git-bundle:local")
    args = parser.parse_args()
    if args.output_bundle.exists():
        parser.error(f"Output already exists: {args.output_bundle}")

    config = ConnectionConfigSync(
        domain=os.getenv("SANDBOX_DOMAIN", "localhost:8080"),
        api_key=os.getenv("SANDBOX_API_KEY"),
        protocol=os.getenv("SANDBOX_PROTOCOL", "http"),
    )
    git = ["git", "-C", str(args.repository)]
    with TemporaryDirectory() as tmp:
        input_bundle = Path(tmp) / "input.bundle"
        output_bundle = Path(tmp) / "output.bundle"
        subprocess.run(
            [*git, "bundle", "create", str(input_bundle), "HEAD"], check=True
        )

        with SandboxSync.create(
            image=args.image,
            entrypoint=["tail", "-f", "/dev/null"],
            network_policy=NetworkPolicy(defaultAction="deny"),
            connection_config=config,
        ) as sandbox:
            try:
                with input_bundle.open("rb") as source:
                    sandbox.files.write_file(INPUT_PATH, source, mode=600)
                create_demo_commit(sandbox)
                with output_bundle.open("wb") as destination:
                    for chunk in sandbox.files.read_bytes_stream(OUTPUT_PATH):
                        destination.write(chunk)
            finally:
                sandbox.kill()

        subprocess.run([*git, "bundle", "verify", str(output_bundle)], check=True)
        with (
            output_bundle.open("rb") as source,
            args.output_bundle.open("xb") as destination,
        ):
            shutil.copyfileobj(source, destination)

    print(
        f"Saved {args.output_bundle}. Fetch refs/heads/sandbox-work to review the commit."
    )


if __name__ == "__main__":
    main()
