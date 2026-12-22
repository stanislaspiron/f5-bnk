# Prepare Kubernetes for the BNK Host lab

Use an existing self-managed Kubernetes 1.35 cluster or provision one with kubeadm using the Kubernetes 1.35 [kubeadm installation guide](https://v1-35.docs.kubernetes.io/docs/setup/production-environment/tools/kubeadm/install-kubeadm/) and [cluster creation guide](https://v1-35.docs.kubernetes.io/docs/setup/production-environment/tools/kubeadm/create-cluster-kubeadm/). The earlier Ubuntu package, CNI and Helm installation commands were lab-specific; use packages and CNI releases that support Kubernetes 1.35. K3s is not part of this lab path.

1. Prepare the control plane and at least three x86-64 workers with a supported container runtime. Check kernel networking and runtime/kubelet cgroup settings against the kubeadm prerequisites.
2. Initialize the cluster and join the workers. Set `--pod-network-cidr` and `--service-cidr` to match `pod_network` and `service_network` from [the lab variables](01-variables.md).
3. Install Calico for the same pod CIDR and Multus for the TMM networks. Make sure the macvlan delegated CNI binary and the parent interfaces are present on the nodes where TMM will run.
4. Use the recommended Helm 4.3 client for this release. Check cluster context, Kubernetes server version, node readiness, CNI pods, and Multus and storage APIs before continuing:

```bash
kubectl config current-context
kubectl version
helm version
kubectl get nodes -o wide
kubectl get pods -A
kubectl get crd network-attachment-definitions.k8s.cni.cncf.io
kubectl get storageclass
```

[Back](README.md)
