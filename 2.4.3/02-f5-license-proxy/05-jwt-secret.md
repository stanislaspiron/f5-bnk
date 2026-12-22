# F5 License Proxy JWT secret (legacy)

Use your own License Proxy JWT and create the Secret in the FLP namespace. Keep the JWT out of the guide and local shell history.


```bash
kubectl create secret generic flp-jwt-secret --namespace "$f5_flp_namespace" \
  --from-file=jwt_secret=/path/to/flp-jwt.txt
```
