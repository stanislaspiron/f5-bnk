# 05 — Argo CD project and repositories

Limit the project to the listed sources and destinations. Check the explicit GroupKinds against the reviewed FLO preview; restrict project edits and syncs to authorized operators.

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

Check Kubernetes permissions as the actual Argo application controller service account (requires impersonation rights).

```bash
controller="system:serviceaccount:${ARGO_NS}:argocd-application-controller"
k auth can-i create namespaces --as "$controller"
k auth can-i patch customresourcedefinitions.apiextensions.k8s.io --as "$controller"
k auth can-i create clusterrolebindings.rbac.authorization.k8s.io --as "$controller"
k auth can-i create deployments.apps -n f5-bnk --as "$controller"
k auth can-i create deployments.apps -n cert-manager --as "$controller"
a repo list
```

Reuse exact URLs already available to this project. For private Git with no matching credential template, use **Argo CD → Settings → Repositories → Connect Repo → VIA HTTPS**, type `git`, URL `$GIT_URL`, project `$ARGO_PROJECT`, and read-only Git credentials. Import the Git server's private CA into Argo if needed. For public Git or an existing credential template, register Git with:

```bash
a repo add "$GIT_URL" --type git --project "$ARGO_PROJECT"
```

Register each missing Helm OCI source. These URLs omit `oci://`.

```bash
a repo add quay.io/jetstack/charts --type helm --enable-oci --name jetstack-oci --project "$ARGO_PROJECT"
```

```bash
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
```

Check repository connection status before continuing:

```bash
a repo list
```
