"""Exercise the Application status gate without a Kubernetes API."""

from copy import deepcopy
import unittest

from wait_apps import pending_reason


class WaitAppsTest(unittest.TestCase):
    def setUp(self):
        source = {"repoURL": "quay.io/jetstack/charts", "chart": "cert-manager",
                  "targetRevision": "v1.22.0", "helm": {"valuesObject": {"crds": {"enabled": True}}}}
        self.created = {"metadata": {"uid": "new-uid"}, "spec": {"source": source}}
        self.live = deepcopy(self.created)
        self.live["status"] = {
            "operationState": {"phase": "Succeeded", "finishedAt": "2026-01-01T00:00:01Z",
                               "syncResult": {"revision": "v1.22.0", "source": deepcopy(source)}},
            "sync": {"status": "Synced", "revision": "v1.22.0", "comparedTo": {"source": deepcopy(source)}},
            "health": {"status": "Healthy"},
            "reconciledAt": "2026-01-01T00:00:02Z",
        }

    def test_fresh_status_for_expected_revision_passes(self):
        self.assertIsNone(pending_reason(self.created, self.live))

    def test_ready_status_on_a_different_uid_or_spec_is_rejected(self):
        replaced = deepcopy(self.live)
        replaced["metadata"]["uid"] = "other-uid"
        with self.assertRaisesRegex(ValueError, "replaced"):
            pending_reason(self.created, replaced)
        self.live["spec"]["source"]["helm"]["valuesObject"]["crds"]["enabled"] = False
        with self.assertRaisesRegex(ValueError, "spec changed"):
            pending_reason(self.created, self.live)

    def test_ready_comparison_without_fresh_matching_sync_stays_pending(self):
        self.assertIsNotNone(pending_reason(self.created, self.created))
        for field in ("operationState", "sync"):
            with self.subTest(field=field):
                live = deepcopy(self.live)
                record = live["status"][field]
                record.get("syncResult", record)["revision"] = "v1.21.0"
                self.assertIsNotNone(pending_reason(self.created, live))
        self.live["status"]["reconciledAt"] = "2026-01-01T00:00:01Z"
        self.assertIsNotNone(pending_reason(self.created, self.live))
