# 07 — Namespace and cert-manager

On a clean lab, this applies both bootstrap Applications together. Set the corresponding `INSTALL_*` to `0` only to reuse an owned, empty `f5-bnk` namespace or compatible cert-manager. If reusing cert-manager, set `CERT_RESOURCE_NS` to its actual cluster-resource namespace.

```bash
INSTALL_BNK_NAMESPACE=1
INSTALL_CERT_MANAGER=1
CERT_RESOURCE_NS=cert-manager
bootstrap="$bundle/bootstrap.yaml"
if [[ $INSTALL_BNK_NAMESPACE == 0 || $INSTALL_CERT_MANAGER == 0 ]]; then
  bootstrap="$work/bootstrap-local.yaml"
  python3 - "$bundle/bootstrap.yaml" "$INSTALL_BNK_NAMESPACE" "$INSTALL_CERT_MANAGER" > "$bootstrap" <<'PY'
import sys, yaml
with open(sys.argv[1]) as stream:
    apps = list(yaml.safe_load_all(stream))
flags = dict(zip(('bnk-243-namespace', 'cert-manager'), sys.argv[2:]))
yaml.safe_dump_all([app for app in apps if flags[app['metadata']['name']] == '1'], sys.stdout)
PY
fi
if [[ -s "$bootstrap" ]]; then k apply -f "$bootstrap"; fi
if [[ $INSTALL_BNK_NAMESPACE == 1 ]]; then a app wait bnk-243-namespace --sync --health --timeout 300; fi
if [[ $INSTALL_CERT_MANAGER == 1 ]]; then a app wait cert-manager --sync --health --timeout 300; fi
k wait --for=jsonpath='{.status.phase}'=Active namespace/f5-bnk "namespace/$CERT_RESOURCE_NS" --timeout=300s
k wait --for=condition=Established crd/certificates.cert-manager.io \
  crd/certificaterequests.cert-manager.io crd/clusterissuers.cert-manager.io --timeout=300s
cmctl --context "$LAB_KUBE_CONTEXT" --namespace f5-bnk check api --wait=5m
```

Only bootstrap apps autosync (self-heal on, prune off). The pinned cert-manager `v1.22.0` chart owns its CRDs, and `cmctl` checks webhook admission. If an app wait times out, inspect its conditions with `a app get APP_NAME --hard-refresh`.
