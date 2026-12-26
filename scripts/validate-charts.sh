#!/usr/bin/env bash
# Validate Helm charts before they are published.
#
# Usage:
#   scripts/validate-charts.sh                          # all charts
#   scripts/validate-charts.sh --changed-since <ref>    # charts changed since the merge base with <ref>
#   scripts/validate-charts.sh <chart> [<chart>...]     # named charts, e.g. etherpad
#
# For each chart:
#   1. helm dependency build, when Chart.yaml declares dependencies.
#   2. helm lint --strict and helm template for every values set. A values set
#      is each ci/<chart>/*-values.yaml file, or the chart defaults when there
#      is none. The files live outside charts/ so that they are not packaged
#      and changing them does not change a published chart.
#   3. The same again with ciliumNetworkPolicy.enabled=true, for charts that
#      define that value, so the CiliumNetworkPolicy template is checked too.
#   4. kubeconform -strict on every rendered manifest, Helm test hooks included.
#      Kinds without a schema fail validation instead of being skipped.
#
# Requires git, helm and kubeconform on PATH; scripts/install-ci-tools.sh
# installs the pinned versions. The script uses no CI-specific features.
set -euo pipefail

# Kubernetes version whose API schemas kubeconform validates against.
KUBERNETES_VERSION="${KUBERNETES_VERSION:-1.34.12}"
# Commits of the schema repositories, pinned so that results are reproducible.
KUBE_SCHEMA_REF="${KUBE_SCHEMA_REF:-d1c4696e4196b30341bd6831f1eaead0585ce936}"
CRD_CATALOG_REF="${CRD_CATALOG_REF:-949aa8790a8382b195262b7b0655f7c91989fb62}"

KUBE_SCHEMA_LOCATION="https://raw.githubusercontent.com/yannh/kubernetes-json-schema/${KUBE_SCHEMA_REF}/{{.NormalizedKubernetesVersion}}-standalone{{.StrictSuffix}}/{{.ResourceKind}}{{.KindSuffix}}.json"
CRD_SCHEMA_LOCATION="https://raw.githubusercontent.com/datreeio/CRDs-catalog/${CRD_CATALOG_REF}/{{.Group}}/{{.ResourceKind}}_{{.ResourceAPIVersion}}.json"

cd "$(dirname "$0")/.."

all_charts() {
  local dir
  for dir in charts/*/; do
    [[ -f "${dir}Chart.yaml" ]] && echo "${dir%/}"
  done
  return 0
}

# Changes to the validation tooling or the workflows revalidate every chart.
changed_charts() {
  local base files name
  if ! base="$(git merge-base "$1" HEAD 2>/dev/null)"; then
    echo "warning: cannot find a merge base with '$1'; validating all charts" >&2
    all_charts
    return
  fi
  files="$(git diff --name-only "$base" HEAD)"
  if grep -q -E '^(scripts/|\.github/workflows/)' <<<"$files"; then
    all_charts
    return
  fi
  # A change to charts/<chart>/ or to its validation values in ci/<chart>/.
  grep -E '^(charts|ci)/[^/]+/' <<<"$files" | cut -d/ -f2 | sort -u | while read -r name; do
    [[ -f "charts/$name/Chart.yaml" ]] && echo "charts/$name"
  done
  return 0
}

# helm dependency build needs a repository entry for every HTTP(S) dependency.
add_dependency_repositories() {
  local url
  helm show chart "$1" \
    | sed -n -E 's/^[[:space:]]*repository:[[:space:]]*"?([^"]*)"?[[:space:]]*$/\1/p' \
    | while read -r url; do
        case "$url" in
          http://* | https://*)
            helm repo add "dep-$(printf '%s' "$url" | sha256sum | cut -c1-12)" "$url" --force-update >/dev/null
            ;;
        esac
      done
}

charts=()
case "${1:-}" in
  "") mapfile -t charts < <(all_charts) ;;
  --changed-since)
    mapfile -t charts < <(changed_charts "${2:?--changed-since needs a git ref}")
    ;;
  -*) echo "unknown option: $1" >&2; exit 2 ;;
  *)
    for name in "$@"; do
      [[ -f "charts/$name/Chart.yaml" ]] || { echo "no chart named '$name'" >&2; exit 2; }
      charts+=("charts/$name")
    done
    ;;
esac

if ((${#charts[@]} == 0)); then
  echo "No charts to validate."
  exit 0
fi
echo "Validating: ${charts[*]#charts/}"

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$work/cache"
# Keep repository entries added for dependencies out of the user's Helm config.
export HELM_REPOSITORY_CONFIG="$work/repositories.yaml"
export HELM_REPOSITORY_CACHE="$work/repository-cache"
failed=()

for chart in "${charts[@]}"; do
  name="${chart#charts/}"
  echo "::group::$name"
  ok=true

  if grep -q '^dependencies:' "$chart/Chart.yaml"; then
    if ! { add_dependency_repositories "$chart" && helm dependency build "$chart"; }; then
      echo "FAIL $name: helm dependency build"
      ok=false
    fi
  fi

  shopt -s nullglob
  value_files=(ci/"$name"/*-values.yaml)
  shopt -u nullglob
  ((${#value_files[@]} > 0)) || value_files=("")

  variants=("")
  grep -q '^ciliumNetworkPolicy:' "$chart/values.yaml" && variants+=("ciliumNetworkPolicy.enabled=true")

  if $ok; then
    for values in "${value_files[@]}"; do
      for set in "${variants[@]}"; do
        args=()
        label="defaults"
        if [[ -n "$values" ]]; then
          args+=(-f "$values")
          label="$(basename "$values" .yaml)"
        fi
        if [[ -n "$set" ]]; then
          args+=(--set "$set")
          label="$label+cilium"
        fi
        out="$work/$name-$label.yaml"

        echo "--- $name ($label)"
        if ! helm lint --strict "$chart" "${args[@]}"; then
          echo "FAIL $name ($label): helm lint"
          ok=false
          continue
        fi
        if ! helm template validate "$chart" --namespace validate "${args[@]}" >"$out"; then
          echo "FAIL $name ($label): helm template"
          ok=false
          continue
        fi
        if ! kubeconform -strict -summary -kubernetes-version "$KUBERNETES_VERSION" \
          -cache "$work/cache" \
          -schema-location "$KUBE_SCHEMA_LOCATION" \
          -schema-location "$CRD_SCHEMA_LOCATION" \
          "$out"; then
          echo "FAIL $name ($label): kubeconform"
          ok=false
        fi
      done
    done
  fi

  echo "::endgroup::"
  $ok || failed+=("$name")
done

if ((${#failed[@]} > 0)); then
  echo "Validation failed: ${failed[*]}"
  exit 1
fi
echo "All ${#charts[@]} chart(s) passed."
