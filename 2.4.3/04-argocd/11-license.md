# 11 — Connected license

Create the License once from private local YAML. Paste the MyF5 JWT at the hidden prompt. `create` keeps the JWT out of the client-side apply annotation.

```bash
(
  umask 077
  license_yaml="$work/f5-cne-cluster-license.yaml"
  trap 'rm -f -- "$license_yaml"' EXIT
  IFS= read -r -s -p 'MyF5 license JWT (input hidden): ' jwt </dev/tty
  printf '\n'
  cat > "$license_yaml" <<EOF
apiVersion: k8s.f5net.com/v1
kind: License
metadata:
  name: f5-cne-cluster-license
  namespace: f5-bnk
spec:
  operationMode: connected
  jwt: "${jwt}"
EOF
  unset jwt
  k -n f5-bnk create -f "$license_yaml"
)
```

Repeat until `STATE` shows `Active`. For an existing License, check status without recreating it.

```bash
k -n f5-bnk get license.k8s.f5net.com f5-cne-cluster-license
```
