#!/usr/bin/env bash
# Install the pinned Helm and kubeconform binaries used by scripts/validate-charts.sh.
#
# Usage: scripts/install-ci-tools.sh <destination-directory>
#
# Downloads are verified against the SHA-256 checksums below. To update a tool,
# change its version and both checksums together, taking the checksums from the
# upstream release.
set -euo pipefail

HELM_VERSION="v4.3.3"
HELM_SHA256_amd64="6cdf79e68da335e67f615c89c9ff090ff4733dbfef5ee8fd5f93ffbdd7460656"
HELM_SHA256_arm64="4df87b2eb63600185b960efb3eb16524e4cc50a0165555943639fae4ca462637"

KUBECONFORM_VERSION="v0.8.0"
KUBECONFORM_SHA256_amd64="9bc2bffbf71f261128533edaf912153948b7ff238f9a531ae6d34466ec287883"
KUBECONFORM_SHA256_arm64="1f53fc8e81258197a35e8603054162a5af1de8c5af13746c71ab680d9534ed87"

dest="${1:?usage: $0 <destination-directory>}"

case "$(uname -m)" in
  x86_64 | amd64)
    arch=amd64
    helm_sha256="$HELM_SHA256_amd64"
    kubeconform_sha256="$KUBECONFORM_SHA256_amd64"
    ;;
  aarch64 | arm64)
    arch=arm64
    helm_sha256="$HELM_SHA256_arm64"
    kubeconform_sha256="$KUBECONFORM_SHA256_arm64"
    ;;
  *) echo "unsupported architecture: $(uname -m)" >&2; exit 1 ;;
esac

work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
mkdir -p "$dest"

# fetch <url> <sha256> <file>
fetch() {
  curl -fsSL --retry 3 -o "$work/$3" "$1"
  echo "$2  $work/$3" | sha256sum -c --quiet -
}

fetch "https://get.helm.sh/helm-${HELM_VERSION}-linux-${arch}.tar.gz" "$helm_sha256" helm.tar.gz
tar -xzf "$work/helm.tar.gz" -C "$work" "linux-${arch}/helm"
install -m 0755 "$work/linux-${arch}/helm" "$dest/helm"

fetch "https://github.com/yannh/kubeconform/releases/download/${KUBECONFORM_VERSION}/kubeconform-linux-${arch}.tar.gz" "$kubeconform_sha256" kubeconform.tar.gz
tar -xzf "$work/kubeconform.tar.gz" -C "$work" kubeconform
install -m 0755 "$work/kubeconform" "$dest/kubeconform"

"$dest/helm" version --short
"$dest/kubeconform" -v
