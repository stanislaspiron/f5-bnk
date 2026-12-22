#!/usr/bin/env python3
"""Render the BNK 2.4.3 lab bundle from an operator-verified local release manifest."""

import argparse
import hashlib
import ipaddress
import json
from pathlib import Path
import re
from string import Template

import yaml


ROOT = Path(__file__).resolve().parent
GIT_PATH = "2.4.3/04-argocd/rendered"
BNK_NAMESPACE = "f5-bnk"
CERT_MANAGER = "cert-manager"
CERT_MANAGER_REPO = "quay.io/jetstack/charts"
CERT_MANAGER_VERSION = "v1.22.0"
FLO_CHART = "f5-lifecycle-operator"
FLO_REPO = "repo.f5.com/charts"
CERT_GEN = "utils/f5-cert-gen"
VERSION_SUFFIX = r"(?:-[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?"
DNS_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
CONFIG_FIELDS = {
    "git_repo_url", "git_revision", "argocd_namespace", "argocd_project", "storage_class",
    "external_interface", "internal_interface", "pod_cidr", "service_cidr", "tmm_mtu",
}


class ReleaseLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        mapping = super().construct_mapping(node, deep=deep)
        if len(mapping) != len(node.value):
            raise ValueError("Duplicate mapping key in release manifest")
        return mapping


def matches(value, pattern):
    return isinstance(value, str) and re.fullmatch(pattern, value) is not None


def release_lock(manifest, version):
    if not matches(version, r"2\.4\.3" + VERSION_SUFFIX):
        raise ValueError("Supply the verified BNK 2.4.3 release-manifest version")
    data = manifest.read_bytes()
    try:
        doc = yaml.load(data, Loader=ReleaseLoader)
    except yaml.YAMLError:
        raise ValueError("Expected one well-formed F5 release-manifest YAML document") from None
    releases = doc.get("releases") if isinstance(doc, dict) else None
    if not isinstance(releases, list) or not all(isinstance(entry, dict) for entry in releases):
        raise ValueError("Expected a releases list in the F5 manifest")
    selected = [entry for entry in releases if entry.get("version") == version]
    if len(selected) != 1:
        raise ValueError("Expected exactly one release matching the supplied 2.4.3 version")
    charts = selected[0].get("helm_charts")
    if not isinstance(charts, list) or not all(isinstance(entry, dict) for entry in charts):
        raise ValueError("Expected a helm_charts list in the matching release")

    lock = {"manifest_version": version, "manifest_yaml_sha256": hashlib.sha256(data).hexdigest()}
    for name in (f"charts/{FLO_CHART}", CERT_GEN):
        versions = [entry.get("version") for entry in charts if entry.get("name") == name]
        if len(versions) != 1 or not matches(versions[0], r"v?[0-9]+\.[0-9]+\.[0-9]+" + VERSION_SUFFIX):
            raise ValueError(f"Expected exactly one valid version for {name} in the matching release")
        lock[name] = versions[0]
    return lock


def read_config(path):
    config = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(config, dict) or config.keys() != CONFIG_FIELDS:
        raise ValueError("Use exactly the configuration fields in lab.example.json")
    if not matches(config["git_repo_url"], r"https://[a-zA-Z0-9.-]+(?::[0-9]+)?/[a-zA-Z0-9._/-]+"):
        raise ValueError("Set git_repo_url to an HTTPS Git URL without credentials, query or fragment")
    if not matches(config["git_revision"], r"[a-zA-Z0-9_][a-zA-Z0-9._/-]*") or config["git_revision"] == "HEAD":
        raise ValueError("Set git_revision to an explicit Git branch, tag or commit")
    for key in ("argocd_namespace", "argocd_project", "storage_class"):
        if not matches(config[key], DNS_LABEL + rf"(?:\.{DNS_LABEL})*" if key != "argocd_namespace" else DNS_LABEL):
            raise ValueError(f"Set {key} to a valid Kubernetes name")
    if config["argocd_project"] == "default":
        raise ValueError("Use a dedicated Argo CD project for this lab")
    for key in ("external_interface", "internal_interface"):
        if not matches(config[key], r"[a-zA-Z0-9_][a-zA-Z0-9_.-]{0,14}"):
            raise ValueError(f"Set {key} to a Linux interface name")
    if config["external_interface"] == config["internal_interface"]:
        raise ValueError("Set distinct external and internal parent interfaces")
    for key in ("pod_cidr", "service_cidr"):
        try:
            value = config[key]
            if not isinstance(value, str) or not matches(value, r"[0-9A-Fa-f:.]+/[0-9]+"):
                raise ValueError
            config[key] = str(ipaddress.ip_network(value, strict=True))
        except ValueError:
            raise ValueError(f"Set {key} to one network CIDR") from None
    mtu = config["tmm_mtu"]
    if type(mtu) is not int or not 68 <= mtu <= 65535:
        raise ValueError("Set tmm_mtu to an integer between 68 and 65535")
    return config


