# koffan

Helm chart for Koffan.

## Notes

- SQLite does not support safe horizontal scaling. Keep `replicaCount: 1` in production.
- Default behavior: `persistence.enabled: true` and `persistence.useEmptyDir: false`, so a PVC is created.
- For disposable dev/testing data, set `persistence.enabled: false` and
  `persistence.useEmptyDir: true`. The default read-only root filesystem needs
  the writable `/data` mount for the SQLite database. Data in `emptyDir` is lost
  when the pod is replaced.

## Minimal values

Create a Secret named `koffan-secret` with an `app-password` key in the release
namespace before using these values.

```yaml
auth:
  createSecret: false
  existingSecret:
    name: "koffan-secret"
    passwordKey: app-password

ingress:
  enabled: true
  className: "nginx-external"
  annotations:
    cert-manager.io/cluster-issuer: letsencrypt-prod
    kubernetes.io/tls-acme: "true"
  hosts:
    - host: shopping.example.io
      paths:
        - path: /
          pathType: ImplementationSpecific
  tls:
    - secretName: tls-koffan-general
      hosts:
       - shopping.example.io
```

## Upgrade to chart 0.4.0

The Deployment now uses the `Recreate` strategy by default. Kubernetes stops the old Pod before it starts the new one, so the ReadWriteOnce volume can move to another node, and the application is briefly unavailable during each update. Before this version, a rolling update could hang when the new Pod was scheduled on a different node. Set `strategy.type: RollingUpdate` only with a ReadWriteMany volume or without persistence.

## Upgrade to chart 0.3.0

The chart now validates values against `values.schema.json`. Helm rejects unknown keys and wrong types instead of ignoring them, so a misspelled key or a key the chart does not use makes `helm install` and `helm upgrade` fail. Render your values before upgrading to find them:

```shell
helm template koffan schoenwald/koffan --version 0.3.0 -f values.yaml > /dev/null
```

## Parameters

### Koffan Parameters

