# 10 — CNE instance and CWC readiness

```bash
k apply -f "$apps/03-cne-instance.yaml"
a app sync bnk-243-cne-instance
k wait --for=create crd/licenses.k8s.f5net.com --timeout=600s
k wait --for=condition=Established crd/licenses.k8s.f5net.com --timeout=300s
k explain license --api-version=k8s.f5net.com/v1
k -n f5-bnk wait --for=create service/f5-spk-cwc --timeout=300s
```

Repeat these checks while FLO reconciles. Before licensing, require the expected CNE core and instance workloads, required PVCs `Bound`, the CRD installer Job `Complete` if present, and ready `f5-spk-cwc` pods with at least one `true` service endpoint.

```bash
k -n f5-bnk get cneinstance lab-bnk-gw -o yaml
k -n f5-bnk get deploy,sts,ds,pods,pvc,jobs -o wide
k -n f5-bnk get endpointslices -l kubernetes.io/service-name=f5-spk-cwc \
  -o 'custom-columns=SLICE:.metadata.name,READY:.endpoints[*].conditions.ready'
```

If workloads stall:

```bash
k -n f5-bnk get events --sort-by=.lastTimestamp
k -n f5-bnk logs deployment/f5-lifecycle-operator --since=15m
```
