# The Lounge Helm chart

This chart deploys The Lounge with an internal Service. Enable persistence to
keep user accounts and configuration across pod replacements.

## Deploy

```shell
helm repo add schoenwald https://charts.schoenwald.aero
helm repo update schoenwald
helm upgrade --install thelounge schoenwald/thelounge \
  --namespace thelounge --create-namespace \
  --set persistence.enabled=true
```

## Create a user

Replace `USERNAME` with the account name. The command prompts for a password.

```shell
kubectl --namespace thelounge exec -it deployment/thelounge -- thelounge add USERNAME
```

## Upgrade to chart 0.4.0

The Deployment now uses the `Recreate` strategy by default. Kubernetes stops the old Pod before it starts the new one, so the ReadWriteOnce volume can move to another node, and the application is briefly unavailable during each update. Before this version, a rolling update could hang when the new Pod was scheduled on a different node. Set `strategy.type: RollingUpdate` only with a ReadWriteMany volume or without persistence.

## Upgrade to chart 0.3.0

The chart now validates values against `values.schema.json`. Helm rejects unknown keys and wrong types instead of ignoring them, so a misspelled key or a key the chart does not use makes `helm install` and `helm upgrade` fail. Render your values before upgrading to find them:

```shell
helm template thelounge schoenwald/thelounge --version 0.3.0 -f values.yaml > /dev/null
```

## Cilium network policy

Set `ciliumNetworkPolicy.enabled: true` to create the policy. It allows the two NGINX controller namespaces and node probes to reach the named `http` port, and allows CoreDNS and public internet egress. Add internal callers with `extraIngress` and internal destinations with `extraEgress`. The policy is disabled by default.
