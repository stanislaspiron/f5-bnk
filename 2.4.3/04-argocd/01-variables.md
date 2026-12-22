# 01 — Variables and cluster checks

From the checkout root on a Linux workstation, use one Bash 4+ session for the guide. Use `kubectl` 1.35, Helm (F5 recommends 4.3) and the tools below. Keep the MyF5 `f5-far-auth-key.tgz` and separate license JWT outside the checkout. The lab puts FLO, CNE core and `lab-bnk-gw` in `f5-bnk`; this single-namespace layout has not been validated on 2.4.3.

```bash
bash --noprofile --norc
```

```bash
set +x
set -euo pipefail
for cmd in kubectl helm cmctl python3 git tar make openssl base64 curl diff; do command -v "$cmd"; done
python3 -c 'import yaml'  # PyYAML is required; activate a venv outside the checkout if needed.
guide=2.4.3/04-argocd
bundle="$guide/rendered"
work=$(mktemp -d /tmp/bnk-243.XXXXXXXX)
chmod 700 "$work"
printf 'Private working directory: %s\n' "$work"
LAB_KUBE_CONTEXT=$(kubectl config current-context)
printf 'Current kubectl context: %s\n' "$LAB_KUBE_CONTEXT"
kubectl --context "$LAB_KUBE_CONTEXT" cluster-info
```

Confirm this is the cluster where Argo CD runs and where BNK will be installed. If not, select the right context with `kubectl config use-context` and rerun the block. Argo CD deploys to its local cluster (`in-cluster`); do not register a second cluster.

```bash
CLUSTER_DOMAIN=${CLUSTER_DOMAIN:-cluster.local}
: "${LAB_KUBE_CONTEXT:?}" "${CLUSTER_DOMAIN:?}"
k() { kubectl --context "$LAB_KUBE_CONTEXT" "$@"; }
helm version
KUBE_VERSION=$(k version -o json | python3 -c 'import json,sys; print(json.load(sys.stdin)["serverVersion"]["gitVersion"])')
[[ "$KUBE_VERSION" == v1.35.* ]]
k get nodes -o wide
```

Check capacity for a `Large` deployment, dSSM (at least three x86-64 workers) and two TMM NICs per eligible node. Check admission permissions, repo-server access to Git/Quay/FAR, node and FLO access to FAR, and CWC HTTPS access to F5 licensing.

Get the service CIDRs from the Kubernetes API and the pod CIDRs from Calico. The `kubeadm-config` ConfigMap is optional and is not needed here.

```bash
k get servicecidrs.networking.k8s.io -o custom-columns='NAME:.metadata.name,CIDRS:.spec.cidrs'
k get ippools.crd.projectcalico.org -o custom-columns=NAME:.metadata.name,CIDR:.spec.cidr
```

If `ServiceCIDR` is unavailable or forbidden, get the configured service range from your Kubernetes distribution or cluster administrator. If multiple ranges are listed, confirm which ranges BNK needs before proceeding: this lab template accepts only one pod CIDR and one service CIDR. Do not infer the range from one Service IP.

The template reads the Service CIDR from Kubernetes and the pod CIDR from Calico. If a query fails or returns multiple ranges, replace that line with the confirmed CIDR and rerun the block. Replace `REPLACE_WITH_HTTPS_GIT_URL` before pasting. Use a credential-free HTTPS URL and adjust the Argo namespace, storage class and case-sensitive NIC names if needed.

```bash
cat > "$work/lab.json" <<EOF
{
  "git_repo_url": "REPLACE_WITH_HTTPS_GIT_URL",
  "git_revision": "2.4.3",
  "argocd_namespace": "argocd",
  "argocd_project": "bnk-lab",
  "storage_class": "nfs",
  "external_interface": "External",
  "internal_interface": "Internal",
  "pod_cidr": "$(k get ippools.crd.projectcalico.org -o jsonpath='{.items[*].spec.cidr}')",
  "service_cidr": "$(k get servicecidrs.networking.k8s.io -o jsonpath='{.items[*].spec.cidrs[*]}')",
  "tmm_mtu": 1500
}
EOF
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
