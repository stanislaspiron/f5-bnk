# BIG-IP Next for Kubernetes 2.4.3 lab guide

This guide adapts the repository's 2.2.0 lab for a **clean BNK (Host) installation with F5 Lifecycle Operator (FLO)** on self-managed Kubernetes. The lab uses Calico and Multus with macvlan and targets Gateway API. The [single-namespace BNK layout](03-bnk/02-namespaces.md) and the other lab examples have not been validated on 2.4.3.

1. [Check lab prerequisites and prepare the cluster](01-requirements/README.md).
2. [Install BNK (Host) with FLO](03-bnk/README.md). Verify the exact 2.4.3 release-manifest tag before pulling the manifest or applying a `CNEInstance`.
3. [F5 License Proxy reference](02-f5-license-proxy/README.md) — optional legacy examples, outside the main lab path.

**GitOps alternative:** [Deploy BNK (Host) with Argo CD](04-argocd/README.md) using manually synced Applications for the `f5-bnk` lab.

## F5 references

- [BNK 2.4.3 release notes](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/releases/release-notes-bnk-2.4.3.html#supported-container-orchestration-platforms) — for BNK Host on Kubernetes, the supported version listed is Kubernetes **1.35**, with Helm **4.3** recommended.
- [Clean BNK Host installation with FLO](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/index.html) — platform requirements and installation procedure.
- [FLO upgrade from 2.4.2 to 2.4.3](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/releases/bnk-upgrade-2.4.2-to-2.4.3-using-flo.html#upgrade-f5-lifecycle-operator) — `v2.30.0-0.11.8` is the example FLO chart version. This is an upgrade procedure; this lab is not a direct upgrade from 2.2.0.

[Back to the repository guide](../README.md)
