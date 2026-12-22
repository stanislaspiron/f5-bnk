# Step 2: Prepare networking and RWX storage

Use the Bash session and inputs from [step 1](README.md#1-set-inputs-and-check-the-cluster). This lab assumes a working Calico primary network. For other platform layouts, get the platform team's approved CNI integration, NIC/VLAN configuration and RWX provisioner before continuing.

## 2a. Prepare both macvlan parent interfaces on each eligible node

On the workstation, print the exact inputs to use on the nodes:

```bash
printf 'EXT_IF=%q\nINT_IF=%q\nTMM_MTU=%q\n' "$EXT_IF" "$INT_IF" "$TMM_MTU"
```

On **each eligible TMM node**, paste those assignments and inspect the interfaces. For the lab, provision two dedicated data NICs in the host/hypervisor configuration, one external-facing and one cluster-facing. Set their VLANs and persistent link settings there; the following `ip` commands only bring up the assigned links for the running boot. Preserve the management interface, default route and Calico configuration. On VMware, check the [macvlan port-group settings](../01-requirements/vmware-network-security.md) so the secondary MAC addresses work.

```bash
ip -br address
ip route show default
ip -d link show dev "$EXT_IF"
ip -d link show dev "$INT_IF"
# Run only after identifying these as the two dedicated data links.
(
  set -e
  for nic in "$EXT_IF" "$INT_IF"; do
    sudo ip link set dev "$nic" up
    ip -br link show dev "$nic"
    test "$(cat "/sys/class/net/$nic/mtu")" -ge "$TMM_MTU" || { printf 'MTU too small: %s\n' "$nic" >&2; exit 1; }
  done
)
sudo ls -l /etc/cni/net.d /opt/cni/bin
sudo test -x /opt/cni/bin/macvlan
```

Require carrier on both links and MTU at least `TMM_MTU`, including the upstream VLAN path. The existing runtime's CNI paths must match the Multus deployment. For standard `/opt/cni/bin`, if `macvlan` is missing, obtain an approved [CNI plugins release archive](https://github.com/containernetworking/plugins/releases) for the node architecture and verify its published checksum. On each affected node install just that delegate from the verified archive; otherwise use the platform's packaging.

```bash
read -r -p 'Absolute path to the verified CNI plugins tar.gz: ' CNI_ARCHIVE
```

```bash
(
  set -euo pipefail
  test -s "$CNI_ARCHIVE"
  stage=$(mktemp -d)
  tar -xzf "$CNI_ARCHIVE" -C "$stage"
  sudo install -m 0755 "$stage/macvlan" /opt/cni/bin/macvlan
  rm -r "$stage"
  sudo test -x /opt/cni/bin/macvlan
)
```

## 2b. Reuse or install Multus without replacing the primary CNI

Back on the workstation:

```bash
k get ds -A
k get crd network-attachment-definitions.k8s.cni.cncf.io --ignore-not-found
```

If Multus already has an owner, use its DaemonSet and configuration. If absent, the standard-path lab uses `deployments/multus-daemonset-thick.yml` from an approved release of the [upstream thick plugin](https://github.com/k8snetworkplumbingwg/multus-cni/blob/master/docs/quickstart.md#installation). Supply the exact release's raw YAML URL for the download below, or use a reviewed local manifest. Check the runtime's CNI paths on all affected nodes and pin the manifest's container and init container images to the selected release. Auto-configuration delegates to the first default CNI configuration in filename order; verify this is Calico. Where discovery order or paths differ, use a platform-approved manifest with an explicit default delegate. Leave the primary CNI and the legacy Calico patches alone.

```bash
read -r -p 'Approved release Multus raw YAML URL: ' MULTUS_URL
```

```bash
# Only if Multus is absent. For a reviewed local file, set MULTUS_MANIFEST to its path and skip curl.
MULTUS_MANIFEST="$work/multus.yaml"
curl -fsSL "${MULTUS_URL:?}" -o "$MULTUS_MANIFEST"
test -s "$MULTUS_MANIFEST"
"${EDITOR:-vi}" "$MULTUS_MANIFEST"
k apply -f "$MULTUS_MANIFEST"
```

```bash
# Change the names if reusing a differently named installation.
MULTUS_NS=kube-system
MULTUS_DS=kube-multus-ds
k -n "$MULTUS_NS" rollout status "daemonset/$MULTUS_DS" --timeout=300s
k -n "$MULTUS_NS" get "daemonset/$MULTUS_DS" -o wide
k wait --for=condition=Established crd/network-attachment-definitions.k8s.cni.cncf.io --timeout=120s
k get nodes -o wide
```

Check that the DaemonSet covers the eligible nodes. The new test pods below also exercise the primary network after Multus setup; after foundation sync, verify both secondary attachments.

## 2c. Reuse or provision a ReadWriteMany StorageClass

```bash
k get storageclass "$STORAGE_CLASS" --ignore-not-found
k get csidrivers
```

If the class exists, go straight to the mount test. Otherwise use your platform's RWX storage or the [lab's NFS CSI path](../01-requirements/04-nfs-storageClass.md). You need an NFSv4 server/export reachable from the CSI controller and workers, an approved compatible NFS CSI Helm chart version, and the kubelet root directory. Install the distribution's NFS client prerequisites on the cluster nodes (`sudo apt-get install -y nfs-common` on Ubuntu if needed). Reuse a compatible, already managed `nfs.csi.k8s.io` driver instead of installing it twice.

For an isolated Ubuntu **NFS server** with a new export, run the following on the NFS host. Use the cluster's actual source CIDR; add further explicit CIDRs if required. The lab uses root access on this dedicated export for dynamic provisioning. Use your existing storage policy for a shared server.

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

Allow TCP/2049 from the authorized nodes. On the **workstation**, install the CSI driver only if absent:

```bash
helm repo add csi-driver-nfs https://raw.githubusercontent.com/kubernetes-csi/csi-driver-nfs/master/charts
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

For a **new** class on this driver:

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

## 2d. Prove primary networking and RWX across two nodes

Create a disposable namespace, a claim and two consumers scheduled on different nodes. Use an approved test image that can write to this export under your cluster's admission and storage policy. This exercises provisioning as well as simultaneous mounting. A `Retain` class can leave a test PV/backend directory for the storage owner to clean up.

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
k -n "$probe_ns" get pvc/rwx-probe -o wide
k delete namespace "$probe_ns"
```

If this fails, inspect the claim and pod events with `k -n "$probe_ns" describe pvc/rwx-probe` and `k -n "$probe_ns" describe pods -l app=rwx-probe`. Resolve scheduling, mount, DNS or permissions errors before proceeding. Return to [step 3](README.md#3-download-the-exact-f5-release-and-render).

## Verify both secondary attachments after step 7

In `f5-bnk`, schedule one disposable pod on an eligible node. The lab NADs intentionally use empty IPAM; verify the link attachment, not an IP address.

```bash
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
k -n f5-bnk delete pod/bnk-macvlan-probe
```

Require the primary interface and both `f5-bnk/external-net` and `f5-bnk/internal-net` in the output. If the pod is stuck in `ContainerCreating`, inspect `k -n f5-bnk describe pod/bnk-macvlan-probe` and the Multus DaemonSet logs. Continue with the [FAR image pull Secret in step 7](README.md#7-create-the-lab-ca-sync-foundation-and-create-the-far-secret).
