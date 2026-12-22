# F5 License Proxy chart version (legacy)

The earlier lab used the License Proxy **image** version as a Helm chart version. That does not establish the chart version. If F5 confirms FLP support for your deployment and the chart is listed in the [verified release manifest](../03-bnk/08-Manifest.md), read its version from `helm_charts`:

```bash
bnk_chart_version charts/f5-license-proxy
```

If this lookup fails, stop and ask F5 for the applicable installation procedure. Compatibility with BNK 2.4.3 has not been verified.

[Back](README.md)
