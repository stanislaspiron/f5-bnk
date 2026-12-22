# 07 — Namespace and cert-manager

On a clean lab, one `kubectl create` submits both bootstrap Applications with automated sync already enabled. Set the corresponding `INSTALL_*` to `0` only to reuse an owned, empty `f5-bnk` namespace or compatible cert-manager. If reusing cert-manager, set `CERT_RESOURCE_NS` to its actual cluster-resource namespace.

```bash
INSTALL_BNK_NAMESPACE=1
INSTALL_CERT_MANAGER=1
CERT_RESOURCE_NS=cert-manager
[[ $INSTALL_BNK_NAMESPACE =~ ^[01]$ && $INSTALL_CERT_MANAGER =~ ^[01]$ ]]
bootstrap="$pinned/bootstrap.yaml"
if [[ $INSTALL_BNK_NAMESPACE == 0 || $INSTALL_CERT_MANAGER == 0 ]]; then
  bootstrap="$work/bootstrap-local.yaml"
  python3 - "$pinned/bootstrap.yaml" "$INSTALL_BNK_NAMESPACE" "$INSTALL_CERT_MANAGER" > "$bootstrap" <<'PY'
import sys, yaml
with open(sys.argv[1]) as stream:
    apps = list(yaml.safe_load_all(stream))
flags = dict(zip(('bnk-243-namespace', 'cert-manager'), sys.argv[2:]))
yaml.safe_dump_all([app for app in apps if flags[app['metadata']['name']] == '1'], sys.stdout)
PY
fi
wait_apps() { python3 "$guide/wait_apps.py" --context "$LAB_KUBE_CONTEXT" "$1"; }
if [[ -s "$bootstrap" ]]; then
  k -n "$ARGO_NS" create -f "$bootstrap" -o yaml > "$work/bootstrap-created.yaml"
  wait_apps "$work/bootstrap-created.yaml"
fi
k wait --for=jsonpath='{.status.phase}'=Active namespace/f5-bnk "namespace/$CERT_RESOURCE_NS" --timeout=300s
k wait --for=condition=Established crd/certificates.cert-manager.io \
  crd/certificaterequests.cert-manager.io crd/clusterissuers.cert-manager.io --timeout=300s
cmctl --context "$LAB_KUBE_CONTEXT" --namespace f5-bnk check api --wait=5m
```

The pinned cert-manager `v1.22.0` chart owns its CRDs, and `cmctl` checks webhook admission. Every Application gate reads the Kubernetes API and uses the create response to verify the UID and spec. It requires a successful sync at the pinned revision and a later `Synced`/`Healthy` comparison, so old status on an existing or changed Application cannot advance the install. Keep Application specs unchanged and periodic reconciliation enabled during installation. If completion and comparison share a timestamp, the gate waits for the next comparison.

If `create` reports an existing Application, stop and investigate before proceeding. If a wait times out, inspect conditions and sync results with `k -n "$ARGO_NS" describe applications.argoproj.io APP_NAME`. Resolve the reported problem and repeat the wait with the original create response.
