#!/usr/bin/env bash
set -euo pipefail
[[ $# == 1 ]] || { echo 'Usage: bash hpa/verify.sh LOCAL_KIND_KUBECONFIG' >&2; exit 2; }
cfg=$1
context=$(kubectl --kubeconfig "$cfg" config current-context)
server=$(kubectl --kubeconfig "$cfg" config view --minify -o jsonpath='{.clusters[0].cluster.server}')
[[ $context == kind-* && $server == https://127.0.0.1:* ]] || { echo 'Use disposable local Kind only' >&2; exit 2; }
root=$(cd "$(dirname "$0")" && pwd)
ns="hpa-lab-$(date +%s)-$$"
k(){ kubectl --kubeconfig "$cfg" -n "$ns" "$@"; }
kubectl --kubeconfig "$cfg" get apiservice v1beta1.metrics.k8s.io >/dev/null
kubectl --kubeconfig "$cfg" create namespace "$ns"
trap 'kubectl --kubeconfig "$cfg" delete namespace "$ns" --wait=false >/dev/null' EXIT
k apply -f "$root/workload.yaml"
wait_for_replicas(){
  local expected=$1
  for _ in $(seq 1 120); do
    actual=$(k get deployment synthetic-cpu -o jsonpath='{.status.readyReplicas}')
    desired=$(k get hpa synthetic-cpu -o jsonpath='{.status.desiredReplicas}')
    if [[ $actual == "$expected" && $desired == "$expected" ]]; then return; fi
    sleep 3
  done
  k get hpa,deploy >&2
  return 1
}
wait_for_replicas 3
k top pods
k patch configmap load-switch --type=merge -p '{"data":{"mode":"idle"}}'
wait_for_replicas 1
echo 'PASS: actual CPU metrics drove HPA from one to three Ready replicas and back to one after load stopped'
