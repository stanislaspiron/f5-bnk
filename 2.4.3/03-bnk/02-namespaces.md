# BNK namespace

Create one namespace for FLO, the shared CNE components and the `CNEInstance` with its workloads. The [lab variables](../01-requirements/01-variables.md) set `f5_bnk_namespace=f5-bnk`.

> This is an unvalidated 2.4.3 lab layout for a fresh install. F5's [Host FLO install guide](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/install-a-cne-instance-using-flo.html#create-the-namespace-for-the-cne-instance-and-create-an-image-pull-secret) and [2.4.3 FLO upgrade guide](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/releases/bnk-upgrade-2.4.2-to-2.4.3-using-flo.html#verify-the-upgrade) use separate core and instance namespaces and do not explicitly confirm co-location. Do not use this lab procedure to migrate an existing installation.

The optional F5 License Proxy stays in `f5-license-proxy`. The cert-manager deployment and ClusterIssuer's CA Secret stay in `cert-manager`.

```bash
kubectl create namespace "$f5_bnk_namespace"
```


[Back](README.md)  
[Next](03-networkAttachmentDefinition.md)
