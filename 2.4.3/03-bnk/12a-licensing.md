# License the cluster

After installing the [CNE instance](12-cne-instance.md), follow the [F5 Host licensing procedure](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/license-your-cluster-flo.html). Create the `License` in the namespace where the F5 Cluster-Wide Controller (CWC) runs. In this [single-namespace lab](02-namespaces.md), that is `f5_bnk_namespace=f5-bnk`; F5's example uses `f5-cne-core`.

[F5 Artifact Registry (FAR)](07-far.md) credentials provide access to the release manifest, Helm charts and container images. For cluster activation, use the license JWT downloaded from MyF5. The [F5 License Proxy (FLP)](../02-f5-license-proxy/README.md) is an optional legacy workflow and is not required for direct connected licensing.

## Apply the connected license

Connected mode requires CWC to reach the F5 licensing server over the public internet. Source the [lab variables](../01-requirements/01-variables.md) and set `f5_licenseJWT` to your MyF5 license JWT in your local shell. Generate `f5-cne-cluster-license.yaml` from the manifest below. Do not commit the generated file: it contains the JWT.

```bash
(umask 077; cat > f5-cne-cluster-license.yaml <<EOF
apiVersion: k8s.f5net.com/v1
kind: License
metadata:
  name: f5-cne-cluster-license
  namespace: ${f5_bnk_namespace}
spec:
  operationMode: connected
  jwt: "${f5_licenseJWT}"
EOF
)
```

```bash
kubectl apply -f f5-cne-cluster-license.yaml --namespace "${f5_bnk_namespace}"
```

## Disconnected licensing

If CWC cannot reach the licensing server, follow F5's [disconnected-mode workflow](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/license-your-cluster-flo.html#disconnected-mode-only-license-your-cluster-manually). Use `operationMode: disconnected` when creating the `License` and substitute the lab's CWC namespace for `f5-cne-core` in the namespace flags and the CWC service DNS name.

## Verify the license

```bash
kubectl get license.k8s.f5net.com f5-cne-cluster-license \
  --namespace "${f5_bnk_namespace:?Source bnk-env.sh first.}"
```

Repeat the check until `STATE` is `Active` before proceeding to GatewayClass. If the state never becomes `Active`, contact F5 Support.

[Back: CNE instance](12-cne-instance.md)  
[Next: GatewayClass](13-gatewaclass.md)
