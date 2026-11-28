#!/usr/bin/env bash
# GitOps reconciler - Git is the single source of truth.
# Re-applies the declared k8s/ state and reports drift. Run on a loop
# (or via cron) so any out-of-band change is self-healed back to Git.
set -euo pipefail

K8S_NS="${K8S_NS:-capstone}"
DESIRED_DIR="k8s"

echo "### GitOps reconcile @ $(date -u +%FT%TZ)"
echo "Desired state : git HEAD ($(git rev-parse --short HEAD 2>/dev/null || echo 'n/a')) -> ${DESIRED_DIR}/"
echo "Live namespace: ${K8S_NS}"

if ! command -v kubectl >/dev/null 2>&1 || ! kubectl cluster-info >/dev/null 2>&1; then
    echo ">> No reachable cluster - dry run."
    echo "   Would reconcile every manifest under ${DESIRED_DIR}/ to the cluster:"
    for f in "${DESIRED_DIR}"/*.yaml; do echo "     kubectl apply -f ${f}"; done
    echo "DONE (dry-run)"
    exit 0
fi

# detect drift
if kubectl diff -f "${DESIRED_DIR}/" >/tmp/gitops.diff 2>/dev/null; then
    echo ">> No drift. Live state already matches Git."
else
    echo "!! Drift detected. Converging live state back to Git:"
    sed -n '1,20p' /tmp/gitops.diff || true
    kubectl apply -f "${DESIRED_DIR}/"
    echo ">> Reconciled. Live state now equals Git (self-healed)."
fi
echo "DONE"
