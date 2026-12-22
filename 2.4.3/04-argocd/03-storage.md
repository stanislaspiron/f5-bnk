# 03 — RWX storage

If the selected ReadWriteMany class exists, run only the mount test below.

```bash
k get storageclass "$STORAGE_CLASS" --ignore-not-found
k get csidrivers
```

## Provision NFS if needed

Use an NFSv4 export reachable from the CSI controller and workers (TCP/2049). Install the NFS client on each cluster node if missing (Ubuntu: `sudo apt-get install -y nfs-common`). For a new dedicated export on an isolated Ubuntu **NFS server**, allow only the cluster's actual client CIDR. This example grants root access on that dedicated export.

```bash
read -r -p 'CIDR of authorized Kubernetes NFS clients: ' NFS_CLIENT_CIDR
```

```bash
(
  set -euo pipefail
  [[ "$NFS_CLIENT_CIDR" =~ ^[0-9a-fA-F:.]+/[0-9]{1,3}$ ]]
  sudo apt-get update
  sudo apt-get install -y nfs-kernel-server
  sudo mkdir -p /srv/nfs4
  printf '/srv/nfs4 %s(rw,sync,no_root_squash,no_subtree_check)\n' "$NFS_CLIENT_CIDR" |
    sudo tee /etc/exports.d/bnk-243.exports >/dev/null
  sudo exportfs -ra
  sudo exportfs -v
)
```

On the **workstation**, install the NFS CSI driver only if there is no compatible managed driver.

```bash
helm repo add csi-driver-nfs "https://raw.githubusercontent.com/kubernetes-csi/csi-driver-nfs/master/charts"
helm repo update csi-driver-nfs
helm search repo csi-driver-nfs/csi-driver-nfs --versions
```

```bash
{
  read -r -p 'Approved NFS CSI chart version for Kubernetes 1.35: ' NFS_CSI_VERSION
  read -r -p 'Kubelet root directory [/var/lib/kubelet]: ' KUBELET_DIR
}
```

```bash
helm install csi-driver-nfs csi-driver-nfs/csi-driver-nfs \
  --version "${NFS_CSI_VERSION:?}" --kube-context "$LAB_KUBE_CONTEXT" --namespace kube-system \
  --set-string "kubeletDir=${KUBELET_DIR:-/var/lib/kubelet}" --wait --timeout 5m
k get csidriver nfs.csi.k8s.io
```

Create the selected class if missing:

```bash
{
  read -r -p 'NFS server address or DNS name: ' NFS_SERVER
  read -r -p 'NFSv4 mount path from the client [/srv/nfs4]: ' NFS_SHARE
}
```

```bash
k create -f - <<EOF
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: ${STORAGE_CLASS}
provisioner: nfs.csi.k8s.io
parameters:
  server: "${NFS_SERVER:?}"
  share: "${NFS_SHARE:-/srv/nfs4}"
mountOptions: ["nfsvers=4"]
reclaimPolicy: Retain
volumeBindingMode: Immediate
EOF
```

## Verify two-node mounting and primary DNS

Use a test image allowed to write to the export. A `Retain` class may leave the test PV and backend directory for the storage owner to clean up.

```bash
probe_ns=bnk-243-preflight
k create namespace "$probe_ns"
k -n "$probe_ns" create -f - <<EOF
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: rwx-probe
spec:
  storageClassName: ${STORAGE_CLASS}
  accessModes: [ReadWriteMany]
  resources:
    requests: {storage: 1Gi}
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: rwx-probe
spec:
  replicas: 2
  selector:
    matchLabels: {app: rwx-probe}
  template:
    metadata:
      labels: {app: rwx-probe}
    spec:
      affinity:
        podAntiAffinity:
          requiredDuringSchedulingIgnoredDuringExecution:
          - labelSelector:
              matchLabels: {app: rwx-probe}
            topologyKey: kubernetes.io/hostname
      containers:
      - name: probe
        image: "${TEST_IMAGE}"
        command: [sh, -c, 'sleep 1800']
        volumeMounts:
        - {name: shared, mountPath: /shared}
      volumes:
      - name: shared
        persistentVolumeClaim: {claimName: rwx-probe}
EOF
k -n "$probe_ns" rollout status deployment/rwx-probe --timeout=300s
k -n "$probe_ns" wait --for=jsonpath='{.status.phase}'=Bound pvc/rwx-probe --timeout=120s
k -n "$probe_ns" get pods -l app=rwx-probe -o wide
pods=$(k -n "$probe_ns" get pods -l app=rwx-probe -o name)
mapfile -t probe_pods <<< "$pods"
[[ ${#probe_pods[@]} == 2 ]]
for pod in "${probe_pods[@]}"; do
  k -n "$probe_ns" exec "$pod" -- nslookup "kubernetes.default.svc.$CLUSTER_DOMAIN"
done
k -n "$probe_ns" exec "${probe_pods[0]}" -- sh -c 'echo ready > /shared/bnk-rwx-check'
k -n "$probe_ns" exec "${probe_pods[1]}" -- sh -c 'test "$(cat /shared/bnk-rwx-check)" = ready'
k -n "$probe_ns" exec "${probe_pods[1]}" -- rm /shared/bnk-rwx-check
k delete namespace "$probe_ns"
```

If the test fails, inspect `k -n "$probe_ns" describe pvc/rwx-probe` and `k -n "$probe_ns" describe pods -l app=rwx-probe` before continuing.
