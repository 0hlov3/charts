# Elk Frontend Helm chart

This chart deploys the Elk frontend with an optional Ingress and persistent storage.

The opt-in Cilium network policy requires Cilium and its `CiliumNetworkPolicy` CRD. See the [repository guide](../../README.md#cilium-network-policies) for ingress and egress behavior.

## Upgrade to chart 0.4.0

The chart now validates values against `values.schema.json`. Helm rejects unknown keys and wrong types instead of ignoring them, so a misspelled key or a key the chart does not use makes `helm install` and `helm upgrade` fail. Render your values before upgrading to find them:

```shell
helm template elk-frontend schoenwald/elk-frontend --version 0.4.0 -f values.yaml > /dev/null
```

## Cilium network policy

Set `ciliumNetworkPolicy.enabled: true` to create the policy. It allows the two NGINX controller namespaces and node probes to reach the named `http` port, and allows CoreDNS and public internet egress. Add internal callers with `extraIngress` and internal destinations with `extraEgress`. The policy is disabled by default.
