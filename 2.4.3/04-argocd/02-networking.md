# 02 — Worker networking and Multus

On the workstation, print the assignments for the eligible TMM nodes:

```bash
printf 'EXT_IF=%q\nINT_IF=%q\nTMM_MTU=%q\n' "$EXT_IF" "$INT_IF" "$TMM_MTU"
```

On **each eligible TMM node**, paste the assignments. Identify the two dedicated data NICs and configure persistent links/VLANs in the host or hypervisor. Leave management and the primary CNI in place. Confirm the VLAN path supports `TMM_MTU` and allows the macvlan MAC addresses.

```bash
ip -br address
ip route show default
ip -d link show dev "$EXT_IF"
ip -d link show dev "$INT_IF"
```

```bash
(
  set -e
  for nic in "$EXT_IF" "$INT_IF"; do
    sudo ip link set dev "$nic" up
    ip -br link show dev "$nic"
    test "$(cat "/sys/class/net/$nic/carrier")" = 1
    test "$(cat "/sys/class/net/$nic/mtu")" -ge "$TMM_MTU"
  done
)
sudo ls -l /etc/cni/net.d /opt/cni/bin
sudo test -x /opt/cni/bin/macvlan
```

If `macvlan` is missing, get the [CNI plugins archive](https://github.com/containernetworking/plugins/releases) for the node architecture and verify its published checksum. Install the delegate on affected nodes (standard CNI path shown).

```bash
read -r -p 'Absolute path to verified CNI plugins tar.gz: ' CNI_ARCHIVE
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

Back on the workstation, check for existing Multus:

```bash
k get ds -A
k get crd network-attachment-definitions.k8s.cni.cncf.io --ignore-not-found
```

If absent, use `deployments/multus-daemonset-thick.yml` from an [approved Multus release](https://github.com/k8snetworkplumbingwg/multus-cni/blob/master/docs/quickstart.md). Review CNI paths and pin container and init images to that release. Verify the first default CNI config in filename order is the existing primary CNI (Calico in this lab); if discovery differs, set an explicit default delegate in the approved manifest.

```bash
read -r -p 'Approved release Multus raw YAML URL: ' MULTUS_URL
```

```bash
MULTUS_MANIFEST="$work/multus.yaml"
curl -fsSL "${MULTUS_URL:?}" -o "$MULTUS_MANIFEST"
test -s "$MULTUS_MANIFEST"
"${EDITOR:-vi}" "$MULTUS_MANIFEST"
k apply -f "$MULTUS_MANIFEST"
```

Use the installed DaemonSet's names. Require it to cover eligible nodes.

```bash
MULTUS_NS=kube-system
MULTUS_DS=kube-multus-ds
k -n "$MULTUS_NS" rollout status "daemonset/$MULTUS_DS" --timeout=300s
k -n "$MULTUS_NS" get "daemonset/$MULTUS_DS" -o wide
k -n "$MULTUS_NS" get pods -o wide
k wait --for=condition=Established crd/network-attachment-definitions.k8s.cni.cncf.io --timeout=120s
k get nodes -o wide
```
