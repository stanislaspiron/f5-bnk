# 04 — F5 artifacts and rendering

Get the exact **BNK 2.4.3 release-manifest tag** from authenticated FAR or F5 release artifact information. Stop if you cannot confirm it. FLO has a separate chart version, read from that manifest.

```bash
{
  read -r -p 'Absolute path to MyF5 f5-far-auth-key.tgz (outside checkout): ' FAR_ARCHIVE
  read -r -p 'Verified BNK 2.4.3 manifest tag: ' F5_MANIFEST_VERSION
}
[[ "$FAR_ARCHIVE" == /* && -s "$FAR_ARCHIVE" ]]
[[ "$F5_MANIFEST_VERSION" =~ ^2\.4\.3([-+][0-9A-Za-z.+-]+)?$ ]]
```

```bash
export HELM_REGISTRY_CONFIG="$work/helm-registry.json"
(
  umask 077
  cd "$work"
  tar -xzf "$FAR_ARCHIVE"
  test -s cne_pull_64.json
  helm registry login --username _json_key_base64 --password-stdin repo.f5.com < cne_pull_64.json
  helm pull oci://repo.f5.com/release/f5-bigip-k8s-manifest --version "$F5_MANIFEST_VERSION"
  tar -tzf "f5-bigip-k8s-manifest-${F5_MANIFEST_VERSION}.tgz"
  tar -xzf "f5-bigip-k8s-manifest-${F5_MANIFEST_VERSION}.tgz"
)
```

Compare Helm's digest with F5's if supplied. If the archive listing shows a different YAML path, use the exact extracted path. Move any previous `rendered` directory aside before rendering again.

```bash
F5_MANIFEST_YAML="$work/f5-bigip-k8s-manifest-${F5_MANIFEST_VERSION}/bigip-k8s-manifest-${F5_MANIFEST_VERSION}.yaml"
test -s "$F5_MANIFEST_YAML"
python3 "$guide/render.py" --config "$work/lab.json" \
  --manifest-version "$F5_MANIFEST_VERSION" --manifest "$F5_MANIFEST_YAML"
cat "$bundle/release-lock.json"
chart_version() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$bundle/release-lock.json" "$1"; }
FLO_VERSION=$(chart_version charts/f5-lifecycle-operator)
CERT_GEN_VERSION=$(chart_version utils/f5-cert-gen)
```

Confirm the installed Argo CD release supports Helm OCI and check its Application schema for `helm.valuesObject`. Review FLO's `Generic` platform, `sharedComponentNamespace`, issuer, pull Secret, cluster-scoped kinds, explicit namespaces and hooks before granting access.

```bash
k explain applications.spec.source.helm.valuesObject --api-version=argoproj.io/v1alpha1
helm show values oci://repo.f5.com/charts/f5-lifecycle-operator \
  --version "$FLO_VERSION" > "$work/flo-upstream-values.yaml"
helm template f5-lifecycle-operator oci://repo.f5.com/charts/f5-lifecycle-operator \
  --version "$FLO_VERSION" --namespace f5-bnk --kube-version "${KUBE_VERSION#v}" \
  --include-crds -f "$guide/templates/flo-values.yaml" > "$work/flo-preview.yaml"
"${EDITOR:-vi}" "$work/flo-upstream-values.yaml" "$work/flo-preview.yaml"
```
