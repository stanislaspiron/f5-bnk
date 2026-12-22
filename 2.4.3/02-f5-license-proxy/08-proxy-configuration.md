# Proxy configuration

> Legacy example, untested on 2.4.3. See [chart-version requirements](07-Manifest.md) before continuing.

Create Proxy configuration

```bash
kubectl create secret generic flp-secret --namespace "$f5_flp_namespace" \
   --from-literal=host="${proxy_host:?Set proxy_host}" \
   --from-literal=port="${proxy_port:?Set proxy_port}" \
   --from-literal=protocol=http \
   --from-literal=username="${proxy_username:?Set proxy_username}" \
   --from-file=password=/path/to/proxy-password.txt
```

Add Proxy TLS decryption CA certificate

```bash
kubectl create secret generic flp-ssl-secret --namespace "$f5_flp_namespace" \
   --from-file=ca.crt=/path/to/proxy-ca.crt
```

Update FLP configuration

Login to F5 Helm repo

```bash
cat cne_pull_64.json | helm registry login -u _json_key_base64 --password-stdin repo.f5.com
```

```bash
flp_version=$(bnk_chart_version charts/f5-license-proxy) &&
  helm upgrade f5-license-proxy oci://repo.f5.com/charts/f5-license-proxy \
--version "$flp_version" \
--namespace ${f5_flp_namespace} \
--set flp.isProxyTlsEnabled=true \
--set flp.isProxyAuthEnabled=true
```
