# Miniflux

This chart deploys one Miniflux instance with an internal Service. It requires
an external PostgreSQL database.

## Install

Create these Secrets in the target namespace before installing:

- `miniflux-db-creds` with a `database_url` key containing the PostgreSQL URL.
- `miniflux-admin-creds` with `username` and `password` keys for the initial
  admin account. Set `env.CREATE_ADMIN: "0"` if the account already exists.

Set `env.BASE_URL` to the public address in `values.yaml`, then install:

```shell
helm repo add schoenwald https://charts.schoenwald.aero
helm upgrade --install miniflux schoenwald/miniflux \
  --namespace miniflux --create-namespace -f values.yaml
```

The chart runs database migrations on startup by default. Back up PostgreSQL
before upgrading, then check the deployment and logs:

```shell
kubectl --namespace miniflux rollout status deployment/miniflux
kubectl --namespace miniflux logs deployment/miniflux
```

## Upgrade to Miniflux 2.3.7

API endpoints that take a JSON body now require the `Content-Type: application/json` header and return `415` without it; update your own scripts if they omit it (the official Go and Python clients already send it). Gotify notifications are now enabled per feed: existing feeds keep notifying, new feeds must be enabled. Usernames can no longer be changed while `AUTH_PROXY_HEADER` is set. See the [release notes](https://github.com/miniflux/v2/releases/tag/2.3.7).

## Upgrade to Miniflux 2.3.6

Existing API keys remain valid, but keys are no longer retrievable after creation. Request bodies default to a 15 MiB limit; for larger OPML imports, set `HTTP_SERVER_MAX_BODY_SIZE` through `extraEnv`. API validation and some error responses are stricter. Back up the database before upgrading; this chart enables startup migrations by default. See the [release notes](https://github.com/miniflux/v2/releases/tag/2.3.6).

## Parameters

### Global parameters

| Name               | Description                                                 | Value |
| ------------------ | ----------------------------------------------------------- | ----- |
| `nameOverride`     | String to partially override common.names.name              | `""`  |
| `fullnameOverride` | String to fully override common.names.fullname              | `""`  |
| `imagePullSecrets` | Global image pull secrets (list of Kubernetes Secret names) | `[]`  |

### Image parameters

| Name               | Description                                            | Value               |
| ------------------ | ------------------------------------------------------ | ------------------- |
| `image.registry`   | Miniflux image registry                                | `docker.io`         |
| `image.repository` | Miniflux image repository                              | `miniflux/miniflux` |
| `image.pullPolicy` | Miniflux image pull policy                             | `IfNotPresent`      |
| `image.tag`        | Miniflux image tag (overrides chart appVersion if set) | `""`                |

### Miniflux configuration

| Name                 | Description                                                                                                           | Value |
| -------------------- | --------------------------------------------------------------------------------------------------------------------- | ----- |
| `env.RUN_MIGRATIONS` | Run database migrations on startup ("1" or "0")                                                                       | `1`   |
| `env.CREATE_ADMIN`   | Create admin user on startup ("1" or "0"). The admin credentials are only read from admin.existingSecret when enabled | `1`   |
| `env.BASE_URL`       | Public base URL (e.g. https://rss.example.com)                                                                        | `""`  |

### Credentials

| Name                               | Description                                                                                                | Value                  |
| ---------------------------------- | ---------------------------------------------------------------------------------------------------------- | ---------------------- |
| `database.existingSecret.name`     | Name of the existing Secret holding the PostgreSQL connection URL (DATABASE_URL)                           | `miniflux-db-creds`    |
| `database.existingSecret.key`      | Key inside the Secret holding the connection URL (e.g. postgres://user:pass@host/miniflux?sslmode=disable) | `database_url`         |
| `admin.existingSecret.name`        | Name of the existing Secret holding the admin credentials (only used when env.CREATE_ADMIN is enabled)     | `miniflux-admin-creds` |
| `admin.existingSecret.usernameKey` | Key inside the Secret holding the admin username                                                           | `username`             |
| `admin.existingSecret.passwordKey` | Key inside the Secret holding the admin password                                                           | `password`             |

### Extra environment variables

| Name       | Description                                                                                                                                                                                                                                                                                                      | Value |
| ---------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----- |
| `extraEnv` | Additional environment variables for the Miniflux container (Kubernetes EnvVar objects with value or valueFrom). Not allowed: variables set by the chart (DATABASE_URL, RUN_MIGRATIONS, CREATE_ADMIN, ADMIN_USERNAME, ADMIN_PASSWORD, BASE_URL and their _FILE variants) and PORT/LISTEN_ADDR (use service.port) | `[]`  |

### ServiceAccount parameters

| Name                         | Description                                                                      | Value   |
| ---------------------------- | -------------------------------------------------------------------------------- | ------- |
| `serviceAccount.create`      | Specifies whether a service account should be created                            | `true`  |
| `serviceAccount.automount`   | Automatically mount ServiceAccount API credentials                               | `false` |
| `serviceAccount.annotations` | Annotations to add to the service account                                        | `{}`    |
| `serviceAccount.name`        | The name of the service account to use (auto-generated if empty and create=true) | `""`    |

### Pod metadata

| Name             | Description                   | Value |
| ---------------- | ----------------------------- | ----- |
| `podAnnotations` | Annotations to add to the Pod | `{}`  |
| `podLabels`      | Labels to add to the Pod      | `{}`  |

### Security contexts

| Name                                     | Description                              | Value  |
| ---------------------------------------- | ---------------------------------------- | ------ |
| `podSecurityContext.fsGroup`             | Pod fsGroup                              | `1000` |
| `securityContext.readOnlyRootFilesystem` | Mount root filesystem as read-only       | `true` |
| `securityContext.runAsNonRoot`           | Require the container to run as non-root | `true` |
| `securityContext.runAsUser`              | Container UID                            | `1000` |

### Service parameters

| Name           | Description             | Value       |
| -------------- | ----------------------- | ----------- |
| `service.type` | Kubernetes service type | `ClusterIP` |
| `service.port` | Service port            | `8080`      |

### Ingress parameters

| Name                  | Description                        | Value   |
| --------------------- | ---------------------------------- | ------- |
| `ingress.enabled`     | Enable ingress controller resource | `false` |
| `ingress.className`   | IngressClass name                  | `""`    |
| `ingress.annotations` | Ingress annotations                | `{}`    |
| `ingress.tls`         | Ingress TLS configuration          | `[]`    |

### Gateway API parameters

| Name                    | Description                  | Value   |
| ----------------------- | ---------------------------- | ------- |
| `httpRoute.enabled`     | Enable Gateway API HTTPRoute | `false` |
| `httpRoute.annotations` | HTTPRoute annotations        | `{}`    |

### Resource parameters


### Probes parameters


### Extra volume parameters

| Name           | Description                                | Value |
| -------------- | ------------------------------------------ | ----- |
| `volumes`      | Extra volumes to add to the Deployment     | `[]`  |
| `volumeMounts` | Extra volumeMounts to add to the container | `[]`  |

### Scheduling parameters

| Name           | Description                    | Value |
| -------------- | ------------------------------ | ----- |
| `nodeSelector` | Node labels for pod assignment | `{}`  |
| `tolerations`  | Tolerations for pod assignment | `[]`  |
| `affinity`     | Affinity for pod assignment    | `{}`  |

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
