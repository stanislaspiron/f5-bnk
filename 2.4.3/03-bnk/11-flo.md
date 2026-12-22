# F5 Lifecycle Operator

Install F5 Lifecycle Operator (FLO) in the [BNK namespace](02-namespaces.md) and set `sharedComponentNamespace` to that same namespace. Use the version from `charts/f5-lifecycle-operator` in the [verified release manifest](08-Manifest.md).

F5's [2.4.2 to 2.4.3 upgrade guide](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/releases/bnk-upgrade-2.4.2-to-2.4.3-using-flo.html#upgrade-f5-lifecycle-operator) shows `--version v2.30.0-0.11.8` as an example and instructs you to use the FLO version for your target release. For platform-specific prerequisites, see the [Host FLO install documentation](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/prepare-the-cne-core-and-install-flo.html#install-f5-lifecycle-operator).

## FLO values

The override below uses the lab's namespace, pull secret and ClusterIssuer. Confirm `containerPlatform: Generic` (the inherited value for vanilla Kubernetes) with the selected chart before using the example. F5's clean-install example is for OpenShift and uses `OCP`.

```bash
f5_flo_version=$(bnk_chart_version charts/f5-lifecycle-operator) &&
  helm show values oci://repo.f5.com/charts/f5-lifecycle-operator --version "$f5_flo_version"
```

```bash
cat <<EOF > flo-values.yaml
global:
  imagePullSecrets:
  - name: far-pull-secret
  certmgr:
    clusterIssuer: bnk-intermediate-ca
image:
  repository: repo.f5.com/images
  pullPolicy: IfNotPresent
containerPlatform: Generic
sharedComponentNamespace: "$f5_bnk_namespace"
sharedDssm: true
EOF
```

## Install FLO

```bash
f5_flo_version=$(bnk_chart_version charts/f5-lifecycle-operator) &&
  helm install f5-lifecycle-operator oci://repo.f5.com/charts/f5-lifecycle-operator \
    --version "$f5_flo_version" --values flo-values.yaml \
    --namespace "$f5_bnk_namespace" --wait
```

Helm waits for FLO to be ready. Check the shared and instance workloads together after [creating the CNE instance](12-cne-instance.md#verify-the-cne-instance).

[License the cluster](12a-licensing.md) after the CNE instance is installed. The old embedded license values, proxy overrides and manually seeded `CNEManifest` are outside this clean-install path.

[Back](08-Manifest.md)  
[Next](09-otel-certificates.md)
