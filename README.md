[![Release Charts](https://github.com/0hlov3/charts/actions/workflows/release.yml/badge.svg?branch=main)](https://github.com/0hlov3/charts/actions/workflows/release.yml)
[![pages-build-deployment](https://github.com/0hlov3/charts/actions/workflows/pages/pages-build-deployment/badge.svg)](https://github.com/0hlov3/charts/actions/workflows/pages/pages-build-deployment)
[![Artifact Hub](https://img.shields.io/endpoint?url=https://artifacthub.io/badge/repository/schoenwald)](https://artifacthub.io/packages/search?repo=schoenwald)

# Helm charts

This repository publishes Helm charts at `https://charts.schoenwald.aero`.

## Getting Started

### Prerequisites

Install [Helm](https://helm.sh/docs/intro/install/) before using the charts.

### Adding the Repository

```shell
helm repo add schoenwald https://charts.schoenwald.aero
```

### Updating the Repository

```shell
helm repo update schoenwald
```

### Searching for Charts

```shell
helm search repo schoenwald
```

## Installing a Chart

```shell
helm install RELEASE_NAME schoenwald/CHART_NAME --namespace NAMESPACE --create-namespace
```

Replace the uppercase placeholders with a release name, chart name, and namespace.
Read the chart README for required values before installation.

## Cilium network policies

All charts can render a namespace-scoped `CiliumNetworkPolicy` for their application Pods. **The policy is opt-in in every chart** (`ciliumNetworkPolicy.enabled: false` by default), so installing a chart does not require Cilium.

When enabled, ingress permits the two NGINX controller namespaces in this cluster and node probes on the application's named `http` port. Other callers, such as a monitoring Pod or an internal client, need an `extraIngress` rule. Egress permits CoreDNS on TCP/UDP 53 and public IPv4/IPv6 destinations. The public allow rule excludes RFC 1918, carrier-grade NAT, loopback, link-local, multicast, and IPv6 unique-local ranges. It does not grant access to other Cilium-managed Pods. Internal destinations need an `extraEgress` rule.

For a chart that uses the shared PostgreSQL cluster, add an explicit endpoint rule before enabling it. For example, in the Etherpad values used by Argo CD:

```yaml
ciliumNetworkPolicy:
  enabled: true
  extraEgress:
    - toEndpoints:
        - matchLabels:
            "k8s:io.kubernetes.pod.namespace": shared-database
            "cnpg.io/cluster": shared-database
            "cnpg.io/instanceRole": primary
      toPorts:
        - ports:
            - port: "5432"
              protocol: TCP
```

`allowIngressControllers`, `allowNodeProbes`, `allowDNS`, and `allowInternet` default to `true` when the policy is enabled; set an unused rule to `false`. `extraIngress` and `extraEgress` accept additional Cilium rules. Check each application's callers and dependencies before enabling a policy. Existing Kubernetes or Cilium policies can add permissions, so review them together when deciding effective access. The enabled templates require Cilium and its `CiliumNetworkPolicy` CRD.

For Yopass, enabling its metrics listener also allows Pods in `ciliumNetworkPolicy.metricsNamespace` to scrape the configured metrics port; the namespace defaults to `monitoring` and can be set to an empty string to disable that automatic rule. The Matrix Synapse policy excludes its signing-key Job, which needs Kubernetes API access before the homeserver starts.

## Installation example

Install Cinny in the `cinny` namespace:

```shell
helm install cinnyapp schoenwald/cinnyapp --namespace cinny --create-namespace
```

## Uninstalling a Chart

```shell
helm uninstall RELEASE_NAME --namespace NAMESPACE
```

## Contributing

1. Fork the repository.
2. Make your changes.
3. Validate the charts you changed, for example `scripts/validate-charts.sh etherpad`.
   The script lints and renders each chart and checks the manifests with kubeconform.
   Validation values for charts that need them live in `ci/<chart>/*-values.yaml`.
   `scripts/install-ci-tools.sh <dir>` installs the pinned Helm and kubeconform versions.
4. Open a pull request. Releases run only after the same validation passes.

Report bugs or request changes in [GitHub Issues](https://github.com/0hlov3/charts/issues).

## License

This repository is open-source and licensed under the [Apache License 2.0](./LICENSE).

## Links

- [Helm Documentation](https://helm.sh/docs)
- [Artifact Hub Repository](https://artifacthub.io/packages/search?repo=schoenwald)
- [Repository Issues](https://github.com/0hlov3/charts/issues)
