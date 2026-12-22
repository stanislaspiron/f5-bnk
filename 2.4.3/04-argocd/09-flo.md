# 09 — FLO and CWC TLS Secrets

Check Argo's FLO preview for unapproved kinds or namespaces, resource ownership conflicts and hooks.

```bash
k apply -f "$apps/02-flo.yaml"
a app get f5-lifecycle-operator --hard-refresh
a app manifests f5-lifecycle-operator > "$work/flo-argo-preview.yaml"
test -s "$work/flo-argo-preview.yaml"
"${EDITOR:-vi}" "$work/flo-argo-preview.yaml"
```

Sync without prune. Use the Deployment name from the preview if different. Require the `CNEInstance` API before proceeding.

```bash
a app sync f5-lifecycle-operator
k -n f5-bnk rollout status deployment/f5-lifecycle-operator --timeout=300s
k wait --for=create crd/cneinstances.k8s.f5.com --timeout=300s
k wait --for=condition=Established crd/cneinstances.k8s.f5.com --timeout=300s
k api-resources --api-group=k8s.f5.com
k explain cneinstance --api-version=k8s.f5.com/v1
```

Use the locked F5 cert-generator version and the cluster's CWC service DNS name.

```bash
(
  umask 077
  mkdir "$work/cwc"
  cd "$work/cwc"
  helm pull oci://repo.f5.com/utils/f5-cert-gen --version "$CERT_GEN_VERSION"
  tar -xzf "f5-cert-gen-${CERT_GEN_VERSION}.tgz"
  sh cert-gen/gen_cert.sh -s=api-server -a="f5-spk-cwc.f5-bnk.svc.${CLUSTER_DOMAIN}" -n=1
  k -n f5-bnk create -f cwc-license-certs.yaml -f cwc-license-client-certs.yaml
)
k -n f5-bnk get secret cwc-license-certs cwc-license-client-certs -o name
rm -r "$work/cwc"
```
