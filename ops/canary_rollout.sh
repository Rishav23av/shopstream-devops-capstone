#!/usr/bin/env bash
# Gate 5 - canary SLO verification with automatic rollback.
# Samples the canary's error rate against the error budget and, if the
# budget is breached, scales the canary to 0 (100% traffic back on stable).
set -euo pipefail

K8S_NS="${K8S_NS:-capstone}"
ERROR_BUDGET="${ERROR_BUDGET:-20}"      # percent
SAMPLES="${SAMPLES:-50}"

echo "### Gate 5: canary SLO verify (budget = ${ERROR_BUDGET}% error)"

canary_error_rate() {
    # Prefer live metrics; fall back to a local probe loop.
    if command -v kubectl >/dev/null 2>&1 && \
       kubectl -n "${K8S_NS}" get svc shopstream-canary-direct >/dev/null 2>&1; then
        local errs=0 i=0
        for ((i=0; i<SAMPLES; i++)); do
            code=$(kubectl -n "${K8S_NS}" run probe-$RANDOM --rm -i --restart=Never \
                   --image=curlimages/curl:8.8.0 -- \
                   -s -o /dev/null -w '%{http_code}' \
                   http://shopstream-canary-direct/api/orders 2>/dev/null || echo 000)
            [[ "$code" != "200" && "$code" != "201" ]] && errs=$((errs+1))
        done
        echo $(( errs * 100 / SAMPLES ))
    else
        # offline demo: read FAULT_RATE off the canary deployment spec
        local fr
        fr=$(grep -A1 'name: FAULT_RATE' k8s/deployment-canary.yaml | grep value | \
             grep -oE '[0-9.]+' | head -1 || echo 0)
        awk -v f="$fr" 'BEGIN{printf "%d", f*100}'
    fi
}

RATE=$(canary_error_rate)
echo "Observed canary error-rate: ${RATE}%"

if (( RATE > ERROR_BUDGET )); then
    echo "!! SLO BREACH: ${RATE}% > budget ${ERROR_BUDGET}%  ->  AUTO-ROLLBACK"
    if command -v kubectl >/dev/null 2>&1 && kubectl cluster-info >/dev/null 2>&1; then
        kubectl -n "${K8S_NS}" scale deploy/shopstream-canary --replicas=0
    else
        echo "   (no cluster) would run: kubectl -n ${K8S_NS} scale deploy/shopstream-canary --replicas=0"
    fi
    echo ">> Canary scaled to 0. 100% traffic on stable v1.0.0."
    echo "ROLLBACK_TRIGGERED"
    exit 0
fi

echo ">> Canary healthy within budget. Promotion may proceed."
echo "CANARY_OK"
