#!/usr/bin/env bash
set -euo pipefail
[[ $# == 1 ]] || { echo 'Usage: verify.sh LOCAL_KIND_KUBECONFIG' >&2; exit 2; }
cfg=$1
cd "$(dirname "$0")"
k(){ kubectl --kubeconfig "$cfg" "$@"; }
[[ $(k config current-context) == kind-* ]]
[[ $(k config view --minify -o jsonpath='{.clusters[0].cluster.server}') == https://127.0.0.1:* ]]
if k get namespace kubecost >/dev/null 2>&1; then echo 'Use a fresh disposable cluster without Kubecost' >&2; exit 2; fi
suffix="$(date +%s)-$$"
low="cost-low-$suffix"
high="cost-high-$suffix"
cleanup(){ local result=$?; if [[ $result != 0 ]]; then k -n kubecost get pods >&2 || true; fi; k delete namespace "$low" "$high" kubecost --ignore-not-found --wait=false >/dev/null 2>&1 || true; }
trap cleanup EXIT
for ns in "$low" "$high"; do
  k create namespace "$ns"
  k label namespace "$ns" pod-security.kubernetes.io/enforce=restricted
  cpu=100m; memory=64Mi
  if [[ $ns == "$high" ]]; then cpu=400m; memory=256Mi; fi
  k -n "$ns" apply -f - <<YAML
apiVersion: apps/v1
kind: Deployment
metadata: {name: synthetic-cost}
spec:
  replicas: 1
  selector: {matchLabels: {app: synthetic-cost}}
  template:
    metadata: {labels: {app: synthetic-cost}}
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        seccompProfile: {type: RuntimeDefault}
      containers:
        - name: idle
          image: busybox:1.37
          command: [sleep, '1800']
          resources:
            requests: {cpu: $cpu, memory: $memory}
            limits: {cpu: $cpu, memory: $memory}
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities: {drop: [ALL]}
YAML
  k -n "$ns" rollout status deployment/synthetic-cost --timeout=120s
done
helm --kubeconfig "$cfg" upgrade --install kubecost cost-analyzer --repo https://kubecost.github.io/cost-analyzer/ --version 2.8.7 --namespace kubecost --create-namespace -f values.yaml --wait --timeout 7m
k -n kubecost create configmap allocation-probe --from-file=verify.py
k -n kubecost apply -f - <<YAML
apiVersion: v1
kind: Pod
metadata: {name: allocation-probe}
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: probe
      image: python:3.13-alpine
      command: [python, /lab/verify.py, "$low", "$high"]
      volumeMounts: [{name: script, mountPath: /lab, readOnly: true}]
  volumes: [{name: script, configMap: {name: allocation-probe}}]
YAML
k -n kubecost wait --for=jsonpath='{.status.phase}'=Succeeded pod/allocation-probe --timeout=8m || { k -n kubecost logs allocation-probe >&2 || true; exit 1; }
k -n kubecost logs allocation-probe
