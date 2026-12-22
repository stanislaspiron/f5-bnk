# certificate manager

## Install certificate manager

Use the [cluster's compatible open-source cert-manager installation](../03-bnk/05-cert-manager.md). Reuse it if already installed.

## Check pod creation
```bash
kubectl get pod -n cert-manager --watch
```
