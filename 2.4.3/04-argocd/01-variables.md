# 01 — Variables and cluster checks

From the checkout root on a Linux workstation, use one Bash 4+ session for the guide. Use `kubectl` 1.35, Helm (F5 recommends 4.3) and the tools below. Keep the MyF5 `f5-far-auth-key.tgz` and separate license JWT outside the checkout. The lab puts FLO, CNE core and `lab-bnk-gw` in `f5-bnk`; this single-namespace layout has not been validated on 2.4.3.

```bash
bash --noprofile --norc
```

```bash
set +x
set -euo pipefail
for cmd in kubectl argocd helm cmctl python3 git tar make openssl base64 curl diff; do command -v "$cmd"; done
python3 -c 'import yaml'  # PyYAML is required; activate a venv outside the checkout if needed.
guide=2.4.3/04-argocd
bundle="$guide/rendered"
apps="$bundle/applications"
work=$(mktemp -d /tmp/bnk-243.XXXXXXXX)
chmod 700 "$work"
printf 'Private working directory: %s\n' "$work"
kubectl config get-contexts
```

```bash
{
  read -r -p 'Kubernetes lab context: ' LAB_KUBE_CONTEXT
  read -r -p 'Argo CD server (host[:port], TLS): ' ARGO_SERVER
  read -r -p 'Cluster DNS suffix (e.g. cluster.local): ' CLUSTER_DOMAIN
  read -r -p 'Approved BusyBox-compatible test image (sh, ip, nslookup): ' TEST_IMAGE
}
: "${LAB_KUBE_CONTEXT:?}" "${ARGO_SERVER:?}" "${CLUSTER_DOMAIN:?}" "${TEST_IMAGE:?}"
k() { kubectl --context "$LAB_KUBE_CONTEXT" "$@"; }
a() { argocd --argocd-context bnk-243-lab "$@"; }
```

Add `--sso` to login for SSO and `--grpc-web` if required by the ingress.

```bash
argocd login "$ARGO_SERVER" --name bnk-243-lab
a version
a cluster list
helm version
k config view --minify -o jsonpath='{.clusters[0].cluster.server}{"\n"}'
KUBE_VERSION=$(k version -o json | python3 -c 'import json,sys; print(json.load(sys.stdin)["serverVersion"]["gitVersion"])')
[[ "$KUBE_VERSION" == v1.35.* ]]
k get nodes -o wide
```

Confirm Argo's `in-cluster` is the selected cluster. Check capacity for a `Large` deployment, dSSM (at least three x86-64 workers) and two TMM NICs per eligible node. Check admission permissions, repo-server access to Git/Quay/FAR, node and FLO access to FAR, and CWC HTTPS access to F5 licensing.

Get the pod/service CIDRs and DNS suffix from your cluster configuration. On kubeadm + Calico:

```bash
k -n kube-system get cm kubeadm-config -o jsonpath='{.data.ClusterConfiguration}{"\n"}'
k get ippools.crd.projectcalico.org -o custom-columns=NAME:.metadata.name,CIDR:.spec.cidr
```

Set the credential-free HTTPS Git URL (`.git` if required), protected branch, installed Argo namespace and new project, one pod and one service CIDR, RWX class, case-sensitive NIC names and TMM MTU.

```bash
cp "$guide/lab.example.json" "$work/lab.json"
"${EDITOR:-vi}" "$work/lab.json"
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
k -n "$ARGO_NS" get deploy,sts,pods,applications.argoproj.io,appprojects.argoproj.io
k get ns f5-bnk cert-manager --ignore-not-found
k get crd certificates.cert-manager.io cneinstances.k8s.f5.com licenses.k8s.f5net.com --ignore-not-found
k get crd -o 'custom-columns=NAME:.metadata.name,BUNDLE:.metadata.annotations.gateway\.networking\.k8s\.io/bundle-version,CHANNEL:.metadata.annotations.gateway\.networking\.k8s\.io/channel' |
  awk 'NR == 1 || $1 ~ /\.gateway\.networking\.k8s\.io$/'
helm list --kube-context "$LAB_KUBE_CONTEXT" -A
```

Resolve existing BNK installs and Argo name conflicts before proceeding. Reuse compatible, owned cert-manager. Verify all existing Gateway API CRDs against the owner's release (v1.4.1 experimental or later); FLO installs them only if absent.
