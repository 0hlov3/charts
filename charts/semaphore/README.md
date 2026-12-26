# Semaphore Helm chart

This chart deploys [Semaphore](https://github.com/NickColley/semaphore), a web
client for Mastodon, with an optional Ingress. It is not related to Semaphore UI.

The opt-in Cilium network policy requires Cilium and its `CiliumNetworkPolicy` CRD. See the [repository guide](../../README.md#cilium-network-policies) for ingress and egress behavior.

## Deprecation

Chart 0.4.0 marks this chart as deprecated. The upstream repository is
archived and no longer maintained, and Semaphore has no release after 1.0.0.
The default image, `docker.io/0hlov3/semaphore:v1.0.0`, was built in March 2023
and does not receive base image or security updates.

The chart stays available, and existing releases keep working. It will receive
no application updates. Plan to move to another Mastodon client.

## Upgrade to chart 0.3.0

The chart now validates values against `values.schema.json`. Helm rejects unknown keys and wrong types instead of ignoring them, so a misspelled key or a key the chart does not use makes `helm install` and `helm upgrade` fail. Render your values before upgrading to find them:

```shell
helm template semaphore schoenwald/semaphore --version 0.3.0 -f values.yaml > /dev/null
```

## Cilium network policy

Set `ciliumNetworkPolicy.enabled: true` to create the policy. It allows the two NGINX controller namespaces and node probes to reach the named `http` port, and allows CoreDNS and public internet egress. Add internal callers with `extraIngress` and internal destinations with `extraEgress`. The policy is disabled by default.
