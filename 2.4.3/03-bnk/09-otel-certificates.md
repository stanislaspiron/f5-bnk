# Open Telemetry Certificates

Create the Prometheus-scraping endpoint certificates in the BNK namespace, where cert-manager will write their TLS Secrets. The lab uses the ClusterIssuer `bnk-intermediate-ca` and retains the `otel.cluster.local` certificate common name from F5's [Host FLO procedure](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/prepare-the-cne-core-and-install-flo.html#create-the-certificates-for-the-prometheus-scraping-endpoint).

```bash
cat <<EOF | kubectl apply -f -
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
    name: external-otelsvr
    namespace: ${f5_bnk_namespace}
spec:
    commonName: otel.cluster.local
    secretName: external-otelsvr-secret
    # IssuerRef is a reference to the issuer for this certificate.
    issuerRef:
        name: bnk-intermediate-ca
        kind: ClusterIssuer
    duration: 8640h
    privateKey:
        rotationPolicy: Always
        encoding: PKCS1
        algorithm: RSA
        size: 4096
    revisionHistoryLimit: 10
---
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
    name: external-f5ingotelsvr
    namespace: ${f5_bnk_namespace}
spec:
    commonName: otel.cluster.local
    secretName: external-f5ingotelsvr-secret
    # IssuerRef is a reference to the issuer for this certificate.
    issuerRef:
        name: bnk-intermediate-ca
        kind: ClusterIssuer
    # Lifetime of the Certificate is 360 days. 
    duration: 8640h
    privateKey:
        rotationPolicy: Always
        encoding: PKCS1
        algorithm: RSA
        size: 4096
    revisionHistoryLimit: 10
EOF
```


[Back](11-flo.md)  
[Next](10-cwc-certificates.md)
