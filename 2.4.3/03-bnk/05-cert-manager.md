# cert-manager

BNK Host needs open-source cert-manager and a ClusterIssuer for internal TLS. If cert-manager is already installed, check its compatibility with your cluster and use the existing installation. Otherwise, use the [F5 cert-manager procedure](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/prepare-your-computer-and-cluster/install-and-configure-open-source-cert-manager.html#install-open-source-cert-manager) to select and install a cert-manager release compatible with Kubernetes 1.35, including its CRDs.

```bash
kubectl get pods --namespace cert-manager
kubectl get crd certificates.cert-manager.io clusterissuers.cert-manager.io
```

[Back](03-networkAttachmentDefinition.md)  
[Next](06-certificate-autority.md)
