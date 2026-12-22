# 08 — Foundation

Create the lab CA unless an approved `bnk-intermediate-ca` ClusterIssuer already exists.

```bash
k create -f - <<EOF
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: bnk-root-ca
spec:
  selfSigned: {}
---
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: bnk-intermediate-ca
  namespace: ${CERT_RESOURCE_NS}
spec:
  isCA: true
  commonName: bnk-intermediate-ca
  secretName: bnk-intermediate-ca
  issuerRef: {name: bnk-root-ca, kind: ClusterIssuer, group: cert-manager.io}
  privateKey: {rotationPolicy: Always}
---
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: bnk-intermediate-ca
spec:
  ca: {secretName: bnk-intermediate-ca}
EOF
k wait --for=condition=Ready clusterissuer/bnk-root-ca --timeout=120s
k -n "$CERT_RESOURCE_NS" wait --for=condition=Ready certificate/bnk-intermediate-ca --timeout=300s
```

After the CA and Multus API are ready, create the Application for attachments and OpenTelemetry certificates.

```bash
k wait --for=condition=Ready clusterissuer/bnk-intermediate-ca --timeout=120s
k wait --for=condition=Established crd/network-attachment-definitions.k8s.cni.cncf.io --timeout=120s
k -n "$ARGO_NS" create -f "$apps/01-foundation.yaml" -o yaml > "$work/foundation-created.yaml"
wait_apps "$work/foundation-created.yaml"
k -n f5-bnk get network-attachment-definitions external-net internal-net
k -n f5-bnk wait --for=condition=Ready certificate/external-otelsvr \
  certificate/external-f5ingotelsvr --timeout=300s
```

Create the FAR image pull Secret for FLO and BNK workloads.

```bash
(
  umask 077
  auth=$(printf '%s' "_json_key_base64:$(<"$work/cne_pull_64.json")" | base64 | tr -d '\n')
  printf '{"auths":{"repo.f5.com":{"auth":"%s"}}}\n' "$auth" > "$work/far-dockerconfig.json"
  k -n f5-bnk create secret generic far-pull-secret --type=kubernetes.io/dockerconfigjson \
    --from-file=.dockerconfigjson="$work/far-dockerconfig.json"
  rm "$work/far-dockerconfig.json"
)
k -n f5-bnk get secret far-pull-secret -o name
```
