#!/usr/bin/env python3
"""Wait for the initial sync of Applications from a kubectl create -o yaml response."""

import argparse
from datetime import datetime
import json
from pathlib import Path
import subprocess
import time

import yaml


def timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def pending_reason(created, live):
    metadata = live["metadata"]
    if metadata["uid"] != created["metadata"]["uid"] or metadata.get("deletionTimestamp"):
        raise ValueError("Application was replaced or is being deleted")
    spec = created["spec"]
    if live["spec"] != spec:
        raise ValueError("Application spec changed after creation")

    status = live.get("status", {})
    problems = [condition["type"] for condition in status.get("conditions", [])
                if condition["type"].endswith("Error") or condition["type"] in
                {"SharedResourceWarning", "ExcludedResourceWarning", "RepeatedResourceWarning"}]
    if problems:
        return ", ".join(problems)

    source = spec["source"]
    revision = source["targetRevision"]
    state = status.get("operationState", {})
    phase = state.get("phase")
    result = state.get("syncResult", {})
    if (live.get("operation") or phase != "Succeeded" or not state.get("finishedAt")
            or result.get("revision") != revision or result.get("source") != source):
        return f"waiting for a completed sync at {revision} (operation: {phase or 'pending'})"

    # The controller publishes the operation result separately from sync and health.
    reconciled_at = status.get("reconciledAt")
    if not reconciled_at or timestamp(reconciled_at) <= timestamp(state["finishedAt"]):
        return "waiting for a comparison after the sync finished"
    sync = status.get("sync", {})
    health = status.get("health", {}).get("status")
    if (sync.get("revision") != revision or sync.get("comparedTo", {}).get("source") != source
            or sync.get("status") != "Synced" or health != "Healthy"):
        return f"waiting for Synced/Healthy at {revision} (current: {sync.get('status')}/{health})"
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    parser.add_argument("created", type=Path)
    args = parser.parse_args()
    name = str(args.created)
    try:
        apps = list(yaml.safe_load_all(args.created.read_text(encoding="utf-8")))
        if not apps:
            raise ValueError("Expected an Application create response")
        deadline = time.monotonic() + 600
        while True:
            pending = []
            for app in apps:
                metadata = app["metadata"]
                namespace, name = metadata["namespace"], metadata["name"]
                live = json.loads(subprocess.check_output([
                    "kubectl", "--context", args.context, "--request-timeout=10s", "-n", namespace,
                    "get", "applications.argoproj.io", name, "-o", "json",
                ]))
                reason = pending_reason(app, live)
                if reason:
                    pending.append(f"{name}: {reason}")
            if not pending:
                for app in apps:
                    print(f"{app['metadata']['name']}: Synced and Healthy at {app['spec']['source']['targetRevision']}")
                return
            if time.monotonic() >= deadline:
                parser.exit(1, "Application wait timed out: " + "; ".join(pending) + "\n")
            time.sleep(5)
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError, yaml.YAMLError) as error:
        parser.exit(1, f"Application wait failed for {name}: {error}\n")


if __name__ == "__main__":
    main()