| Name                                       | Description                                                                        | Value                     |
| ------------------------------------------ | ---------------------------------------------------------------------------------- | ------------------------- |
| `replicaCount`                             | Number of replicas to deploy                                                       | `1`                       |
| `strategy.type`                            | Deployment strategy type. Keep Recreate with a ReadWriteOnce volume.               | `Recreate`                |
| `image.registry`                           | image registry                                                                     | `ghcr.io`                 |
| `image.repository`                         | image repository                                                                   | `pansalut/koffan`         |
| `image.pullPolicy`                         | image pull policy                                                                  | `IfNotPresent`            |
| `image.tag`                                | image tag (immutable tags are recommended)                                         | `""`                      |
| `app.env`                                  | Set to development for non secure cookies                                          | `production`              |
| `app.port`                                 | Service port used by the container                                                 | `80`                      |
| `app.dbPath`                               | Database file path                                                                 | `/data/shopping.db`       |
| `app.defaultLang`                          | Default UI language (pl, en, de, es, fr, pt, uk, no, lt, el)                       | `en`                      |
| `app.loginMaxAttempts`                     | Max login attempts before lockout                                                  | `5`                       |
| `app.loginWindowMinutes`                   | Time window for counting attempts                                                  | `15`                      |
| `app.loginLockoutMinutes`                  | Lockout duration after exceeding limit                                             | `30`                      |
| `auth.disableAuth`                         | Set to true to disable authentication (for reverse proxy setups)                   | `false`                   |
| `auth.password`                            | Login password (ignored when auth.existingSecret.name is set)                      | `change-me`               |
| `auth.apiToken.enabled`                    | Enable REST API using a token                                                      | `false`                   |
| `auth.apiToken.value`                      | Token value (ignored when auth.existingSecret.name is set)                         | `""`                      |
| `auth.createSecret`                        | Create a Secret for app credentials                                                | `true`                    |
| `auth.existingSecret.name`                 | Use an existing Secret name instead of creating one                                | `""`                      |
| `auth.existingSecret.passwordKey`          | Key name for the password in the Secret (also used for chart-created Secret keys)  | `app-password`            |
| `auth.existingSecret.apiTokenKey`          | Key name for the API token in the Secret (also used for chart-created Secret keys) | `api-token`               |
| `persistence.enabled`                      | Enable persistent storage for the DB                                               | `true`                    |
| `persistence.size`                         | Persistent volume size                                                             | `1Gi`                     |
| `persistence.accessModes`                  | Persistent volume access modes                                                     | `["ReadWriteOnce"]`       |
| `persistence.storageClass`                 | Storage class for the PVC (empty = default)                                        | `""`                      |
| `persistence.annotations`                  | PVC annotations                                                                    | `{}`                      |
| `persistence.existingClaim`                | Use an existing PVC instead of creating one                                        | `""`                      |
| `persistence.mountPath`                    | Mount path for the DB directory                                                    | `/data`                   |
| `persistence.useEmptyDir`                  | Use an emptyDir when persistence is disabled                                       | `false`                   |
| `imagePullSecrets`                         | Secrets for pulling images from a private registry                                 | `[]`                      |
| `nameOverride`                             | Override the chart name                                                            | `""`                      |
| `fullnameOverride`                         | Override the full chart name                                                       | `""`                      |
| `serviceAccount.create`                    | Create a service account                                                           | `true`                    |
| `serviceAccount.automount`                 | Automount service account token                                                    | `false`                   |
| `serviceAccount.annotations`               | Service account annotations                                                        | `{}`                      |
| `serviceAccount.name`                      | Service account name                                                               | `""`                      |
| `podAnnotations`                           | Pod annotations                                                                    | `{}`                      |
| `podLabels`                                | Pod labels                                                                         | `{}`                      |
| `podSecurityContext.fsGroup`               | Pod security context fsGroup                                                       | `1000`                    |
| `securityContext.capabilities.drop`        | Container security context capabilities drop list                                  | `["ALL"]`                 |
| `securityContext.readOnlyRootFilesystem`   | Container security context read-only root filesystem                               | `true`                    |
| `securityContext.runAsNonRoot`             | Container security context run as non-root                                         | `true`                    |
| `securityContext.runAsUser`                | Container security context run as user                                             | `1000`                    |
| `service.type`                             | Service type                                                                       | `ClusterIP`               |
| `service.port`                             | Service port                                                                       | `80`                      |
| `ingress.enabled`                          | Enable ingress                                                                     | `false`                   |
| `ingress.className`                        | Ingress class name                                                                 | `""`                      |
| `ingress.annotations`                      | Ingress annotations                                                                | `{}`                      |
| `ingress.hosts[0].host`                    | Ingress host                                                                       | `chart-example.local`     |
| `ingress.hosts[0].paths[0].path`           | Ingress path                                                                       | `/`                       |
| `ingress.hosts[0].paths[0].pathType`       | Ingress path type                                                                  | `ImplementationSpecific`  |
| `ingress.tls`                              | Ingress TLS configuration                                                          | `[]`                      |
| `httpRoute.enabled`                        | Enable HTTPRoute                                                                   | `false`                   |
| `httpRoute.annotations`                    | HTTPRoute annotations                                                              | `{}`                      |
| `httpRoute.parentRefs[0].name`             | HTTPRoute parent ref name                                                          | `gateway`                 |
| `httpRoute.parentRefs[0].sectionName`      | HTTPRoute parent ref section name                                                  | `http`                    |
| `httpRoute.hostnames`                      | HTTPRoute hostnames                                                                | `["chart-example.local"]` |
| `httpRoute.rules[0].matches[0].path.type`  | HTTPRoute match path type                                                          | `PathPrefix`              |
| `httpRoute.rules[0].matches[0].path.value` | HTTPRoute match path value                                                         | `/headers`                |
| `resources`                                | Container resources                                                                | `{}`                      |
| `livenessProbe.httpGet.path`               | Liveness probe path                                                                | `/`                       |
| `livenessProbe.httpGet.port`               | Liveness probe port                                                                | `http`                    |
| `readinessProbe.httpGet.path`              | Readiness probe path                                                               | `/`                       |
| `readinessProbe.httpGet.port`              | Readiness probe port                                                               | `http`                    |
| `volumes`                                  | Additional volumes                                                                 | `[]`                      |
| `volumeMounts`                             | Additional volume mounts                                                           | `[]`                      |
| `nodeSelector`                             | Node selector                                                                      | `{}`                      |
| `tolerations`                              | Pod tolerations                                                                    | `[]`                      |
| `affinity`                                 | Pod affinity                                                                       | `{}`                      |

### Cilium network policy

| Name                                          | Description                                                                                      | Value   |
| --------------------------------------------- | ------------------------------------------------------------------------------------------------ | ------- |
| `ciliumNetworkPolicy.enabled`                 | Create a CiliumNetworkPolicy for this chart's application Pods. Requires Cilium and its CRD.     | `false` |
| `ciliumNetworkPolicy.allowIngressControllers` | Allow the ingress-nginx and ingress-nginx-internal controller Pods to reach the named http port. | `true`  |
| `ciliumNetworkPolicy.allowNodeProbes`         | Allow host and remote-node entities to reach the named http port for probes.                     | `true`  |
| `ciliumNetworkPolicy.extraIngress`            | Additional Cilium ingress rules for internal callers or monitoring.                              | `[]`    |
| `ciliumNetworkPolicy.allowDNS`                | Allow CoreDNS on TCP and UDP port 53.                                                            | `true`  |
| `ciliumNetworkPolicy.allowInternet`           | Allow public IPv4 and IPv6 destinations, excluding private and local ranges.                     | `true`  |
| `ciliumNetworkPolicy.extraEgress`             | Additional Cilium egress rules for internal services.                                            | `[]`    |
