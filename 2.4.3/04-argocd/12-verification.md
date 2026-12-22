# 12 — GatewayClass and BNK verification

Require an `Active` license, ready CNE controller pods and a ready TMM pod on each eligible node. Verify the controller matches `f5.com/f5-bnk-f5-cne-controller`. This clean-install phase requires `f5-gateway-class` to be absent; stop and check ownership if it already exists.

```bash
k -n f5-bnk get deploy,sts,ds,pods -o wide
k wait --for=create crd/gatewayclasses.gateway.networking.k8s.io --timeout=300s
k wait --for=condition=Established crd/gatewayclasses.gateway.networking.k8s.io --timeout=300s
k api-resources --api-group=gateway.networking.k8s.io
existing_gatewayclass=$(k get gatewayclass f5-gateway-class --ignore-not-found -o name)
[[ -z "$existing_gatewayclass" ]]
```

Require an `Accepted` GatewayClass, ready workloads, bound PVCs and an `Active` license.

```bash
k -n "$ARGO_NS" create -f "$apps/05-gatewayclass.yaml" -o yaml > "$work/gatewayclass-created.yaml"
wait_apps "$work/gatewayclass-created.yaml"
k wait --for=condition=Accepted gatewayclass/f5-gateway-class --timeout=300s
k get gatewayclass f5-gateway-class
k -n f5-bnk get deploy,sts,ds,pods,pvc -o wide
k -n f5-bnk get license.k8s.f5net.com f5-cne-cluster-license
k -n "$ARGO_NS" get applications.argoproj.io -o wide
```

After verification, remove the private working directory with its local FAR credentials. This completes installation; traffic setup requires VLANs, self IPs, a Gateway and routes.

```bash
[[ "$work" == /tmp/bnk-243.* && -d "$work" ]] && rm -r -- "$work"
unset HELM_REGISTRY_CONFIG
```
