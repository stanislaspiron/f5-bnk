# F5 BNK Manifest

## Select the exact BNK 2.4.3 manifest tag

The exact OCI chart tag for `release/f5-bigip-k8s-manifest` was not confirmed from the public 2.4.3 pages. F5's [manifest download procedure](https://clouddocs.f5.com/bigip-next-for-kubernetes/latest/install/bnk-host-self-managed-flo/prepare-to-install/download-the-release-manifest-and-create-its-companion-script.html#set-the-release-manifest-version) gives a version example for a different release. The FLO chart version is a separate value.

Get the exact tag for BNK 2.4.3 from authenticated F5 Artifact Registry or the F5 release artifact information. Replace `REPLACE_WITH_VERIFIED_2_4_3_MANIFEST_VERSION` in [bnk-env.sh](../01-requirements/01-variables.md), then run `source ./bnk-env.sh` again. Stop if the tag cannot be confirmed.

## Download and validate the release manifest

Use the [F5 registry login](07-far.md) and run the following from the lab working directory. The validation requires one matching `releases[].version` entry. If the YAML path differs from `manifest_file`, inspect the archive with `tar -tzf` and set `manifest_file` to the extracted YAML for the verified tag.

```bash
bnk_check_manifest_version &&
  helm pull oci://repo.f5.com/release/f5-bigip-k8s-manifest --version "$f5_bnk_version" &&
  tar -xzf "f5-bigip-k8s-manifest-${f5_bnk_version}.tgz" &&
  bnk_check_manifest
```

## Check component chart versions

Resolve versions from `helm_charts` in the matching release, rather than from image tags or the first entry in the manifest. If a lookup fails, stop before Helm installation.

```bash
bnk_chart_version charts/f5-lifecycle-operator &&
  bnk_chart_version utils/f5-cert-gen
```

[Back](07-far.md)  
[Next](11-flo.md)
