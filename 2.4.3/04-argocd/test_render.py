"""Offline CLI checks using synthetic release data."""

import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import yaml


ROOT = Path(__file__).resolve().parent
GIT_OUTPUT = "2.4.3/04-argocd/rendered"
GIT_URL = "https://example.invalid/lab.git"
GIT_COMMIT = "0123456789abcdef" * 2 + "01234567"
VERSION = "2.4.3-test.1"
FLO_VERSION = "1.2.3-test.1"
CERT_GEN_VERSION = "0.1.2-test.1"


class RenderTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        work = Path(directory.name)
        config_path = work / "lab.json"
        config = json.loads((ROOT / "lab.example.json").read_text())
        config.update(git_repo_url=GIT_URL, git_revision=GIT_COMMIT,
                      argocd_namespace="lab-gitops", argocd_project="test-bnk",
                      pod_cidr="10.244.0.0/16", service_cidr="10.96.0.0/12")
        config_path.write_text(json.dumps(config))
        self.manifest = work / "release.yaml"
        self.manifest.write_text(yaml.safe_dump({"releases": [{"version": VERSION, "helm_charts": [
            {"name": "charts/f5-lifecycle-operator", "version": FLO_VERSION},
            {"name": "utils/f5-cert-gen", "version": CERT_GEN_VERSION},
        ]}]}))
        self.output = work / "rendered"
        self.command = [sys.executable, str(ROOT / "render.py"), "--config", str(config_path),
                        "--manifest", str(self.manifest), "--output", str(self.output),
                        "--manifest-version"]

    def render(self, version=VERSION):
        return subprocess.run([*self.command, version], capture_output=True, text=True)

    def yaml_docs(self, path):
        return list(yaml.safe_load_all(path.read_text()))

    def test_bootstrap_scope_and_phased_autosync(self):
        result = self.render()
        self.assertEqual(result.returncode, 0, result.stderr)
        namespace_app, cert_manager_app = self.yaml_docs(self.output / "bootstrap.yaml")
        phases = {}
        for path in (self.output / "applications").glob("*.yaml"):
            app, = self.yaml_docs(path)
            phases[path.stem] = app
        self.assertEqual({phase: app["metadata"]["name"] for phase, app in phases.items()}, {
            "01-foundation": "bnk-243-foundation", "02-flo": "f5-lifecycle-operator",
            "03-cne-instance": "bnk-243-cne-instance", "05-gatewayclass": "bnk-243-gatewayclass",
        })
        for app in (namespace_app, cert_manager_app, *phases.values()):
            self.assertEqual((app["apiVersion"], app["kind"]), ("argoproj.io/v1alpha1", "Application"))
            self.assertEqual(app["metadata"]["namespace"], "lab-gitops")
            self.assertEqual(app["spec"]["project"], "test-bnk")
            policy = app["spec"]["syncPolicy"]
            self.assertIs(policy["automated"]["prune"], False)
            self.assertIs(policy["automated"]["selfHeal"], True)
            self.assertNotEqual(policy["automated"].get("enabled"), False)
            self.assertIn("FailOnSharedResource=true", policy["syncOptions"])
            self.assertNotIn("operation", app)
            self.assertNotIn("status", app)

        self.assertEqual(namespace_app["metadata"]["name"], "bnk-243-namespace")
        self.assertEqual(namespace_app["spec"]["destination"], {"name": "in-cluster", "namespace": "f5-bnk"})
        namespace_source = namespace_app["spec"]["source"]
        self.assertEqual(namespace_source["repoURL"], GIT_URL)
        self.assertEqual(namespace_source["targetRevision"], GIT_COMMIT)
        self.assertEqual(namespace_source["path"], f"{GIT_OUTPUT}/00-namespace")
        namespace_dir = self.output / Path(namespace_source["path"]).name
        self.assertEqual(list(namespace_dir.iterdir()), [namespace_dir / "namespace.yaml"])
        self.assertEqual(self.yaml_docs(namespace_dir / "namespace.yaml"), [
            {"apiVersion": "v1", "kind": "Namespace", "metadata": {"name": "f5-bnk"}},
        ])

        self.assertEqual(cert_manager_app["metadata"]["name"], "cert-manager")
        spec = cert_manager_app["spec"]
        self.assertEqual(spec["destination"], {"name": "in-cluster", "namespace": "cert-manager"})
        self.assertNotIn("sources", spec)
        source = spec["source"]
        self.assertEqual((source["repoURL"], source["chart"], source["targetRevision"]),
                         ("quay.io/jetstack/charts", "cert-manager", "v1.22.0"))
        values = source["helm"]["valuesObject"]
        self.assertIs(values["crds"]["enabled"], True)
        self.assertEqual(values["global"]["leaderElection"]["namespace"], "cert-manager")
        self.assertIs(values["startupapicheck"]["enabled"], False)
        self.assertNotIn("extraObjects", values)
        self.assertIn("CreateNamespace=true", spec["syncPolicy"]["syncOptions"])
        self.assertIn("ServerSideApply=true", spec["syncPolicy"]["syncOptions"])

        for app in phases.values():
            self.assertEqual(app["spec"]["destination"], {"name": "in-cluster", "namespace": "f5-bnk"})
            self.assertNotIn("CreateNamespace=true", app["spec"]["syncPolicy"]["syncOptions"])
        self.assertEqual(phases["02-flo"]["spec"]["source"]["targetRevision"], FLO_VERSION)

        kinds = {}
        for phase in ("01-foundation", "03-cne-instance", "05-gatewayclass"):
            self.assertEqual(phases[phase]["spec"]["source"]["path"], f"{GIT_OUTPUT}/{phase}")
            self.assertEqual(phases[phase]["spec"]["source"]["targetRevision"], GIT_COMMIT)
            kinds[phase] = [doc["kind"] for path in (self.output / phase).glob("*.yaml")
                            for doc in self.yaml_docs(path)]
        self.assertCountEqual(kinds["01-foundation"], ["NetworkAttachmentDefinition"] * 2 + ["Certificate"] * 2)
        self.assertEqual(kinds["03-cne-instance"], ["CNEInstance"])
        self.assertEqual(kinds["05-gatewayclass"], ["GatewayClass"])
        lock = json.loads((self.output / "release-lock.json").read_text())
        self.assertEqual(lock["manifest_yaml_sha256"], hashlib.sha256(self.manifest.read_bytes()).hexdigest())
        self.assertEqual(lock["utils/f5-cert-gen"], CERT_GEN_VERSION)

    def test_invalid_release_emits_no_bootstrap(self):
        result = self.render("2.4.3-not-in-manifest")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Expected exactly one release", result.stderr)
        self.assertFalse(self.output.exists())


if __name__ == "__main__":
    unittest.main()
