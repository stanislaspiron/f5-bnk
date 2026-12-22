# 06 — Git visibility

Review and publish **only these four directories**, at the paths printed below, to the protected `$GIT_BRANCH` in `$GIT_URL` using your Git workflow. Keep `bootstrap.yaml`, `applications/`, `release-lock.json` and any credentials local.

```bash
printf 'Repository: %s\nBranch: %s\n' "$GIT_URL" "$GIT_BRANCH"
printf '%s\n' "$bundle"/{00-namespace,01-foundation,03-cne-instance,05-gatewayclass}
```

After publication, clone the branch and render the local deployment bundle with its exact commit. Require the checked-in resources and the previously reviewed chart locks to match before creating any Application. From step 07 onward, use the pinned Application YAML under `$work`.

```bash
git clone --depth 1 --single-branch --branch "$GIT_BRANCH" "$GIT_URL" "$work/git-visible"
GIT_COMMIT=$(git -C "$work/git-visible" rev-parse --verify HEAD)
printf 'Deploying reviewed Git commit: %s\n' "$GIT_COMMIT"
python3 - "$work/lab.json" "$GIT_COMMIT" > "$work/pinned-lab.json" <<'PY'
import json, sys
with open(sys.argv[1]) as stream:
    config = json.load(stream)
config['git_revision'] = sys.argv[2]
json.dump(config, sys.stdout)
PY
pinned="$work/pinned"
python3 "$guide/render.py" --config "$work/pinned-lab.json" --output "$pinned" \
  --manifest-version "$F5_MANIFEST_VERSION" --manifest "$F5_MANIFEST_YAML"
diff -u "$bundle/release-lock.json" "$pinned/release-lock.json"
for phase in 00-namespace 01-foundation 03-cne-instance 05-gatewayclass; do
  diff -ru "$pinned/$phase" "$work/git-visible/$bundle/$phase"
done
apps="$pinned/applications"
```
