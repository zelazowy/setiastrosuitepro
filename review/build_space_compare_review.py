#!/usr/bin/env python3
"""Build a dedicated app from the exact source commit using the workspace builder."""
import argparse
import fcntl
import importlib.util
import sys
import textwrap
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--builder", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--revision", required=True, help="Full feature commit SHA")
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    if sys.platform != "darwin":
        parser.error("The review app requires macOS.")

    spec = importlib.util.spec_from_file_location("sas_workspace_builder", args.builder)
    builder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(builder)
    profile = "space-compare-review"
    source = args.source.resolve()
    branch = "feat/space-compare-anywhere"
    builder.PROFILES[profile] = {
        "repository": str(source), "branch": branch, "root": args.root.name,
        "app": "SAS Pro Space Compare Review.app", "binary": "SASProSpaceCompareReview",
        "display": "SAS Pro Space Compare Review",
        "identifier": "org.setiastro.saspro.spacecomparereview", "instance": profile,
    }

    update_source = builder.update_source

    def update_exact_source(root, repository, branch):
        checkout, revision = update_source(root, repository, branch)
        if revision != args.revision:
            raise builder.BuildError(f"Expected {args.revision}, fetched {revision}")
        return checkout, revision

    write_packaging = builder.write_packaging

    def write_review_packaging(repo, staging, settings):
        spec = write_packaging(repo, staging, settings)
        entry = staging / "local_entry.py"
        entry_text = entry.read_text()
        anchor = "        raise SystemExit(0)\n"
        assert entry_text.count(anchor) == 1
        check = Path(__file__).with_name("frozen_space_compare.py").read_text()
        entry.write_text(entry_text.replace(
            anchor, textwrap.indent(check, "        ") + "\n        check_hold_space(app)\n" + anchor
        ))
        return spec

    builder.update_source = update_exact_source
    builder.write_packaging = write_review_packaging
    root = args.root.resolve()
    root.mkdir(exist_ok=True, parents=True)
    with (root / "build.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        app = builder.build(root, None, rebuild=True, profile_name=profile)
    print(f"Review app: {app.resolve()}")


if __name__ == "__main__":
    main()
