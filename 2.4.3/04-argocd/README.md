# Install BNK 2.4.3 (Host) with Argo CD

Start with self-managed **Kubernetes 1.35** and a working Argo CD installation managing that cluster as `in-cluster`. This lab puts FLO, the CNE core and `lab-bnk-gw` in `f5-bnk`. F5's clean-install example uses separate namespaces; [co-location has not been validated on 2.4.3](../03-bnk/02-namespaces.md). Use this for a clean lab, with connected licensing and whole-cluster TMM. The endpoint is ready workloads, an `Active` license and an `Accepted` GatewayClass.

## 1. Set inputs and check the cluster

From the checkout root, start a dedicated Bash 4+ session on the Linux admin workstation. Run one block at a time in that session. The shell exits on errors; resolve the failure before resuming and retain the printed working directory. Use `kubectl` 1.35, the Argo CD CLI, Helm (F5 recommends **4.3**), `cmctl`, Python 3 with PyYAML, Git, `tar`, `make`, `openssl` and `base64`. Use lab admin access for platform resources and Argo project setup. If needed, install PyYAML in a venv outside the checkout and activate it before proceeding.

```bash
bash --noprofile --norc
```

```bash
set +x
set -euo pipefail
for cmd in kubectl argocd helm cmctl python3 git tar make openssl base64 curl; do command -v "$cmd"; done
python3 -c 'import yaml'
guide=2.4.3/04-argocd
bundle="$guide/rendered"
apps="$bundle/applications"
work=$(mktemp -d /tmp/bnk-243.XXXXXXXX)
chmod 700 "$work"
printf 'Private working directory: %s\n' "$work"

kubectl config get-contexts
{
  read -r -p 'Kubernetes lab context: ' LAB_KUBE_CONTEXT
  read -r -p 'Argo CD server (host[:port], TLS): ' ARGO_SERVER
  read -r -p 'Kubernetes cluster DNS suffix (e.g. cluster.local): ' CLUSTER_DOMAIN
  read -r -p 'Absolute path to MyF5 f5-far-auth-key.tgz (outside checkout): ' FAR_ARCHIVE
  read -r -p 'Approved test image (BusyBox-compatible, with sh, ip and nslookup): ' TEST_IMAGE
}
: "${LAB_KUBE_CONTEXT:?}" "${ARGO_SERVER:?}" "${CLUSTER_DOMAIN:?}" "${TEST_IMAGE:?}"
[[ "$FAR_ARCHIVE" == /* && -s "$FAR_ARCHIVE" ]]

k() { kubectl --context "$LAB_KUBE_CONTEXT" "$@"; }
a() { argocd --argocd-context bnk-243-lab "$@"; }
```

For SSO add `--sso` to login; add `--grpc-web` if the Argo ingress requires it.

```bash
argocd login "$ARGO_SERVER" --name bnk-243-lab
a version
a cluster list
helm version
k config view --minify -o jsonpath='{.clusters[0].cluster.server}{"\n"}'
KUBE_VERSION=$(k version -o json | python3 -c 'import json,sys; print(json.load(sys.stdin)["serverVersion"]["gitVersion"])')
[[ "$KUBE_VERSION" == v1.35.* ]]
k get nodes -o wide
k get ds -A
k get storageclass
```

