# 06 — Git visibility

Review and publish **only these four directories**, at the paths printed below, to the protected `$GIT_BRANCH` in `$GIT_URL` using your Git workflow. Keep `bootstrap.yaml`, `applications/`, `release-lock.json` and any credentials local. Argo reads the branch on each reconciliation.

```bash
printf 'Repository: %s\nBranch: %s\n' "$GIT_URL" "$GIT_BRANCH"
printf '%s\n' "$bundle"/{00-namespace,01-foundation,03-cne-instance,05-gatewayclass}
```

After publication, require a clean diff from a fresh clone. The bootstrap sync then checks Argo's own Git access.

```bash
git clone --depth 1 --single-branch --branch "$GIT_BRANCH" "$GIT_URL" "$work/git-visible"
git -C "$work/git-visible" rev-parse HEAD
for phase in 00-namespace 01-foundation 03-cne-instance 05-gatewayclass; do
  diff -ru "$bundle/$phase" "$work/git-visible/$bundle/$phase"
done
```
