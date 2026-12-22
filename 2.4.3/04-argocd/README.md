# BNK 2.4.3 (Host) with Argo CD

Start with an existing self-managed Kubernetes 1.35 cluster and working Argo CD. Run these steps in order for a clean, connected `f5-bnk` lab.

1. [Variables and cluster checks](01-variables.md)
2. [Worker networking and Multus](02-networking.md)
3. [RWX storage](03-storage.md)
4. [F5 artifacts and rendering](04-f5-artifacts.md)
5. [Argo CD project and repositories](05-argocd.md)
6. [Git visibility](06-git.md)
7. [Namespace and cert-manager](07-bootstrap.md)
8. [Foundation: CA, attachments, certificates and pull Secret](08-foundation.md)
9. [FLO and CWC TLS Secrets](09-flo.md)
10. [CNE instance and CWC readiness](10-cne-instance.md)
11. [Connected license](11-license.md)
12. [GatewayClass and BNK verification](12-verification.md)
