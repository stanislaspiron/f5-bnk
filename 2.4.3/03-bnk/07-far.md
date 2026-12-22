# F5 Artifact Registry

The BNK release manifest, Helm charts and container images are hosted at `repo.f5.com`. Obtain the `f5-far-auth-key.tgz` archive for BNK 2.4.3 from [MyF5 Downloads](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/prepare-to-install/download-your-f5-artifact-registry-service-account-key.html#download-the-archive-file-for-your-f5-artifact-registry-service-account-key-from-myf5) and extract it in the lab working directory. It contains `cne_pull_64.json`.

```bash
tar -xzf f5-far-auth-key.tgz
helm registry login --username _json_key_base64 --password-stdin repo.f5.com < cne_pull_64.json
```

Using F5's [pull-secret procedure](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/prepare-to-install/create-a-pull-secret-manifest-for-f5-artifact-registry.html), create `far-pull-secret.yaml` with `metadata.name: far-pull-secret`. If you run the procedure from the lab working directory, use `cne_pull_64.json` in place of `../cne_pull_64.json`. Apply the manifest once in the BNK namespace so FLO, the shared components and the CNE instance can use the same pull secret. The Helm login alone does not give Kubernetes permission to pull images.

```bash
kubectl apply -f far-pull-secret.yaml --namespace "$f5_bnk_namespace"
```

[Back](06-certificate-autority.md)  
[Next](08-Manifest.md)
