# BNK 2.4.3 Host with Argo CD

This workflow is for a fresh BNK install on the existing lab cluster. FLO, the CNE core and `lab-bnk-gw` all use the existing `f5-bnk` namespace. This is the [lab layout](../03-bnk/02-namespaces.md): F5's clean-install example uses separate core and instance namespaces, and co-location is unverified for 2.4.3. The workflow does not adopt an existing Helm release or migrate an existing BNK install.

Argo CD owns the FLO chart resources, the two Multus attachments, the two OpenTelemetry `Certificate` resources, the `CNEInstance` and the `GatewayClass`. FLO owns the CNE core and instance workloads it creates. cert-manager owns the resulting TLS Secrets. Keep the Applications on **manual sync without prune**. An Argo sync can finish before FLO has reconciled a custom resource or the APIs it installs are ready.

## 0. Prepare the cluster and credentials

- Complete the [2.4.3 platform and sizing checks](../01-requirements/README.md). Use Kubernetes 1.35 for Host, Calico as the primary CNI, Multus with its `NetworkAttachmentDefinition` CRD, and the macvlan plugin. Configure the OS and host networking outside Argo: verify the two parent interfaces, VLANs and MTU on every eligible TMM node. Whole-cluster mode uses a DaemonSet. Have a working RWX storage class (for example, the lab's [NFS provisioner](../01-requirements/04-nfs-storageClass.md)).
- Have an existing, active `f5-bnk` namespace, working [cert-manager](../03-bnk/05-cert-manager.md) and a `Ready` [ClusterIssuer named `bnk-intermediate-ca`](../03-bnk/06-certificate-autority.md). If Gateway API CRDs already exist, check the required **v1.4.1 experimental or later** bundle before deploying the instance; FLO leaves existing Gateway API CRDs in place. If absent, let FLO install them and verify discovery before syncing GatewayClass.
- Bootstrap Argo CD separately; it must manage the same cluster (`in-cluster`). Use an Argo CD version that supports Helm OCI sources and `helm.valuesObject`; check its bundled Helm against F5's Helm recommendation and the selected chart. Provide a dedicated AppProject (example name `bnk-lab`) that allows your Git URL and `repo.f5.com/charts`, the `in-cluster` destination in `f5-bnk`, and the cluster-scoped kinds from the reviewed FLO chart plus `gateway.networking.k8s.io/GatewayClass`. The Argo controller must have matching Kubernetes permissions. Check for existing owners of the chart resources, network attachments, Certificates and GatewayClass before proceeding.
- Register the Git repository and **separately** register `repo.f5.com/charts` in Argo CD as `type: helm` with OCI enabled. Provision the FAR repository credential via approved secret integration or the protected Argo CD repository settings; use the FAR auth identity from [F5's registry procedure](../03-bnk/07-far.md). Keep TLS verification enabled. These credentials let repo-server fetch the chart. Kubernetes also needs the independently provisioned image pull Secret `far-pull-secret` in `f5-bnk` for FLO and its operands. Use approved secret provisioning; a Helm registry login does not create this Secret. Ensure repo-server, nodes and FLO can reach their respective Git and FAR endpoints.
- Obtain the MyF5 license JWT separately. For connected licensing, the CWC needs HTTPS egress to F5's licensing service. Artifact Registry credentials and the license JWT are different inputs.

Verify the context before running any of the following commands. Use the Argo CLI connected to the intended Argo CD installation and `kubectl` on the lab context. The output of `kubectl get secret ... -o name` below contains names only.

```bash
kubectl config current-context
kubectl get namespace f5-bnk
kubectl wait --for=condition=Ready clusterissuer/bnk-intermediate-ca --timeout=120s
kubectl wait --for=condition=Established crd/network-attachment-definitions.k8s.cni.cncf.io --timeout=120s
kubectl -n f5-bnk get secret far-pull-secret -o name
```

## Render the deployment bundle offline

1. Obtain the exact **BNK 2.4.3 release-manifest version** from F5 release artifact information or authenticated FAR. Have an authorized operator obtain and verify the corresponding release artifact, then extract its `bigip-k8s-manifest-<version>.yaml` outside the repository. See the [lab manifest procedure](../03-bnk/08-Manifest.md). Stop if the exact tag or its release YAML is unavailable. The **FLO chart version is separate**; the public upgrade example does not replace the release manifest.
2. Use Python 3 with PyYAML. Copy [`lab.example.json`](lab.example.json) to a local configuration file and fill in the Git URL (credential-free HTTPS), explicit revision, actual pod and service CIDRs, and the rest of the lab settings. Check the case-sensitive parent interface names. Confirm `containerPlatform: Generic`, `sharedComponentNamespace`, the issuer and pull-secret values against the exact FLO chart before syncing. Confirm that the `Large` sizing in the [CNE template](templates/cne-instance.yaml.tmpl) fits the lab.
3. From the repository root, with `F5_MANIFEST_VERSION` and `F5_MANIFEST_YAML` set to the verified version and its extracted YAML path, run:

   ```bash
   python3 2.4.3/04-argocd/render.py \
     --config /path/to/lab.json \
     --manifest-version "${F5_MANIFEST_VERSION:?Set the verified 2.4.3 manifest version}" \
     --manifest "${F5_MANIFEST_YAML:?Set the extracted release YAML path}"
   ```

   The renderer requires exactly one matching `releases[]` record and one valid chart version each for `charts/f5-lifecycle-operator` and `utils/f5-cert-gen` in that record. It records the selected versions and the SHA-256 of the input YAML in `release-lock.json`. The hash identifies the operator-verified input; the renderer does not authenticate the artifact. The FLO Application's `targetRevision` and the CNEInstance's `manifestVersion` come from that selection. No registry or cluster access is needed to render.
4. Review and put the generated resources at `2.4.3/04-argocd/rendered/` in the Git revision Argo will read. Use a protected deployment branch, or publish the resource directories first and point the bootstrap Applications at that resource commit. The Applications can be bootstrapped from local files; they are not an app-of-apps. `--output` can render to a different fresh local directory for review, but does not change the Git paths. The renderer refuses to overwrite an existing bundle; use a fresh directory for a re-render and only replace the reviewed bundle after success.

| Generated path (under `rendered/`) | Role |
| --- | --- |
| `applications/01-foundation.yaml` → `01-foundation/` | Two macvlan attachments and two OpenTelemetry Certificates |
| `applications/02-flo.yaml` | FLO Helm OCI source with lab overrides inline; no chart archive in Git |
| `applications/03-cne-instance.yaml` → `03-cne-instance/` | Whole-cluster BNK Host instance with Gateway API enabled |
| `applications/05-gatewayclass.yaml` → `05-gatewayclass/` | Cluster-scoped GatewayClass |

Keep the original FAR key, registry configuration, pull-secret payloads, CWC private keys, license JWT and disconnected activation files outside Git and outside `rendered/`. The generated BNK resources contain Secret **names** only. With the verified release inputs unavailable here, there is no pre-generated pinned bundle in the guide.

## Sync one phase at a time

Run the next phase only after the checks in the current phase pass. If a CRD check returns `NotFound` while FLO is still reconciling, retry the check and confirm the API is served before continuing. In the Argo CD UI, inspect each app's diff and sync the whole app with **Prune** unselected. The CLI equivalents below assume the repository root:

```bash
apps=2.4.3/04-argocd/rendered/applications
```

### 1. Foundation

```bash
kubectl apply -f "$apps/01-foundation.yaml"
argocd app sync bnk-243-foundation
kubectl -n f5-bnk get network-attachment-definitions external-net internal-net
kubectl -n f5-bnk wait --for=condition=Ready certificate/external-otelsvr \
  certificate/external-f5ingotelsvr --timeout=300s
```

### 2. FLO and CWC TLS prerequisites

```bash
kubectl apply -f "$apps/02-flo.yaml"
argocd app sync f5-lifecycle-operator
kubectl -n f5-bnk rollout status deployment/f5-lifecycle-operator --timeout=300s
kubectl wait --for=condition=Established crd/cneinstances.k8s.f5.com --timeout=300s
kubectl api-resources --api-group=k8s.f5.com
```

Confirm discovery lists namespaced `CNEInstance` at `k8s.f5.com/v1`; if the selected chart uses another Deployment name, use the deployment shown in the FLO Application's resources. Inspect any Helm hooks in the verified chart before syncing: Argo translates supported hooks and manages the lifecycle itself, so behavior under `helm install --wait` does not demonstrate Argo readiness.

Provision `cwc-license-certs` and `cwc-license-client-certs` in `f5-bnk` using the [F5 certificate generator procedure](../03-bnk/10-cwc-certificates.md) and the `utils/f5-cert-gen` version in `release-lock.json`. Generate for the actual CWC service DNS name (`f5-spk-cwc.f5-bnk.svc.cluster.local` with the lab cluster domain). Use a private temporary workspace outside the checkout under a restrictive umask, or approved secret tooling. For a fresh manual install, use `kubectl -n f5-bnk create -f cwc-license-certs.yaml -f cwc-license-client-certs.yaml` from that workspace, then remove the temporary key material. Check both Secret names before creating the instance:

```bash
kubectl -n f5-bnk get secret cwc-license-certs cwc-license-client-certs -o name
```

### 3. CNE instance

```bash
kubectl apply -f "$apps/03-cne-instance.yaml"
argocd app sync bnk-243-cne-instance
kubectl -n f5-bnk get cneinstance lab-bnk-gw
kubectl -n f5-bnk get deploy,sts,ds,pods,pvc,jobs
kubectl wait --for=condition=Established crd/licenses.k8s.f5net.com --timeout=300s
kubectl -n f5-bnk get endpointslices -l kubernetes.io/service-name=f5-spk-cwc
```

Check that FLO reconciled the instance, the CNE core and instance workloads are coming up, the required PVCs are `Bound`, and the CRD installer Job completed if present. Use the [F5 workload checklist](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/install-a-cne-instance-using-flo.html#verify-the-installation) to check the expected workloads for the selected features. Confirm the CWC pods are ready, the CWC service has a ready endpoint, and the `License` API is served before attempting activation. If workloads are failing to start, investigate before proceeding; `Synced` is only evidence that Argo applied the `CNEInstance`.

### 4. License (local operator step)

Generate `f5-cne-cluster-license.yaml` locally using the [license manifest](../03-bnk/12a-licensing.md#apply-the-connected-license). Never copy it to `rendered/` or commit it: the JWT is in `spec.jwt`. For **first-time creation**, use the verified lab context and CWC namespace. Restrict read access to the `License` resource and avoid logging or exporting it.

```bash
kubectl --context "${LAB_KUBE_CONTEXT:?Set the verified lab context}" -n f5-bnk create -f f5-cne-cluster-license.yaml
kubectl --context "$LAB_KUBE_CONTEXT" -n f5-bnk get license.k8s.f5net.com f5-cne-cluster-license
```

Wait for `STATE` to be `Active` before moving on. If the CR already exists, check its state and use F5's lifecycle procedure for any update. For disconnected mode, set `operationMode: disconnected` in the manifest and complete [F5's manual activation workflow](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/license-your-cluster-flo.html#disconnected-mode-only-license-your-cluster-manually) with `f5-bnk` and the actual CWC service DNS name. The License resource is outside the four Applications.

### 5. GatewayClass

Confirm the CNE controller and expected TMM pods are ready, the compatible Gateway API CRDs are established, and the actual controller name matches `f5.com/f5-bnk-f5-cne-controller` in the [GatewayClass template](templates/gatewayclass.yaml). If the class already exists, confirm ownership before syncing. The class is cluster-scoped and should be created once.

```bash
kubectl wait --for=condition=Established crd/gatewayclasses.gateway.networking.k8s.io --timeout=300s
kubectl api-resources --api-group=gateway.networking.k8s.io
kubectl apply -f "$apps/05-gatewayclass.yaml"
argocd app sync bnk-243-gatewayclass
kubectl wait --for=condition=Accepted gatewayclass/f5-gateway-class --timeout=300s
```

An accepted class is the hand-off to configuring [BNK networks and traffic](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/configure/configure-bnk-network-and-traffic-using-gateway-api/deploy-app-test-traffic.html). It does not validate TMM interfaces, self IPs, Gateways, routes or data-plane traffic.

## References and validation scope

- [Argo CD Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/) documents `valuesObject` and says Helm is used to “inflate charts with `helm template`”; Argo CD handles application lifecycle. [Private Helm repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#helm) documents enabling OCI and omitting the `oci://` prefix from the Argo repository URL.
- [F5 release manifest](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/prepare-to-install/download-the-release-manifest-and-create-its-companion-script.html) describes it as the release bill of materials and shows chart lookup by release version and chart name. [F5 Host instance installation](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/install-a-cne-instance-using-flo.html#install-the-cne-instance-workloads) says FLO “automatically installs the CNE-core workloads and custom resource definitions (CRDs) if they don’t already exist.” This is why a later manual phase checks CWC and API discovery. [F5 licensing](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/license-your-cluster-flo.html) defines `spec.jwt`, CWC placement and the `Active` success state.
- Offline checks with synthetic data parsed all eight emitted YAML files, verified the cross-file references and version pins, and confirmed that invalid release inputs produced no bundle. The license helper was exercised with a mock `kubectl` and a dummy JWT only. The real FAR chart, Argo hook behavior with that chart, co-location and live deployment remain unverified.
