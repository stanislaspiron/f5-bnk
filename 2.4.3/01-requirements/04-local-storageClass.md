# Local storage provisioner (legacy)

> Historical example, untested on 2.4.3. Node-local storage does not provide the cross-node RWX storage required by the lab. See [NFS storage](04-nfs-storageClass.md).

## Install the local provisioner
```
kubectl apply -f https://raw.githubusercontent.com/rancher/local-path-provisioner/master/deploy/local-path-storage.yaml
```

Check installation

```
kubectl --namespace=local-path-storage get pods --watch
```
