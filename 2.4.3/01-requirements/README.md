# BNK 2.4.3 lab prerequisites

## Platform and tools

- Use self-managed **Kubernetes 1.35** for BNK (Host). F5 recommends **Helm 4.3** for this combination in the [2.4.3 release notes](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/releases/release-notes-bnk-2.4.3.html#supported-container-orchestration-platforms). The Kubernetes 1.30 / Helm 3.18 row is for BNK (DPU).
- F5's [Host system requirements](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/prepare-your-computer-and-cluster/system-requirements.html) specify x86-64 and at least three worker nodes for dSSM, and list a recommended minimum of 256 GB host memory. Size CPU, memory and persistent storage for your workloads. The inherited Demo Mode figures (1 node: 16 vCPU / 48 GB RAM; 2 nodes: 12 vCPU / 32 GB RAM; 3 nodes: 8 vCPU / 32 GB RAM) and the 60 GB disk example are legacy lab sizing, not validated 2.4.3 requirements.
- Use a Linux admin workstation with Bash 4+, `kubectl`, Helm, Mike Farah `yq` v4.43.1 or later, and the tools in F5's [client prerequisites](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/prepare-your-computer-and-cluster/prepare-your-computer.html). Confirm the cluster context and have permissions to create namespaces, CRDs and other cluster-scoped resources.
- Have a MyF5 license JWT and credentials for `repo.f5.com`. The connected example requires the CWC to reach F5's licensing server. Have a compatible open-source cert-manager and a ready ClusterIssuer. Gateway API requires **v1.4.1 experimental or later**; FLO installs an appropriate version if absent, but leaves existing Gateway API CRDs unchanged.

## Prepare the lab

1. [Create the lab variables file](01-variables.md). Use interfaces and addresses from your own cluster.
2. [Prepare and check the Kubernetes cluster](03-kubeadm.md): use Calico for the primary CNI and Multus with macvlan for the TMM networks. Plan one management interface and two TMM-facing interfaces per TMM node; enable the links and validate VLANs, MTU and the pod/service CIDRs. For the legacy egress example, the internal host interface needs an IPv4 address.
3. Provide an available [RWX storage class](04-nfs-storageClass.md) that can mount across nodes. Verify NFS reachability and provisioning before installing BNK. The [Host CNEInstance guide](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/install-a-cne-instance-using-flo.html#create-a-manifest-for-the-cne-instance-workloads) specifies RWX. The legacy local-only provisioner is not an RWX alternative for this lab.
4. Continue to [BNK installation](../03-bnk/README.md).

## Legacy examples (untested on 2.4.3)

- Ubuntu host interface examples: [dedicated TMM](02-host-network.md), [shared host with macvlan](02-host-network-macvlan.md), and [ipvlan](02-host-network-ipvlan.md). F5 lists macvlan and SR-IOV as supported Multus delegates for BNK Host; ipvlan is retained for reference only.
- [Host proxy](03-host-proxy.md) and [VMware port-group settings](vmware-network-security.md).
- [Local storage provisioner](04-local-storageClass.md), [external NFS server](nfs-server.md), and [external rsyslog server](rsyslog-server.md).
- [Calico patch](05-patch-calico.md) and [tmstats memory workaround](patch-memory-init-f5-toda-tmstats.md). Check the current cluster and symptoms before considering either example.

[Back](../README.md)
