# NFS Storage

Use an existing StorageClass that supports `ReadWriteMany` across nodes, or adapt this NFS CSI example. Select a CSI driver chart release compatible with Kubernetes 1.35 and set `nfs_csi_chart_version` before installing. The earlier lab's NFS server configuration is a reference example.

## Install NFS requirements
```
helm repo add csi-driver-nfs https://raw.githubusercontent.com/kubernetes-csi/csi-driver-nfs/master/charts
helm install csi-driver-nfs csi-driver-nfs/csi-driver-nfs \
  --version "${nfs_csi_chart_version:?Set a compatible NFS CSI chart version}" \
  --namespace kube-system --set kubeletDir=/var/lib/kubelet
```

Check installation

```
kubectl --namespace=kube-system get pods --selector="app.kubernetes.io/instance=csi-driver-nfs" --watch
```
## Create NFS Storage class

Before Creating storage class, the NFS server must be deployed. short guide [here](./nfs-server.md)

```
cat <<EOF | kubectl apply -f -
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: ${f5_storage_class}
provisioner: nfs.csi.k8s.io
parameters:
  server: ${nfs_server}
  share: ${nfs_path}
reclaimPolicy: Retain
volumeBindingMode: Immediate
EOF
```

## Verify the storage class

The lab selects the class by name in `CNEInstance.spec.storageClassName`. Confirm that test storage binds and can be mounted by workloads on different nodes; the check below confirms only the StorageClass object.

```
kubectl get storageclass "$f5_storage_class"
```

[Back](README.md)
