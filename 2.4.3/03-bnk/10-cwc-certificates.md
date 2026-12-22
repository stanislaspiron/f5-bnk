# Cluster Wide Controller Certificates

The Cluster Wide Controller (CWC) enables software licensing and billing capabilities for BIG-IP Next for Kubernetes

## Requirement

**make** must be installed to run installation script.

```bash
sudo apt install make -y
```

## Download the certificate generator from F5 Artifact Registry

```bash
f5_cert_gen_version=$(bnk_chart_version utils/f5-cert-gen) &&
  helm pull oci://repo.f5.com/utils/f5-cert-gen --version "$f5_cert_gen_version" &&
  tar -xzf "f5-cert-gen-${f5_cert_gen_version}.tgz"
```

## Install F5 Cluster Wide Controller Certificates

Generate credentials for the CWC service DNS name (`f5-spk-cwc.f5-bnk.svc.cluster.local` with the lab defaults) and install both Secrets in the BNK namespace.

```bash
sh cert-gen/gen_cert.sh -s=api-server -a="f5-spk-cwc.${f5_bnk_namespace}.svc.cluster.local" -n=1 &&
  kubectl apply -f cwc-license-certs.yaml -f cwc-license-client-certs.yaml --namespace "$f5_bnk_namespace"
```

## Legacy alternative using cert-manager

This alternative is untested on 2.4.3. The [F5 Host procedure](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/install/prepare-the-cne-core-and-install-flo.html#create-the-tls-credentials-required-to-authenticate-with-the-f5-cwc-api) uses the certificate generator and creates both server and client credentials.


```bash
cat <<EOF | kubectl apply -f -
apiVersion: cert-manager.io/v1
kind: Certificate
metadata:
    name: cwc-license-generate-cert
    namespace: ${f5_bnk_namespace}
spec:
    subject:
        countries:
        - US
        provinces:
        - Washington
        localities:
        - Seattle
        organizations:
        - F5 Networks
        organizationalUnits:
        - Professional Services
    emailAddresses:
        - clientcert@f5net.com
    commonName: f5net.com
    dnsNames:
        - f5-spk-cwc.${f5_bnk_namespace}
        - f5-spk-cwc.${f5_bnk_namespace}.svc.cluster.local
    secretName: cwc-license-certs-out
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
    name: cwc-license-client-generate-cert
    namespace: ${f5_bnk_namespace}
spec:
    subject:
        countries:
        - US
        provinces:
        - Washington
        localities:
        - Seattle
        organizations:
        - F5 Networks
        organizationalUnits:
        - Professional Services
    emailAddresses:
        - clientcert@f5net.com
    commonName: f5net.com
    dnsNames: 
        - f5-spk-cwc.${f5_bnk_namespace}
        - f5-spk-cwc.${f5_bnk_namespace}.svc.cluster.local
    secretName: cwc-license-client-certs-out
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
EOF
```

Install F5 Cluster Wide Controller Certificates
```bash
kubectl get secret cwc-license-certs-out --namespace "$f5_bnk_namespace" -o json |
  jq --arg namespace "$f5_bnk_namespace" '{apiVersion: "v1",kind: "Secret",metadata: {name: "cwc-license-certs",namespace: $namespace},type: "Opaque",data: {"ca-root-cert": .data["ca.crt"],"server-cert": .data["tls.crt"],"server-key": .data["tls.key"]}}' |
  kubectl apply -f -
kubectl get secret cwc-license-client-certs-out --namespace "$f5_bnk_namespace" -o json |
  jq --arg namespace "$f5_bnk_namespace" '{apiVersion: "v1",kind: "Secret",metadata: {name: "cwc-license-client-certs",namespace: $namespace},type: "Opaque",data: {"ca-root-cert": .data["ca.crt"],"client-cert": .data["tls.crt"],"client-key": .data["tls.key"]}}' |
  kubectl apply -f -
```


[Back](09-otel-certificates.md)  
[Next](12-cne-instance.md)
