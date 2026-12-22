# 05 — Argo CD project and repositories

Limit the AppProject to the listed sources and namespaces on Argo CD's local Kubernetes cluster. Check the explicit GroupKinds against the reviewed FLO preview; restrict edits to authorized operators.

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
k -n "$ARGO_NS" create -f "$work/appproject.yaml"
k -n "$ARGO_NS" get appprojects.argoproj.io "$ARGO_PROJECT"
```

Check Kubernetes permissions as the actual Argo application controller service account (requires impersonation rights).

```bash
controller="system:serviceaccount:${ARGO_NS}:argocd-application-controller"
k auth can-i create namespaces --as "$controller"
k auth can-i patch customresourcedefinitions.apiextensions.k8s.io --as "$controller"
k auth can-i create clusterrolebindings.rbac.authorization.k8s.io --as "$controller"
k auth can-i create deployments.apps -n f5-bnk --as "$controller"
k auth can-i create deployments.apps -n cert-manager --as "$controller"
```

Reuse repository Secrets already available to this project for the exact source URLs. List Secret names and types without dumping their data:

```bash
k -n "$ARGO_NS" get secrets -l 'argocd.argoproj.io/secret-type in (repository,repo-creds)' --show-labels
create_repo_secret() {
  k -n "$ARGO_NS" create secret generic "$@" --from-literal=project="$ARGO_PROJECT" --dry-run=client -o yaml |
    k label --local -f - argocd.argoproj.io/secret-type=repository -o yaml |
    k -n "$ARGO_NS" create -f -
}
```

For public Git or an existing matching credential template, no Git credential Secret is needed. For private HTTPS Git without usable credentials, create the Secret below using read-only credentials. If the Git server uses a private CA, have the Argo CD owner add its PEM certificate under the Git hostname in `argocd-tls-certs-cm` before bootstrap.

```bash
(
  umask 077
  git_creds=$(mktemp -d "$work/git-creds.XXXXXXXX")
  trap 'rm -r -- "$git_creds"' EXIT
  IFS= read -r -s -p 'Read-only Git HTTPS username (hidden): ' git_user </dev/tty
  printf '\n'
  IFS= read -r -s -p 'Read-only Git HTTPS token (hidden): ' git_token </dev/tty
  printf '\n'
  : "${git_user:?}" "${git_token:?}"
  printf '%s' "$git_user" > "$git_creds/username"
  printf '%s' "$git_token" > "$git_creds/password"
  unset git_user git_token
  create_repo_secret bnk-243-git --from-literal=type=git --from-literal=url="$GIT_URL" \
    --from-file="username=$git_creds/username" --from-file="password=$git_creds/password"
)
```

Register each missing Helm OCI source, omitting `oci://`. Quay does not need credentials; FAR uses the key from step 04. Secret manifests flow directly to the Kubernetes API; only the private working directory holds temporary credential files.

```bash
create_repo_secret bnk-243-jetstack-oci --from-literal=type=helm \
  --from-literal=name=bnk-243-jetstack --from-literal=url=quay.io/jetstack/charts --from-literal=enableOCI=true
```

```bash
(
  umask 077
  far_password=$(mktemp "$work/far-password.XXXXXXXX")
  trap 'rm -f -- "$far_password"' EXIT
  printf '%s' "$(<"$work/cne_pull_64.json")" > "$far_password"
  create_repo_secret bnk-243-far-helm \
    --from-literal=type=helm --from-literal=name=bnk-243-far --from-literal=enableOCI=true \
    --from-literal=url=repo.f5.com/charts --from-literal=username=_json_key_base64 \
    --from-file="password=$far_password"
)
```

Secret existence only confirms registration. Successful Application reconciliation in steps 07–09 checks Argo CD's actual access to Git, Quay and FAR as each source is first used.
