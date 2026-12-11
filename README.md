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

### Example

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
3. Open a pull request.

Report bugs or request changes in [GitHub Issues](https://github.com/0hlov3/charts/issues).

## License

This repository is open-source and licensed under the [Apache License 2.0](./LICENSE).

## Links

- [Helm Documentation](https://helm.sh/docs)
- [Artifact Hub Repository](https://artifacthub.io/packages/search?repo=schoenwald)
- [Repository Issues](https://github.com/0hlov3/charts/issues)
