# Elk Frontend Helm chart

This chart deploys the Elk frontend with an optional Ingress and persistent storage.

The opt-in Cilium network policy requires Cilium and its `CiliumNetworkPolicy` CRD. See the [repository guide](../../README.md#cilium-network-policies) for ingress and egress behavior.

## Cilium network policy

Set `ciliumNetworkPolicy.enabled: true` to create the policy. It allows the two NGINX controller namespaces and node probes to reach the named `http` port, and allows CoreDNS and public internet egress. Add internal callers with `extraIngress` and internal destinations with `extraEgress`. The policy is disabled by default.
