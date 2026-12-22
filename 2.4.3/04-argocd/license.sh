#!/usr/bin/env bash
# First-time creation of the F5 License CR; run interactively, outside Argo CD.
set +x
set -euo pipefail

if [[ $# -ne 2 || -z $1 || ( $2 != connected && $2 != disconnected ) ]]; then
  printf 'Usage: bash %s <kubectl-context> <connected|disconnected>\n' "$0" >&2
  exit 2
fi

unset jwt
if ! IFS= read -r -s -p 'MyF5 license JWT (input hidden): ' jwt </dev/tty; then
  printf '\nUnable to read from a terminal.\n' >&2
  exit 1
fi
printf '\n' >&2
if ! [[ $jwt =~ ^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$ ]]; then
  printf 'Expected a signed JWT.\n' >&2
  exit 1
fi

# create avoids a second copy of the JWT in the client-side apply annotation.
if ! printf '{"apiVersion":"k8s.f5net.com/v1","kind":"License","metadata":{"name":"f5-cne-cluster-license","namespace":"f5-bnk"},"spec":{"operationMode":"%s","jwt":"%s"}}\n' "$2" "$jwt" |
  kubectl --context="$1" -n f5-bnk create -f - >/dev/null 2>&1; then
  printf 'License creation failed. Check context, API discovery, RBAC and whether the object already exists.\n' >&2
  exit 1
fi
printf 'License submitted; check STATE with kubectl get license.k8s.f5net.com -n f5-bnk.\n'
