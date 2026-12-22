## Network Attachment Definitions
A NetworkAttachmentDefinition is a Multus configuration that attaches a secondary network to a TMM pod. This Host example uses two macvlan bridge networks. Check that the parent interfaces named in [the lab variables](../01-requirements/01-variables.md) are available on every eligible TMM node.

```bash
cat <<EOF | kubectl apply -f -
---
apiVersion: k8s.cni.cncf.io/v1
kind: NetworkAttachmentDefinition
metadata:
  name: external-net
  namespace: ${f5_bnk_namespace}
spec:
  config: |
    {
      "cniVersion": "0.3.1",
      "name": "external-net",
      "type": "macvlan",
      "master": "${external_interface}",
      "mode": "bridge",
      "ipam": {},
      "logLevel": "debug",
      "logFile": "/var/log/net-attach-external.log"
    }
---
apiVersion: k8s.cni.cncf.io/v1
kind: NetworkAttachmentDefinition
metadata:
  name: internal-net
  namespace: ${f5_bnk_namespace}
spec:
  config: |
    {
      "cniVersion": "0.3.1",
      "name": "internal-net",
      "type": "macvlan",
      "master": "${internal_interface}",
      "mode": "bridge",
      "ipam": {},
      "logLevel": "debug",
      "logFile": "/var/log/net-attach-internal.log"
    }
EOF
```


[Back](02-namespaces.md)  
[Next](05-cert-manager.md)
