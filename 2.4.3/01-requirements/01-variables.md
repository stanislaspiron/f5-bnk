# Variables

Create this file in your lab working directory. Adjust the example node list, addresses, interface names and network CIDRs to your cluster. Use Bash 4 or newer for the associative arrays. Run the guide's commands from that directory in the same Bash session.

## Create bnk-env.sh file

The subshell applies `umask 077` only while creating the file. If `bnk-env.sh` already exists, run `chmod 600 bnk-env.sh` before updating it: `umask` does not change existing permissions.

```bash
(umask 077; cat <<'EOF' > bnk-env.sh
f5_bnk_namespace=f5-bnk
f5_flp_namespace=f5-license-proxy
telemetry_namespace=f5-analytics
# Replace only after verifying the exact tag for BNK 2.4.3 in F5 Artifact Registry.
f5_bnk_version="REPLACE_WITH_VERIFIED_2_4_3_MANIFEST_VERSION"
manifest_file=f5-bigip-k8s-manifest-${f5_bnk_version}/bigip-k8s-manifest-${f5_bnk_version}.yaml
f5_storage_class=nfs
tmm_mtu=1500
env_proxy=http://1.2.3.4:8080
# For each node, 
# - nodes int_ip must match internal network IP address defined in /etc/netplan/Internal.yaml
# - nodes int_ip and tmms int_ip must be in same network.
# - tmms ext_ip must match external network IP address configured on connected routers

declare -A nodes=(\
 [1:name]=node1 [1:main_ip]=10.245.0.251 [1:int_ip]=172.16.245.251 [1:label]=workload1 \
 [2:name]=node2 [2:main_ip]=10.245.0.252 [2:int_ip]=172.16.245.252 [2:label]=workload2 \
 [3:name]=node3 [3:main_ip]=10.245.0.253 [3:int_ip]=172.16.245.253 [3:label]=f5-tmm\
)
# If dedicated is true, nodes with label f5-tmm will be tainted to dpu=true:NoSchedule
dedicated_tmm_nodes=false

declare -A tmm=(\
 [1:int_ip]=172.16.245.1 [1:ext_ip]=10.245.2.1 \
 [2:int_ip]=172.16.245.2 [2:ext_ip]=10.245.2.2 \
 [3:int_ip]=172.16.245.3 [3:ext_ip]=10.245.2.3 \
)
# Do not edit these lines
nodes[length]=0; for i in {1..10}; do if [ -n "${nodes[${i}:main_ip]}" ]; then ((nodes[length]++)); fi; done
tmm[length]=0; for i in {1..10}; do if [ -n "${tmm[${i}:int_ip]}" ]; then ((tmm[length]++)); fi; done



# Each interface name must match interface name listed in "ip -br a" command output
external_interface=External
#external_interface=ens192

internal_interface=Internal
#internal_interface=ens224

# pod_network must match pod-network-cidr option in kubeadm init
pod_network=192.168.0.0/16
# service_network must match service-cidr option in kubeadm init (default 10.96.0.0/12)
service_network=10.96.0.0/12

# NFS Configuration
nfs_server=10.171.61.18
nfs_path="/srv/nfs4/"

# Keep this placeholder here; load the MyF5 license JWT in the shell at licensing time.
f5_licenseJWT=XXXXX

bnk_check_manifest_version() {
  if ! [[ ${f5_bnk_version:-} =~ ^2\.4\.3([-+][[:alnum:].+-]+)?$ ]]; then
    printf '%s\n' 'Set f5_bnk_version to the verified BNK 2.4.3 release-manifest tag.' >&2
    return 1
  fi
}

bnk_check_manifest() {
  bnk_check_manifest_version || return 1
  if ! [[ -s ${manifest_file:-} ]] ||
     ! BNK_MANIFEST_VERSION="$f5_bnk_version" yq -e \
       '[.releases[] | select(.version == strenv(BNK_MANIFEST_VERSION))] | length == 1' \
       "$manifest_file" >/dev/null; then
    printf '%s\n' 'The downloaded manifest must contain exactly one release matching f5_bnk_version.' >&2
    return 1
  fi
}

bnk_chart_version() {
  local version
  bnk_check_manifest || return 1
  version=$(BNK_MANIFEST_VERSION="$f5_bnk_version" BNK_CHART="$1" yq -er '
    [.releases[] | select(.version == strenv(BNK_MANIFEST_VERSION))
    | .helm_charts[] | select(.name == strenv(BNK_CHART))]
    | select(length == 1) | .[0].version
  ' "$manifest_file") || version=
  if ! [[ $version =~ ^v?[0-9]+\.[0-9]+\.[0-9]+([-+][[:alnum:].+-]+)?$ ]]; then
    printf 'Expected one valid chart version for %s in %s.\n' "$1" "$manifest_file" >&2
    return 1
  fi
  printf '%s\n' "$version"
}
EOF
)
```

## Load variables

```bash
source ./bnk-env.sh
```

Re-source the file after editing it. See [Download the release manifest](../03-bnk/08-Manifest.md) for the version checks. Obtain the license JWT separately from MyF5 for the [licensing step](../03-bnk/12a-licensing.md).