def template(name, **values):
    text = (ROOT / "templates" / name).read_text(encoding="utf-8")
    return Template(text).substitute({key: json.dumps(value) for key, value in values.items()})


def bundle(config, lock):
    def git_source(directory):
        return {"repoURL": config["git_repo_url"], "targetRevision": config["git_revision"],
                "path": f"{GIT_PATH}/{directory}"}

    def application(name, source, *, namespace=BNK_NAMESPACE, sync_policy=None):
        app = {
            "apiVersion": "argoproj.io/v1alpha1",
            "kind": "Application",
            "metadata": {"name": name, "namespace": config["argocd_namespace"]},
            "spec": {"project": config["argocd_project"], "source": source,
                     "destination": {"name": "in-cluster", "namespace": namespace}},
        }
        if sync_policy is not None:
            app["spec"]["syncPolicy"] = sync_policy
        return app

    def bootstrap_policy(*options):
        return {"automated": {"prune": False, "selfHeal": True},
                "syncOptions": ["Prune=false", "FailOnSharedResource=true", *options]}

    cert_manager_source = {
        "repoURL": CERT_MANAGER_REPO, "chart": CERT_MANAGER, "targetRevision": CERT_MANAGER_VERSION,
        "helm": {"valuesObject": {
            "crds": {"enabled": True},
            "global": {"leaderElection": {"namespace": CERT_MANAGER}},
            # The operator checks the API before applying any issuers or certificates.
            "startupapicheck": {"enabled": False},
        }},
    }
    bootstrap = [
        application("bnk-243-namespace", git_source("00-namespace"), sync_policy=bootstrap_policy()),
        application(CERT_MANAGER, cert_manager_source, namespace=CERT_MANAGER,
                    sync_policy=bootstrap_policy("CreateNamespace=true", "ServerSideApply=true")),
    ]

    flo_source = {"repoURL": FLO_REPO, "chart": FLO_CHART,
                  "targetRevision": lock[f"charts/{FLO_CHART}"],
                  "helm": {"valuesObject": yaml.safe_load(template("flo-values.yaml"))}}
    manual_apps = {
        "01-foundation": application("bnk-243-foundation", git_source("01-foundation")),
        "02-flo": application(FLO_CHART, flo_source),
        "03-cne-instance": application("bnk-243-cne-instance", git_source("03-cne-instance")),
        "05-gatewayclass": application("bnk-243-gatewayclass", git_source("05-gatewayclass")),
    }
    return {
        "bootstrap.yaml": yaml.safe_dump_all(bootstrap, sort_keys=False, explicit_start=True),
        "00-namespace/namespace.yaml": yaml.safe_dump({
            "apiVersion": "v1", "kind": "Namespace", "metadata": {"name": BNK_NAMESPACE},
        }, sort_keys=False),
        **{f"applications/{name}.yaml": yaml.safe_dump(app, sort_keys=False) for name, app in manual_apps.items()},
        "01-foundation/network-attachments.yaml": template(
            "network-attachments.yaml.tmpl", external_interface=config["external_interface"],
            internal_interface=config["internal_interface"]),
        "01-foundation/otel-certificates.yaml": template("otel-certificates.yaml"),
        "03-cne-instance/cne-instance.yaml": template(
            "cne-instance.yaml.tmpl", manifest_version=lock["manifest_version"],
            storage_class=config["storage_class"], tmm_mtu=str(config["tmm_mtu"]),
            tmm_routes=f'{config["pod_cidr"]},{config["service_cidr"]}'),
        "05-gatewayclass/gatewayclass.yaml": template("gatewayclass.yaml"),
        "release-lock.json": json.dumps(lock, indent=2) + "\n",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True, help="extracted, verified F5 release YAML")
    parser.add_argument("--manifest-version", required=True, help="verified 2.4.3 release-manifest version")
    parser.add_argument("--output", type=Path, default=ROOT / "rendered", help="new directory (must not exist)")
    args = parser.parse_args()
    try:
        files = bundle(read_config(args.config), release_lock(args.manifest, args.manifest_version))
        args.output.mkdir()
        for relative, content in files.items():
            path = args.output / relative
            path.parent.mkdir(exist_ok=True)
            path.write_text(content, encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.exit(1, f"Render failed: {error}. Use only a successfully rendered bundle.\n")
    print(f"Rendered BNK lab bundle to {args.output}")


if __name__ == "__main__":
    main()
