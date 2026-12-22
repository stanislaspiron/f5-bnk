# BNK 2.4.3 Host with Argo CD

## Quick install — copy and paste

Run from the repo root, one block at a time. Stop on any error. Assumes a fresh lab with Argo CD, its AppProject and repositories, Multus/macvlan and RWX storage ready. See [prerequisites](#prepare-the-cluster-and-argo-cd) for setup and existing cert-manager ownership.

**1. Render** — replace the three example inputs with your edited [`lab.json`](lab.example.json), verified F5 release tag and extracted release YAML.

```bash
kubectl config current-context
LAB_KUBE_CONTEXT=$(kubectl config current-context)
bundle=2.4.3/04-argocd/rendered
apps="$bundle/applications"

python3 2.4.3/04-argocd/render.py \
  --config /path/to/lab.json \
  --manifest-version VERIFIED_2_4_3_TAG \
  --manifest /path/to/bigip-k8s-manifest.yaml
```

**2. Bootstrap** — first make the rendered resource directories available at the Git revision in `lab.json`. The first command creates the namespace and cert-manager Applications together.

```bash
kubectl apply -f "$bundle/bootstrap.yaml" &&
argocd app wait bnk-243-namespace --sync --health --timeout 300 &&
argocd app wait cert-manager --sync --health --timeout 300 &&
cmctl check api --wait=5m
```

**3. Foundation** — create the [lab CA](../03-bnk/06-certificate-autority.md) first.

```bash
kubectl wait --for=condition=Ready clusterissuer/bnk-intermediate-ca --timeout=120s &&
kubectl wait --for=condition=Established crd/network-attachment-definitions.k8s.cni.cncf.io --timeout=120s &&
kubectl apply -f "$apps/01-foundation.yaml" &&
argocd app sync bnk-243-foundation &&
kubectl -n f5-bnk wait --for=condition=Ready certificate/external-otelsvr \
  certificate/external-f5ingotelsvr --timeout=300s
```

**4. FLO** — configure the FAR chart repository and [pull Secret](../03-bnk/07-far.md) first.

```bash
kubectl -n f5-bnk get secret far-pull-secret -o name &&
kubectl apply -f "$apps/02-flo.yaml" &&
argocd app sync f5-lifecycle-operator &&
kubectl -n f5-bnk rollout status deployment/f5-lifecycle-operator --timeout=300s &&
kubectl wait --for=condition=Established crd/cneinstances.k8s.f5.com --timeout=300s
```

**5. CNE instance** — create the [CWC TLS Secrets](../03-bnk/10-cwc-certificates.md) first. Check workload and PVC readiness before licensing.

```bash
kubectl -n f5-bnk get secret cwc-license-certs cwc-license-client-certs -o name &&
kubectl apply -f "$apps/03-cne-instance.yaml" &&
argocd app sync bnk-243-cne-instance &&
kubectl -n f5-bnk get deploy,sts,ds,pods,pvc,jobs &&
kubectl wait --for=condition=Established crd/licenses.k8s.f5net.com --timeout=300s &&
kubectl -n f5-bnk get endpointslices -l kubernetes.io/service-name=f5-spk-cwc
```

**6. License** — generate the [local YAML](../03-bnk/12a-licensing.md). Keep it out of Git and `rendered/`. Continue when `STATE` is `Active`.

```bash
kubectl --context "$LAB_KUBE_CONTEXT" -n f5-bnk create -f f5-cne-cluster-license.yaml &&
kubectl --context "$LAB_KUBE_CONTEXT" -n f5-bnk get license.k8s.f5net.com f5-cne-cluster-license --watch
```

**7. GatewayClass**

```bash
kubectl wait --for=condition=Established crd/gatewayclasses.gateway.networking.k8s.io --timeout=300s &&
kubectl apply -f "$apps/05-gatewayclass.yaml" &&
argocd app sync bnk-243-gatewayclass &&
kubectl wait --for=condition=Accepted gatewayclass/f5-gateway-class --timeout=300s
```

## Reference and troubleshooting

This workflow is for a fresh BNK install on the existing lab cluster. One `kubectl apply` starts Argo CD autosync for the `f5-bnk` namespace and cert-manager in its own `cert-manager` namespace. FLO, the CNE core and `lab-bnk-gw` all use `f5-bnk`. This is the [lab layout](../03-bnk/02-namespaces.md): F5's clean-install example uses separate core and instance namespaces, and co-location is unverified for 2.4.3. The workflow does not adopt an existing Helm release or migrate an existing BNK install.

The namespace Application owns the `f5-bnk` Namespace; the cert-manager Application installs the cert-manager chart and its CRDs. These are the only Applications with **automated sync, with self-heal and without prune**. Foundation (Multus attachments and OpenTelemetry Certificates), FLO, CNE instance and GatewayClass remain on **manual sync without prune**. FLO owns the CNE core and instance workloads it creates, and cert-manager writes the resulting TLS Secrets. An Argo sync can finish before FLO has reconciled a custom resource or the APIs it installs are ready.

## Prepare the cluster and Argo CD

- Complete the [2.4.3 platform and sizing checks](../01-requirements/README.md). Use Kubernetes 1.35 for Host, Calico as the primary CNI, Multus with its `NetworkAttachmentDefinition` CRD, and the macvlan plugin. Configure the OS and host networking outside Argo: verify the two parent interfaces, VLANs and MTU on every eligible TMM node. Whole-cluster mode uses a DaemonSet. Have a working RWX storage class (for example, the lab's [NFS provisioner](../01-requirements/04-nfs-storageClass.md)).
- Have Argo CD installed and managing this cluster (`in-cluster`). Use an Argo CD version that supports Helm OCI sources and `helm.valuesObject`; check its bundled Helm against the selected charts and F5's Helm recommendation. Before bootstrap, configure the dedicated AppProject (example: `bnk-lab`) to allow your Git URL and `quay.io/jetstack/charts`, the `in-cluster` destinations `f5-bnk` and `cert-manager`, and the cluster-scoped resources the apps create: core `Namespace`, `apiextensions.k8s.io/CustomResourceDefinition`, `rbac.authorization.k8s.io/ClusterRole` and `ClusterRoleBinding`, and `admissionregistration.k8s.io/MutatingWebhookConfiguration` and `ValidatingWebhookConfiguration`. The controller needs matching Kubernetes permissions. Before the later manual phases, also allow `repo.f5.com/charts`, the cluster-scoped kinds in the reviewed FLO chart, and `gateway.networking.k8s.io/GatewayClass`.
- Register the Git repository. Register `quay.io/jetstack/charts` as a public `type: helm` repository with OCI enabled (`enableOCI: "true"`); leave the `oci://` prefix out of the Argo repository URL. Repo-server needs access to Git and Quay, and nodes need access to the chart's images on Quay.
- Check ownership before applying the bootstrap. Reuse a compatible [existing cert-manager installation](../03-bnk/05-cert-manager.md), including its CRDs, rather than installing a second copy. If cert-manager or the `f5-bnk` Namespace is already managed elsewhere, omit its Application from a local copy of `bootstrap.yaml` and leave it with its current owner. The two bootstrap apps reject resources tracked by another Argo Application; that check does not detect every Helm or other external owner.
- If Gateway API CRDs already exist, check for the required **v1.4.1 experimental or later** bundle before deploying the instance; FLO leaves existing Gateway API CRDs in place. If absent, let FLO install them and verify discovery before syncing GatewayClass.

Verify the context before running any of the following commands. Point `kubectl` and `cmctl` at the lab context and use the Argo CLI connected to the intended Argo CD installation.

```bash
kubectl config current-context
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
4. Review and publish the generated resource directories at `2.4.3/04-argocd/rendered/` in the Git revision Argo will read. Use a protected deployment branch, or publish the resource directories first and point the rendered Applications at that resource commit. In particular, Argo must be able to read `00-namespace/` before bootstrap. Apply the Application files from the local render. `--output` can render to a different fresh local directory for review, but does not change the Git paths. The renderer refuses to overwrite an existing bundle; use a fresh directory for a re-render and only replace the reviewed bundle after success.

| Generated path (under `rendered/`) | Role |
| --- | --- |
| `bootstrap.yaml` | Two autosync Applications: `bnk-243-namespace` and `cert-manager` |
| `00-namespace/namespace.yaml` | The `f5-bnk` Namespace, synced by `bnk-243-namespace` |
| `applications/01-foundation.yaml` → `01-foundation/` | Two macvlan attachments and two OpenTelemetry Certificates |
| `applications/02-flo.yaml` | FLO Helm OCI source with lab overrides inline; no chart archive in Git |
| `applications/03-cne-instance.yaml` → `03-cne-instance/` | Whole-cluster BNK Host instance with Gateway API enabled |
| `applications/05-gatewayclass.yaml` → `05-gatewayclass/` | Cluster-scoped GatewayClass |

Keep the original FAR key, registry configuration, pull-secret payloads, CWC private keys, license JWT and disconnected activation files outside Git and outside `rendered/`. The generated BNK resources contain Secret **names** only. The guide does not ship a pre-generated bundle.

## 0. Bootstrap the namespace and cert-manager

From the repository root, after rendering and publishing the Git sources:

```bash
kubectl apply -f 2.4.3/04-argocd/rendered/bootstrap.yaml
```

The two Applications reconcile independently. The namespace app only syncs `f5-bnk`. The cert-manager app creates its `cert-manager` namespace if missing (`CreateNamespace=true`) and installs the public chart at `v1.22.0` with `crds.enabled=true`. It uses server-side apply for the CRDs and keeps leader-election resources in `cert-manager`. No issuer, Certificate or other BNK Application is applied by this command.

The apply submits the Applications. Wait for reconciliation and check the cert-manager admission path **before creating any issuer or Certificate**, including the lab's signing Certificate. This workflow uses `cmctl` in place of the chart's Helm post-install check, so the operator verifies that a server-side dry-run Certificate can reach the webhook. Skip the Argo wait for any Application you omitted because it is already managed elsewhere.

```bash
argocd app wait bnk-243-namespace --sync --health --timeout 300
argocd app wait cert-manager --sync --health --timeout 300
kubectl wait --for=jsonpath='{.status.phase}'=Active namespace/f5-bnk namespace/cert-manager --timeout=300s
kubectl wait --for=condition=Established crd/certificates.cert-manager.io \
  crd/certificaterequests.cert-manager.io crd/clusterissuers.cert-manager.io --timeout=300s
cmctl check api --wait=5m
```

Once the checks pass, follow the [lab CA procedure](../03-bnk/06-certificate-autority.md) to create `bnk-intermediate-ca` if needed. Foundation requires that ClusterIssuer to be `Ready`.

## Sync one phase at a time

Run the next phase only after the checks in the current phase pass. If a CRD check returns `NotFound` while FLO is still reconciling, retry the check and confirm the API is served before continuing. In the Argo CD UI, inspect each app's diff and sync the whole app with **Prune** unselected. The CLI equivalents below assume the repository root:

```bash
apps=2.4.3/04-argocd/rendered/applications
```

### 1. Foundation

Confirm no other tool or Argo Application owns the two attachments and two Certificates. Recheck the cert-manager API and wait for the issuer and Multus CRD before syncing foundation.

```bash
cmctl check api --wait=5m &&
kubectl wait --for=condition=Ready clusterissuer/bnk-intermediate-ca --timeout=120s &&
kubectl wait --for=condition=Established crd/network-attachment-definitions.k8s.cni.cncf.io --timeout=120s &&
kubectl apply -f "$apps/01-foundation.yaml" &&
argocd app sync bnk-243-foundation &&
kubectl -n f5-bnk get network-attachment-definitions external-net internal-net &&
kubectl -n f5-bnk wait --for=condition=Ready certificate/external-otelsvr \
  certificate/external-f5ingotelsvr --timeout=300s
```

### 2. FLO and CWC TLS prerequisites

Register `repo.f5.com/charts` separately as `type: helm` with OCI enabled and TLS verification on. Configure repository access and provision the independent `far-pull-secret` in `f5-bnk` using the [FAR procedure](../03-bnk/07-far.md) and approved secret tooling. Ensure repo-server, nodes and FLO can reach their respective FAR endpoints. Review the chart's resource owners and confirm it does not redeclare the Namespace or cert-manager resources already managed by bootstrap.

```bash
kubectl -n f5-bnk get secret far-pull-secret -o name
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

Obtain the MyF5 license JWT separately from FAR credentials. For connected licensing, the CWC needs HTTPS egress to F5's licensing service. Generate `f5-cne-cluster-license.yaml` locally using the [license manifest](../03-bnk/12a-licensing.md#apply-the-connected-license). Never copy it to `rendered/` or commit it: the JWT is in `spec.jwt`. For **first-time creation**, use the verified lab context and CWC namespace. Restrict read access to the `License` resource and avoid logging or exporting it.

```bash
kubectl --context "${LAB_KUBE_CONTEXT:?Set the verified lab context}" -n f5-bnk create -f f5-cne-cluster-license.yaml
kubectl --context "$LAB_KUBE_CONTEXT" -n f5-bnk get license.k8s.f5net.com f5-cne-cluster-license
```

Wait for `STATE` to be `Active` before moving on. If the CR already exists, check its state and use F5's lifecycle procedure for any update. For disconnected mode, set `operationMode: disconnected` in the manifest and complete [F5's manual activation workflow](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/license-your-cluster-flo.html#disconnected-mode-only-license-your-cluster-manually) with `f5-bnk` and the actual CWC service DNS name. The License resource is outside Argo CD.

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
- [F5's cert-manager procedure](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/prepare-your-computer-and-cluster/install-and-configure-open-source-cert-manager.html#install-open-source-cert-manager) says to select the “latest version of cert-manager that’s compatible” and specifies `oci://quay.io/jetstack/charts/cert-manager` with `crds.enabled=true`. The [upstream Helm guide](https://cert-manager.io/docs/installation/helm/#installing-from-the-oci-registry) uses `v1.22.0`, and the [upstream release matrix](https://cert-manager.io/docs/releases/#currently-supported-releases) includes Kubernetes 1.35 in the supported and tested ranges for 1.22.
- The [upstream webhook readiness check](https://cert-manager.io/docs/installation/kubectl/#2-optional-wait-for-cert-manager-webhook-to-be-ready) says “cmctl performs a dry-run certificate creation check against the Kubernetes cluster.”
- [F5 release manifest](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/prepare-to-install/download-the-release-manifest-and-create-its-companion-script.html) describes it as the release bill of materials and shows chart lookup by release version and chart name. [F5 Host instance installation](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/install-a-cne-instance-using-flo.html#install-the-cne-instance-workloads) says FLO “automatically installs the CNE-core workloads and custom resource definitions (CRDs) if they don’t already exist.” This is why a later manual phase checks CWC and API discovery. [F5 licensing](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/license-your-cluster-flo.html) defines `spec.jwt`, CWC placement and the `Active` success state.
- Run the offline renderer checks with `python3 -B 2.4.3/04-argocd/test_render.py`. They use synthetic release data and check the bootstrap scope, source pins, generated resource paths and the manual sync boundary. The real FAR chart, Argo sync on the target cluster, webhook readiness and co-location remain unverified.
