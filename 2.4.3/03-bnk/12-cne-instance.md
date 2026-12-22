# Install the BNK Host CNE instance

Apply the `CNEInstance` in the same [BNK namespace](02-namespaces.md) as FLO and the shared components. This example configures one whole-cluster Host instance with Gateway API and two macvlan attachments; it assumes every eligible TMM worker has both parent interfaces. `wholeCluster: true` uses DaemonSet mode; a deployment-mode node selector does not restrict this example. Confirm the interface order against the TMM VLAN configuration before assigning self IPs: the inherited lab uses `external-net` for `1.1` and `internal-net` for `1.2`.

Check the [Host CNEInstance procedure](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/install-a-cne-instance-using-flo.html#create-a-manifest-for-the-cne-instance-workloads) for storage, networking and deployment sizing. Choose `deploymentSize` for your lab; `Large` is the documented example, and the older `Small` + Demo Mode sizing was not verified. Set `tmm_mtu`, `pod_network` and `service_network` to match the cluster. The legacy pseudo-CNI egress settings, VXLAN checksum override and lab-specific Calico router settings are outside this ingress example.

The command stops before `kubectl apply` unless the downloaded [release manifest](08-Manifest.md) contains the selected version. The same verified version is used in `spec.manifestVersion`.

```bash
bnk_check_manifest &&
  kubectl apply -f - --namespace "$f5_bnk_namespace" <<EOF
apiVersion: k8s.f5.com/v1
kind: CNEInstance
metadata:
  name: lab-bnk-gw
spec:
  manifestVersion: "$f5_bnk_version"
  storageClassName: "$f5_storage_class"
  product:
    gatewayAPI: true
    type: BNK
  wholeCluster: true
  dpu:
    enabled: false
  telemetry:
    loggingSubsystem:
      enabled: true
    metricSubsystem:
      enabled: true
  certificate:
    clusterIssuer: bnk-intermediate-ca
  deploymentSize: Large
  registry:
    uri: repo.f5.com
    imagePullSecrets:
    - name: far-pull-secret
    imagePullPolicy: IfNotPresent
  networkAttachments:
  - external-net
  - internal-net
  dynamicRouting:
    enabled: false
  coreCollection:
    enabled: false
  advanced:
    envDiscovery:
      enabled: false
      stopOnFail: true
      runAfterSuccess: false
    demoMode:
      enabled: false
    cneController:
      env:
      - name: TMM_DEFAULT_MTU
        value: "$tmm_mtu"
    tmm:
      env:
      - name: TMM_DEFAULT_MTU
        value: "$tmm_mtu"
      - name: TMM_MAPRES_ADDL_VETHS_ON_DP
        value: "TRUE"
      - name: TMM_K8S_ROUTES
        value: "${pod_network},${service_network}"
EOF
```

## Verify the CNE instance

```bash
kubectl get cneinstance lab-bnk-gw --namespace "$f5_bnk_namespace" -o yaml
kubectl get pods --namespace "$f5_bnk_namespace" -o wide
kubectl get pvc --namespace "$f5_bnk_namespace"
```

The pod and PVC checks cover both the shared components and the instance workloads. Wait for the expected workloads to become ready and the required PVCs to bind. The CRD installer Job pod can be `Completed`.

[Back](10-cwc-certificates.md)  
[Next: License the cluster](12a-licensing.md)
