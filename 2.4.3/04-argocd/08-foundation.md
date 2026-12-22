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

Test both macvlan attachments on an eligible node. These attachments have no IPAM; check links and network names.

```bash
k get nodes -L kubernetes.io/hostname
read -r -p 'Eligible TMM node hostname label (kubernetes.io/hostname): ' TEST_NODE
```

```bash
k -n f5-bnk create -f - <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: bnk-macvlan-probe
  annotations:
    k8s.v1.cni.cncf.io/networks: external-net,internal-net
spec:
  restartPolicy: Never
  nodeSelector:
    kubernetes.io/hostname: "${TEST_NODE:?}"
  containers:
  - name: probe
    image: "${TEST_IMAGE}"
    command: [sh, -c, 'sleep 900']
EOF
k -n f5-bnk wait --for=condition=Ready pod/bnk-macvlan-probe --timeout=180s
k -n f5-bnk exec bnk-macvlan-probe -- ip link
k -n f5-bnk get pod/bnk-macvlan-probe \
  -o 'jsonpath={.metadata.annotations.k8s\.v1\.cni\.cncf\.io/network-status}{"\n"}'
```

Require the primary link, `f5-bnk/external-net` and `f5-bnk/internal-net`. If the probe stalls, describe the pod and check the Multus logs. Delete the probe after it passes.

```bash
k -n f5-bnk delete pod/bnk-macvlan-probe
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
