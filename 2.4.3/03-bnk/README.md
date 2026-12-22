# Install BIG-IP Next for Kubernetes 2.4.3 (Host)

Complete the [lab prerequisites](../01-requirements/README.md) first. This path uses whole-cluster Gateway API mode on self-managed Kubernetes. Use the [public Host installation guide](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/index.html) to cross-check platform-specific settings; the local procedure has not been run on a 2.4.3 cluster.

1. [Create one BNK namespace for FLO, shared components and the CNE instance](02-namespaces.md)
1. [Create the Multus network attachments](03-networkAttachmentDefinition.md)
1. [Install or verify cert-manager](05-cert-manager.md)
1. [Configure a ClusterIssuer](06-certificate-autority.md)
1. [F5 Artifact Registry](07-far.md)
1. [Download and validate the release manifest](08-Manifest.md)
1. [F5 Lifecycle Operator](11-flo.md)
1. [OpenTelemetry certificates](09-otel-certificates.md)
1. [Cluster-Wide Controller certificates](10-cwc-certificates.md)
1. [CNE instance](12-cne-instance.md)
1. [License the cluster](12a-licensing.md)
1. [GatewayClass](13-gatewaclass.md)

## Legacy examples (untested on 2.4.3)

- [Node labels and dedicated-node taints](01-label.md) and [egress network annotation](04-network-annotation.md).
- [TMM VLANs](14-tmm-networking.md), [log publisher](15-log-publisher.md), and [VXLAN checksum workaround](15-vxlan-disable-checksum.md).
- [FLO with F5 License Proxy](11-flo-license-proxy.md).

[Back](../README.md)
