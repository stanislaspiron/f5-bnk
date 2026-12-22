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
