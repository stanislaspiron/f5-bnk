# Increase init-f5-toda-tmstats memory

Load the [lab variables](01-variables.md#load-variables) before running these commands.

## enter maintenance mode
```bash
kubectl patch bnkgatewayclass.k8s.f5.com my-bnkgatewayclass -n "$f5_bnk_namespace" --type=merge -p '{"spec": {"advanced": {"maintenanceMode": {"enabled": true}}}}' 2>&1> /dev/null
 ```
## Change init-f5-toda-tmstats initContainer to 15M
```bash
export TMSTATS_MEMORY_REQUEST="15Mi"
 ```
## Get container index from list
```bash
export tmstats_c=$(kubectl get daemonset f5-tmm -n "$f5_bnk_namespace" -o json 2> /dev/null | jq '.spec.template.spec.initContainers | map(.name) | index("init-f5-toda-tmstats")')
 ```
## Get container request memory (Run before and after change to compare values)
```bash
kubectl get daemonset f5-tmm -n "$f5_bnk_namespace" -o json | jq -r ".spec.template.spec.initContainers[${tmstats_c}].resources[].memory"
 ```
## Change requests and limits to 15Mi
```bash
kubectl patch daemonset f5-tmm -n "$f5_bnk_namespace" --type=json -p "[ \
    {\"op\": \"replace\",\"path\": \"/spec/template/spec/initContainers/${tmstats_c}/resources/limits/memory\",\"value\": \"${TMSTATS_MEMORY_REQUEST}\"},\
    {\"op\": \"replace\",\"path\": \"/spec/template/spec/initContainers/${tmstats_c}/resources/requests/memory\",\"value\": \"${TMSTATS_MEMORY_REQUEST}\"}\
]" 2>&1> /dev/null
```