Confirm the Argo server is the installation on the selected cluster and `in-cluster` is enabled. Confirm Linux x86-64 worker capacity for `Large`, dSSM, and two TMM NICs per eligible node using the [platform and sizing requirements](../01-requirements/README.md#platform-and-tools). Check that admission policy permits the reviewed FLO and BNK workloads in `f5-bnk`. Verify outbound access from repo-server to Git, Quay and FAR, node/FLO access to their images/artifacts, and HTTPS from CWC to F5 licensing. Obtain the [MyF5 FAR archive](../03-bnk/07-far.md#f5-artifact-registry) and the separate MyF5 license JWT. Keep both outside the checkout.

Use cluster configuration as the source of the pod/service CIDRs and cluster DNS suffix. For a kubeadm + Calico lab, inspect these before editing the inputs (use your platform's equivalents elsewhere):

```bash
k -n kube-system get cm kubeadm-config -o jsonpath='{.data.ClusterConfiguration}{"\n"}'
k get ippools.crd.projectcalico.org -o custom-columns=NAME:.metadata.name,CIDR:.spec.cidr
cp "$guide/lab.example.json" "$work/lab.json"
"${EDITOR:-vi}" "$work/lab.json"
```

Set the credential-free HTTPS Git URL (with `.git` if the host requires it), a protected **branch** for this walkthrough, actual pod/service CIDRs, and the selected RWX class, case-sensitive NIC names and TMM MTU. Set the installed Argo namespace and a new dedicated project. The renderer accepts one pod and one service CIDR; this walkthrough uses that layout.

```bash
PYTHONPATH="$guide" python3 -B -c 'from pathlib import Path; from render import read_config; import sys; read_config(Path(sys.argv[1]))' "$work/lab.json"
cfg() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$work/lab.json" "$1"; }
GIT_URL=$(cfg git_repo_url)
GIT_BRANCH=$(cfg git_revision)
git check-ref-format --branch "$GIT_BRANCH"
ARGO_NS=$(cfg argocd_namespace)
ARGO_PROJECT=$(cfg argocd_project)
STORAGE_CLASS=$(cfg storage_class)
EXT_IF=$(cfg external_interface)
INT_IF=$(cfg internal_interface)
TMM_MTU=$(cfg tmm_mtu)

k -n "$ARGO_NS" get deploy,sts,pods
k -n "$ARGO_NS" get applications.argoproj.io,appprojects.argoproj.io
k -n "$ARGO_NS" get secret -l 'argocd.argoproj.io/secret-type=repository' -o name
k get ns f5-bnk cert-manager --ignore-not-found
k get crd certificates.cert-manager.io cneinstances.k8s.f5.com licenses.k8s.f5net.com \
  gatewayclasses.gateway.networking.k8s.io --ignore-not-found
k get crd -o 'custom-columns=NAME:.metadata.name,BUNDLE:.metadata.annotations.gateway\.networking\.k8s\.io/bundle-version,CHANNEL:.metadata.annotations.gateway\.networking\.k8s\.io/channel' |
  awk 'NR == 1 || $1 ~ /\.gateway\.networking\.k8s\.io$/'
helm list --kube-context "$LAB_KUBE_CONTEXT" -A
```

Resolve any existing BNK install, Application name conflicts or ownership before continuing. If cert-manager already exists, identify its owner, verify compatibility and reuse it in step 6. If Gateway API is already installed, check **all** relevant CRDs' `gateway.networking.k8s.io/bundle-version` and `channel` annotations against their owner's release; use **v1.4.1 experimental or later**. FLO leaves existing Gateway API CRDs in place. If absent, let FLO install them. See the [2.4.3 prerequisites](../01-requirements/README.md#platform-and-tools).

## 2. Prepare worker networking, Multus and RWX storage

Run the [platform commands](platform.md) in the same session, then return here. Use the existing primary CNI (Calico in this lab), a verified `macvlan` delegate, and an RWX class that passes the two-node mount test.

## 3. Download the exact F5 release and render

Get the **exact BNK 2.4.3 release-manifest tag** from authenticated FAR or F5 release artifact information. The [F5 manifest procedure](../03-bnk/08-Manifest.md) does not establish the exact tag from the public 2.4.3 pages. Stop if you cannot confirm it. Compare the digest printed by Helm against F5's digest if supplied. The FLO chart tag is separate.

```bash
read -r -p 'Verified BNK 2.4.3 manifest tag: ' F5_MANIFEST_VERSION
```

```bash
[[ "$F5_MANIFEST_VERSION" =~ ^2\.4\.3([-+][0-9A-Za-z.+-]+)?$ ]]
export HELM_REGISTRY_CONFIG="$work/helm-registry.json"
(
  umask 077
  cd "$work"
  tar -xzf "$FAR_ARCHIVE"
  test -s cne_pull_64.json
  helm registry login --username _json_key_base64 --password-stdin repo.f5.com < cne_pull_64.json
  helm pull oci://repo.f5.com/release/f5-bigip-k8s-manifest --version "$F5_MANIFEST_VERSION"
  tar -tzf "f5-bigip-k8s-manifest-${F5_MANIFEST_VERSION}.tgz"
  tar -xzf "f5-bigip-k8s-manifest-${F5_MANIFEST_VERSION}.tgz"
)
F5_MANIFEST_YAML="$work/f5-bigip-k8s-manifest-${F5_MANIFEST_VERSION}/bigip-k8s-manifest-${F5_MANIFEST_VERSION}.yaml"
# If the listing shows a different directory, set F5_MANIFEST_YAML to that exact extracted file.
test -s "$F5_MANIFEST_YAML"
python3 "$guide/render.py" --config "$work/lab.json" \
  --manifest-version "$F5_MANIFEST_VERSION" --manifest "$F5_MANIFEST_YAML"
cat "$bundle/release-lock.json"
chart_version() { python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]])' "$bundle/release-lock.json" "$1"; }
FLO_VERSION=$(chart_version charts/f5-lifecycle-operator)
CERT_GEN_VERSION=$(chart_version utils/f5-cert-gen)
```

The [renderer](render.py) requires exactly one matching `releases[]` entry and one version per required chart. The lock records the selected versions and YAML SHA-256; this identifies the input and does not authenticate it. A rerender requires a new output directory or moving the previous bundle aside; `--output` changes the local location only.

Review the exact [FLO chart](../03-bnk/11-flo.md#flo-values) with the lab overrides before granting access. Check `Generic`, `sharedComponentNamespace`, the issuer, the pull-secret name, cluster-scoped resources, any explicit namespaces and hooks. The Argo repo-server must support Helm OCI and `helm.valuesObject`; check its Helm version (replace the Deployment name if your install names it differently).

```bash
k -n "$ARGO_NS" exec deploy/argocd-repo-server -- helm version
helm show values oci://repo.f5.com/charts/f5-lifecycle-operator \
  --version "$FLO_VERSION" > "$work/flo-upstream-values.yaml"
helm template f5-lifecycle-operator oci://repo.f5.com/charts/f5-lifecycle-operator \
  --version "$FLO_VERSION" --namespace f5-bnk --kube-version "${KUBE_VERSION#v}" \
  --include-crds -f "$guide/templates/flo-values.yaml" > "$work/flo-preview.yaml"
"${EDITOR:-vi}" "$work/flo-upstream-values.yaml" "$work/flo-preview.yaml"
```

## 4. Create the scoped Argo project and register its sources

This [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) permits three source URLs, two `in-cluster` namespaces, and explicit cluster-scoped GroupKinds. Adjust the list for the reviewed FLO chart before creating the project; don't grant wildcards. Use regular Argo access controls to restrict who can change this project or sync its apps.

```bash
cat > "$work/appproject.yaml" <<EOF
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: ${ARGO_PROJECT}
  namespace: ${ARGO_NS}
spec:
  sourceRepos:
  - '${GIT_URL}'
  - quay.io/jetstack/charts
  - repo.f5.com/charts
  destinations:
  - server: https://kubernetes.default.svc
    namespace: f5-bnk
  - server: https://kubernetes.default.svc
    namespace: cert-manager
  clusterResourceWhitelist:
  - {group: '', kind: Namespace}
  - {group: apiextensions.k8s.io, kind: CustomResourceDefinition}
  - {group: rbac.authorization.k8s.io, kind: ClusterRole}
  - {group: rbac.authorization.k8s.io, kind: ClusterRoleBinding}
  - {group: admissionregistration.k8s.io, kind: MutatingWebhookConfiguration}
  - {group: admissionregistration.k8s.io, kind: ValidatingWebhookConfiguration}
  - {group: gateway.networking.k8s.io, kind: GatewayClass}
  namespaceResourceBlacklist:
  - {group: k8s.f5net.com, kind: License}
EOF
"${EDITOR:-vi}" "$work/appproject.yaml"
k create -f "$work/appproject.yaml"
a proj get "$ARGO_PROJECT"
```

The AppProject is an Argo policy. The application controller separately needs Kubernetes permissions for the approved objects (including RBAC creation/binding and cert-manager server-side apply). Have the Argo admin verify them using the actual controller service account; the following are examples for the default name and require impersonation rights:

```bash
controller="system:serviceaccount:${ARGO_NS}:argocd-application-controller"
k auth can-i create namespaces --as "$controller"
k auth can-i patch customresourcedefinitions.apiextensions.k8s.io --as "$controller"
k auth can-i create clusterrolebindings.rbac.authorization.k8s.io --as "$controller"
k auth can-i create deployments.apps -n f5-bnk --as "$controller"
k auth can-i create deployments.apps -n cert-manager --as "$controller"
```

Register Git and both Helm OCI sources. Reuse an already registered exact URL if accessible to this project. For private Git without an existing read-only credential, connect it in **Argo CD → Settings → Repositories → Connect Repo → VIA HTTPS**, choose `git`, enter `$GIT_URL`, select `$ARGO_PROJECT`, and supply your Git provider's read-only credentials. Keep TLS verification on. Run the Git CLI line for public Git or when a matching credential template already exists.

```bash
a repo add "$GIT_URL" --type git --project "$ARGO_PROJECT"
```

```bash
a repo add quay.io/jetstack/charts --type helm --enable-oci --name jetstack-oci --project "$ARGO_PROJECT"

# Repository credential for repo-server, distinct from the pod image pull Secret in step 7.
(
  umask 077
  printf '%s' "$(<"$work/cne_pull_64.json")" > "$work/far-password"
  k -n "$ARGO_NS" create secret generic bnk-243-far-helm \
    --from-literal=type=helm --from-literal=name=bnk-243-far --from-literal=enableOCI=true \
    --from-literal=url=repo.f5.com/charts --from-literal=project="$ARGO_PROJECT" \
    --from-literal=username=_json_key_base64 --from-file="password=$work/far-password" \
    --dry-run=client -o yaml |
    k label --local -f - argocd.argoproj.io/secret-type=repository -o yaml |
    k create -f -
  rm "$work/far-password"
)
a repo list
```

Argo Helm OCI repository URLs omit the `oci://` prefix; see [Argo repository configuration](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/#helm). If Git uses a private CA, load the CA into Argo's TLS certificates as described there.

## 5. Publish the four resource directories and verify Git visibility

Review the following generated directories and publish **just these directories**, at these exact paths, through your Git workflow to `$GIT_BRANCH` in `$GIT_URL`. Keep the local `bootstrap.yaml`, `applications/` and `release-lock.json` for the following steps. Use a trusted deployment branch; Argo reads that branch on each reconciliation. Do not publish credentials, the working directory, CWC keys or any License YAML.

```bash
printf '%s\n' "$bundle"/{00-namespace,01-foundation,03-cne-instance,05-gatewayclass}
# After publication, check a fresh copy of the exact source Argo will read.
git clone --depth 1 --single-branch --branch "$GIT_BRANCH" "$GIT_URL" "$work/git-visible"
git -C "$work/git-visible" rev-parse HEAD
for phase in 00-namespace 01-foundation 03-cne-instance 05-gatewayclass; do
  diff -ru "$bundle/$phase" "$work/git-visible/$bundle/$phase"
done
```

The clone checks remote content with your Git credentials. The Argo wait in step 6 verifies repo-server reads it using its own access.

## 6. Bootstrap `f5-bnk` and cert-manager with one apply

On a clean cluster, use `bootstrap.yaml` as rendered. If a compatible cert-manager installation or an empty `f5-bnk` namespace already has an owner, leave it there. Set the corresponding `INSTALL_*` value to `0` below; only the remaining Application is applied. For a reused cert-manager, set `CERT_RESOURCE_NS` to the controller's actual cluster-resource namespace, where ClusterIssuer Secrets are looked up.

```bash
INSTALL_BNK_NAMESPACE=1
INSTALL_CERT_MANAGER=1
CERT_RESOURCE_NS=cert-manager
bootstrap="$bundle/bootstrap.yaml"
if [[ $INSTALL_BNK_NAMESPACE == 0 || $INSTALL_CERT_MANAGER == 0 ]]; then
  bootstrap="$work/bootstrap-local.yaml"
  python3 - "$bundle/bootstrap.yaml" "$INSTALL_BNK_NAMESPACE" "$INSTALL_CERT_MANAGER" > "$bootstrap" <<'PY'
import sys, yaml
with open(sys.argv[1]) as stream:
    apps = list(yaml.safe_load_all(stream))
flags = dict(zip(('bnk-243-namespace', 'cert-manager'), sys.argv[2:]))
yaml.safe_dump_all([app for app in apps if flags[app['metadata']['name']] == '1'], sys.stdout)
PY
fi
if [[ -s "$bootstrap" ]]; then k apply -f "$bootstrap"; fi
if [[ $INSTALL_BNK_NAMESPACE == 1 ]]; then a app wait bnk-243-namespace --sync --health --timeout 300; fi
if [[ $INSTALL_CERT_MANAGER == 1 ]]; then a app wait cert-manager --sync --health --timeout 300; fi
k wait --for=jsonpath='{.status.phase}'=Active namespace/f5-bnk "namespace/$CERT_RESOURCE_NS" --timeout=300s
k wait --for=condition=Established crd/certificates.cert-manager.io \
  crd/certificaterequests.cert-manager.io crd/clusterissuers.cert-manager.io --timeout=300s
cmctl --context "$LAB_KUBE_CONTEXT" --namespace f5-bnk check api --wait=5m
```

These are the only autosync apps (self-heal on, prune off). The pinned cert-manager `v1.22.0` chart owns its CRDs; `cmctl` checks webhook admission instead of the chart's Helm post-install check. See [F5 cert-manager setup](../03-bnk/05-cert-manager.md) and the [upstream release matrix](https://cert-manager.io/docs/releases/#currently-supported-releases). If an Argo wait times out, start with `a app get <app> --hard-refresh` and inspect conditions before continuing.

## 7. Create the lab CA, sync foundation, and create the FAR Secret

Apply the [lab CA](../03-bnk/06-certificate-autority.md), using the same ClusterIssuer name as the BNK templates. Skip this first block if reusing an existing, approved issuer of that name.

```bash
k apply -f - <<EOF
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: bnk-root-ca
spec:
  selfSigned: {}
---
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
  name: bnk-intermediate-ca
  namespace: ${CERT_RESOURCE_NS}
spec:
  isCA: true
  commonName: bnk-intermediate-ca
  secretName: bnk-intermediate-ca
  issuerRef: {name: bnk-root-ca, kind: ClusterIssuer, group: cert-manager.io}
  privateKey: {rotationPolicy: Always}
---
apiVersion: cert-manager.io/v1
kind: ClusterIssuer
metadata:
  name: bnk-intermediate-ca
spec:
  ca: {secretName: bnk-intermediate-ca}
EOF
k wait --for=condition=Ready clusterissuer/bnk-root-ca --timeout=120s
k -n "$CERT_RESOURCE_NS" wait --for=condition=Ready certificate/bnk-intermediate-ca --timeout=300s
```

```bash
k wait --for=condition=Ready clusterissuer/bnk-intermediate-ca --timeout=120s
k wait --for=condition=Established crd/network-attachment-definitions.k8s.cni.cncf.io --timeout=120s
k apply -f "$apps/01-foundation.yaml"
a app sync bnk-243-foundation
k -n f5-bnk get network-attachment-definitions external-net internal-net
k -n f5-bnk wait --for=condition=Ready certificate/external-otelsvr \
  certificate/external-f5ingotelsvr --timeout=300s
```

Run the [secondary-network smoke test](platform.md#verify-both-secondary-attachments-after-step-7) before FLO. For the FAR image pull Secret, construct the same Docker auth payload as [F5's pull-secret procedure](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/prepare-to-install/create-a-pull-secret-manifest-for-f5-artifact-registry.html#create-a-manifest-for-the-f5-artifact-registry-pull-secret) without putting the credential in command arguments or Git:

```bash
(
  umask 077
  auth=$(printf '%s' "_json_key_base64:$(<"$work/cne_pull_64.json")" | base64 | tr -d '\n')
  printf '{"auths":{"repo.f5.com":{"auth":"%s"}}}\n' "$auth" > "$work/far-dockerconfig.json"
  k -n f5-bnk create secret generic far-pull-secret --type=kubernetes.io/dockerconfigjson \
    --from-file=.dockerconfigjson="$work/far-dockerconfig.json"
  rm "$work/far-dockerconfig.json"
)
k -n f5-bnk get secret far-pull-secret -o name
```

## 8. Sync FLO and create the CWC TLS Secrets

Review Argo's generated manifests before the first FLO sync: check for unapproved namespaces or cluster-scoped kinds, overlap with bootstrap owners, and Helm hook behavior ([Argo Helm lifecycle](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/)). The remaining apps use manual sync; leave prune off.

```bash
k apply -f "$apps/02-flo.yaml"
a app get f5-lifecycle-operator --hard-refresh
a app manifests f5-lifecycle-operator > "$work/flo-argo-preview.yaml"
test -s "$work/flo-argo-preview.yaml"
"${EDITOR:-vi}" "$work/flo-argo-preview.yaml"
a app sync f5-lifecycle-operator
k -n f5-bnk rollout status deployment/f5-lifecycle-operator --timeout=300s
```

If the chart uses a different Deployment name, use the one in the preview. Wait for FLO to create the CRD and for the API to be served.

```bash
k wait --for=create crd/cneinstances.k8s.f5.com --timeout=300s
k wait --for=condition=Established crd/cneinstances.k8s.f5.com --timeout=300s
k api-resources --api-group=k8s.f5.com
k explain cneinstance --api-version=k8s.f5.com/v1
```

Use the [F5 cert generator](../03-bnk/10-cwc-certificates.md#download-the-certificate-generator-from-f5-artifact-registry) version from the lock. The service DNS name must match the lab cluster domain.

```bash
(
  umask 077
  mkdir "$work/cwc"
  cd "$work/cwc"
  helm pull oci://repo.f5.com/utils/f5-cert-gen --version "$CERT_GEN_VERSION"
  tar -xzf "f5-cert-gen-${CERT_GEN_VERSION}.tgz"
  sh cert-gen/gen_cert.sh -s=api-server -a="f5-spk-cwc.f5-bnk.svc.${CLUSTER_DOMAIN}" -n=1
  k -n f5-bnk create -f cwc-license-certs.yaml -f cwc-license-client-certs.yaml
)
k -n f5-bnk get secret cwc-license-certs cwc-license-client-certs -o name
rm -r "$work/cwc"
```

## 9. Sync the CNE instance and wait for CWC and storage

```bash
k apply -f "$apps/03-cne-instance.yaml"
a app sync bnk-243-cne-instance
k -n f5-bnk get cneinstance lab-bnk-gw -o yaml
k -n f5-bnk get deploy,sts,ds,pods,pvc,jobs -o wide
k wait --for=create crd/licenses.k8s.f5net.com --timeout=600s
k wait --for=condition=Established crd/licenses.k8s.f5net.com --timeout=300s
k explain license --api-version=k8s.f5net.com/v1
k -n f5-bnk wait --for=create service/f5-spk-cwc --timeout=300s
k -n f5-bnk get endpointslices -l kubernetes.io/service-name=f5-spk-cwc \
  -o 'custom-columns=SLICE:.metadata.name,READY:.endpoints[*].conditions.ready'
```

Repeat the status checks while FLO reconciles. Before licensing, require the expected CNE-core and instance workloads for the selected features, all required PVCs `Bound`, the CRD installer Job `Complete` if present, and ready `f5-spk-cwc` pods with at least one `true` service endpoint. Compare with the [F5 workload checklist](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/install-a-cne-instance-using-flo.html#verify-the-installation). An Argo `Synced` CNEInstance only means the custom resource was applied. For stuck workloads, inspect namespace events and the FLO logs:

```bash
k -n f5-bnk get events --sort-by=.lastTimestamp
k -n f5-bnk logs deployment/f5-lifecycle-operator --since=15m
```

## 10. Create the connected License from local YAML

Create this once in the CWC namespace. Paste the MyF5 JWT at the hidden prompt. The private YAML contains `spec.jwt` and stays outside Argo and Git. `create` avoids a client-side apply annotation containing the JWT. Keep command tracing off and use the default table output for status.

```bash
(
  umask 077
  IFS= read -r -s -p 'MyF5 license JWT (input hidden): ' jwt </dev/tty
  printf '\n'
  cat > "$work/f5-cne-cluster-license.yaml" <<EOF
apiVersion: k8s.f5net.com/v1
kind: License
metadata:
  name: f5-cne-cluster-license
  namespace: f5-bnk
spec:
  operationMode: connected
  jwt: "${jwt}"
EOF
  unset jwt
  k -n f5-bnk create -f "$work/f5-cne-cluster-license.yaml"
  rm "$work/f5-cne-cluster-license.yaml"
)
```

```bash
k -n f5-bnk get license.k8s.f5net.com f5-cne-cluster-license
```

Repeat the last command until `STATE` shows `Active`. If a License already exists, check its status and follow [F5's license lifecycle procedure](../03-bnk/12a-licensing.md), rather than recreating it. Disconnected labs must use `operationMode: disconnected` and complete [F5 manual activation](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/license-your-cluster-flo.html#disconnected-mode-only-license-your-cluster-manually) with the actual CWC namespace and DNS name.

## 11. Sync GatewayClass and confirm readiness

Check the controller and TMM rollout objects shown in step 9. Require ready CNE controller pods and a ready TMM pod on each eligible node. Confirm the controller name matches [`f5.com/f5-bnk-f5-cne-controller`](templates/gatewayclass.yaml) and the class has no other owner.

```bash
k wait --for=create crd/gatewayclasses.gateway.networking.k8s.io --timeout=300s
k wait --for=condition=Established crd/gatewayclasses.gateway.networking.k8s.io --timeout=300s
k api-resources --api-group=gateway.networking.k8s.io
k get gatewayclass f5-gateway-class --ignore-not-found
```

If the class already exists, resolve ownership before syncing. For a new class:

```bash
k apply -f "$apps/05-gatewayclass.yaml"
a app sync bnk-243-gatewayclass
k wait --for=condition=Accepted gatewayclass/f5-gateway-class --timeout=300s
k get gatewayclass f5-gateway-class
k -n f5-bnk get deploy,sts,ds,pods,pvc
k -n f5-bnk get license.k8s.f5net.com f5-cne-cluster-license
a app list --project "$ARGO_PROJECT"
```

After success, remove the temporary working directory (includes the Helm registry login and extracted FAR key). Retain approved originals separately for lifecycle work.

```bash
[[ "$work" == /tmp/bnk-243.* && -d "$work" ]] && rm -r -- "$work"
unset HELM_REGISTRY_CONFIG
```

Next: [configure BNK networks and test Gateway traffic](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/configure/configure-bnk-network-and-traffic-using-gateway-api/deploy-app-test-traffic.html). An accepted GatewayClass is the installation hand-off; traffic needs VLANs, self IPs, a Gateway and routes.

Offline renderer checks: `python3 -B 2.4.3/04-argocd/test_render.py`. Synthetic release data verifies the bundle and sync boundaries; checking the exact FAR artifacts and the live lab remains part of this walkthrough.
