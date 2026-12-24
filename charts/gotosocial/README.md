# GoToSocial Helm chart

This chart deploys one GoToSocial instance. It uses SQLite by default and creates
an internal `ClusterIP` Service. Set `gotosocial.config.host` to the public
hostname before installation. The chart uses GoToSocial 0.22.6 unless you set
`image.tag`.

## Install

Add the chart repository and install a persistent SQLite instance:

```sh
helm repo add schoenwald https://charts.schoenwald.aero
helm repo update schoenwald
helm upgrade --install gotosocial schoenwald/gotosocial \
  --namespace gotosocial --create-namespace \
  --set gotosocial.config.host=social.example.org \
  --set gotosocial.persistence.enabled=true
```

Replace `social.example.org` with the hostname that users and remote servers will
reach. GoToSocial's host must remain stable after the instance starts. The chart
stores the SQLite database and local media under `/gotosocial/storage`; enabling
persistence mounts a PVC there. Without persistence, pod replacement loses the
SQLite database and local media, including the instance's federation identity.
Back up the database and storage before upgrades or recovery work.

The Service is internal by default. To expose the instance through an existing
Ingress controller, set `ingress.enabled=true`, configure `ingress.hosts` and
`ingress.tls`, and point the host at the Service. The Ingress host and
`gotosocial.config.host` must match. Terminate TLS at the ingress when using the
default `gotosocial.config.protocol=https`.

For PostgreSQL, set `externalPostgresql.enabled=true` and provide connection
settings. The chart does not deploy PostgreSQL; run it separately, for example
with [CloudNativePG](https://cloudnative-pg.io/). Keep database credentials in a
Kubernetes Secret and reference it with `externalPostgresql.existingSecret`.
Avoid passing them through `--set` or committing them to a values file.

Example for a CloudNativePG `Cluster` named `gotosocial-db` in the same
namespace, using the `-rw` Service and the `-app` Secret the operator creates:

```yaml
externalPostgresql:
  enabled: true
  host: gotosocial-db-rw
  port: 5432
  database: gotosocial
  existingSecret: gotosocial-db-app
  existingSecretUsernameKey: username
  existingSecretPasswordKey: password
  tls_mode: enable
```

## Create the first account

Use the running deployment to create, confirm, and promote an account. Supply
your own username, email address, and password in place of the placeholders:

```sh
kubectl --namespace gotosocial exec deployment/gotosocial -- \
  /gotosocial/gotosocial --config-path /config/config.yaml \
  admin account create --username USERNAME --email USER@example.org --password PASSWORD
kubectl --namespace gotosocial exec deployment/gotosocial -- \
  /gotosocial/gotosocial --config-path /config/config.yaml \
  admin account confirm --username USERNAME
kubectl --namespace gotosocial exec deployment/gotosocial -- \
  /gotosocial/gotosocial --config-path /config/config.yaml \
  admin account promote --username USERNAME
```

## Upgrade to chart 3.1.0

The chart now validates values against `values.schema.json`. Helm rejects unknown keys and wrong types instead of ignoring them, so a misspelled key or a key the chart does not use makes `helm install` and `helm upgrade` fail. Render your values before upgrading to find them:

```shell
helm template gotosocial schoenwald/gotosocial --version 3.1.0 -f values.yaml > /dev/null
```

`gotosocial.config.smtp.port` must be a quoted string, such as `"587"`. A number already failed to render before this version. Keys left under `postgresql` from chart 2.x are still accepted.

## Upgrade to chart 3.0.0

Chart 3.0.0 removes the bundled Bitnami PostgreSQL subchart
(`postgresql.*`). Bitnami no longer publishes free images for it, and the
pinned subchart was several major versions old. Releases that use SQLite or
`externalPostgresql` upgrade without changes.

If your release still sets `postgresql.enabled=true`, the chart fails to render
with an error instead of upgrading. This stops Helm or Argo CD from deleting the
old PostgreSQL StatefulSet and Service and starting GoToSocial on an empty
SQLite database. Migrate the data first, while still on chart 2.x.

### Migrating from the bundled PostgreSQL

1. Create the new database, for example a CloudNativePG `Cluster` with a
   `gotosocial` owner and database.
2. Stop GoToSocial so the data does not change during the dump:

   ```sh
   kubectl --namespace gotosocial scale deployment/gotosocial --replicas=0
   ```

3. Dump the old database. The Bitnami pod is named `<release>-postgresql-0` and
   holds the `gotosocial` user's password in `POSTGRES_PASSWORD`:

   ```sh
   kubectl --namespace gotosocial exec gotosocial-postgresql-0 -- \
     sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U gotosocial -d gotosocial -Fc' \
     > gotosocial.dump
   ```

4. Restore it into the new database as its owner, for example from a temporary
   pod or a port-forward to the new database:

   ```sh
   pg_restore --no-owner --role=gotosocial -h <new-host> -U gotosocial \
     -d gotosocial gotosocial.dump
   ```

5. Set `postgresql.enabled=false`, configure `externalPostgresql.*` (see
   [Install](#install)), and upgrade to chart 3.0.0. Check that your accounts and
   posts are present.
6. Helm does not delete the old StatefulSet's PersistentVolumeClaim
   (`data-<release>-postgresql-0`). Delete it after you have verified the
   migration and no longer need the old data.

Remove any other `postgresql.*` keys from your values. They are ignored.

## Upgrade to chart 2.1.6

Chart 2.1.6 changes the default GoToSocial image from 0.22.3 to 0.22.6. This
release removes advertised support for OAuth code challenges and fixes an issue
where one remote account could update another remote account's status. Upstream
reports no configuration changes or database migrations when upgrading from
0.22.x. Back up the database before upgrading. If upgrading from a version before
0.22.0, follow the [0.22.0 migration instructions](https://codeberg.org/superseriousbusiness/gotosocial/releases/tag/v0.22.0)
with 0.22.6 as the target version. Do not downgrade a main or snapshot
installation to this release. See the [0.22.6 release notes](https://codeberg.org/superseriousbusiness/gotosocial/releases/tag/v0.22.6).

For upgrades with database migrations, allow the startup probe enough time for
migrations to finish. The default probe allows about 15 minutes after its initial
30-second delay. If a migration may take longer, increase
`startupProbe.failureThreshold` or disable probes for the upgrade. Do not
interrupt a running migration. Check the pod logs and wait for the instance to
be ready before restoring normal probe settings.

## Operations and limitations

The chart probes `/livez` for startup and liveness and `/readyz` for readiness.
Check the deployment after an upgrade:

```sh
kubectl --namespace gotosocial rollout status deployment/gotosocial
kubectl --namespace gotosocial logs deployment/gotosocial
```

The chart creates a single PVC when persistence is enabled. Its default
`ReadWriteOnce` access mode and SQLite database are intended for one pod. Keep
`replicaCount=1` with these defaults. Before running multiple pods, verify that
your database and storage support concurrent access.

If requests pass through a proxy or load balancer that does not preserve client
IP addresses, GoToSocial may apply rate limits to multiple users as if they were
one client. Configure `gotosocial.config.trustedProxies` for the proxies you trust
and ensure the ingress forwards the original client address. See the
[GoToSocial rate limiting documentation](https://docs.gotosocial.org/en/latest/api/ratelimiting/).

## Parameters

### GoToSocial parameters

| Name                                                     | Description                                                                                                                                  | Value                                                   |
| -------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| `image.registry`                                         | GoToSocial image registry                                                                                                                    | `docker.io`                                             |
| `image.repository`                                       | GoToSocial image repository                                                                                                                  | `superseriousbusiness/gotosocial`                       |
| `image.pullPolicy`                                       | GoToSocial image pull policy                                                                                                                 | `Always`                                                |
| `imagePullSecrets`                                       | GoToSocial image pull secrets                                                                                                                | `[]`                                                    |
| `gotosocial.strategy.type`                               | GoToSocial deployment strategy type, should be Recreate if ReadWriteMany not enabled.                                                        | `Recreate`                                              |
| `gotosocial.persistence.enabled`                         | Enable persistence using a PersistentVolumeClaim                                                                                             | `false`                                                 |
| `gotosocial.persistence.accessMode`                      | Persistent Volume Access Modes                                                                                                               | `ReadWriteOnce`                                         |
| `gotosocial.persistence.size`                            | Persistent Volume Size                                                                                                                       | `10Gi`                                                  |
| `gotosocial.persistence.existingClaim`                   | use an existing persistent volume claim instead of creating one                                                                              | `""`                                                    |
| `gotosocial.tmpfs.enabled`                               | Enable tmpfs using an emptyDir                                                                                                               | `false`                                                 |
| `gotosocial.tmpfs.size`                                  | emptyDir Size                                                                                                                                | `1Gi`                                                   |
| `gotosocial.extraEnv`                                    | additional environment variables to pass to the gotosocial deployment                                                                        | `[]`                                                    |
| `gotosocial.extraVolumes`                                | additional volumes to pass to the gotosocial deployment                                                                                      | `[]`                                                    |
| `gotosocial.extraVolumeMounts`                           | additional volume mounts to pass to the gotosocial deployment                                                                                | `[]`                                                    |
| `gotosocial.config.applicationName`                      | Application name to use internally.                                                                                                          | `gotosocial`                                            |
| `gotosocial.config.host`                                 | Hostname that this server will be reachable at.                                                                                              | `""`                                                    |
| `gotosocial.config.accountDomain`                        | Domain to use when federating profiles.                                                                                                      | `""`                                                    |
| `gotosocial.config.protocol`                             | Protocol over which the server is reachable from the outside world.                                                                          | `https`                                                 |
| `gotosocial.config.bindAddress`                          | Address to bind the GoToSocial server to.                                                                                                    | `0.0.0.0`                                               |
| `gotosocial.config.trustedProxies`                       | Array of string. CIDRs or IP addresses of proxies that should be trusted when determining real client IP from behind a reverse proxy.        | `["::1","10.0.0.0/8","172.16.0.0/12","192.168.0.0/16"]` |
| `gotosocial.config.db.maxOpenConnsMultiplier`            | Number to multiply by CPU count to set permitted total of open database connections (in-use and idle).                                       | `8`                                                     |
| `gotosocial.config.db.cache.memoryTarget`                | cache.memory-target sets a target limit that the application will try to keep it's caches within.                                            | `100MiB`                                                |
| `gotosocial.config.storage.backend`                      | Type of storage backend to use.                                                                                                              | `local`                                                 |
| `gotosocial.config.storage.localBasePath`                | Directory to use as a base path for storing files.                                                                                           | `/gotosocial/storage`                                   |
| `gotosocial.config.storage.s3.enabled`                   | Enables s3 support in Config                                                                                                                 | `false`                                                 |
| `gotosocial.config.storage.s3.endpoint`                  | API endpoint of the S3 compatible service.                                                                                                   | `""`                                                    |
| `gotosocial.config.storage.s3.proxy`                     | Set this to true if data stored in S3 should be proxied through GoToSocial instead of forwarding the request to a presigned URL.             | `false`                                                 |
| `gotosocial.config.storage.s3.useSSL`                    | Use SSL for S3 connections.                                                                                                                  | `true`                                                  |
| `gotosocial.config.storage.s3.accessKey`                 | Access key part of the S3 credentials.                                                                                                       | `""`                                                    |
| `gotosocial.config.storage.s3.secretKey`                 | Secret key part of the S3 credentials.                                                                                                       | `""`                                                    |
| `gotosocial.config.storage.s3.existingSecret`            | If this is set, accessKey, secretKey will not take place, Needs the S3_ACCESS_KEY_ID and S3_SECRET_ACCESS_KEY keys.                          | `""`                                                    |
| `gotosocial.config.storage.s3.bucket`                    | Name of the storage bucket.                                                                                                                  | `""`                                                    |
| `gotosocial.config.oidc.enabled`                         | Enable authentication with external OIDC provider.                                                                                           | `false`                                                 |
| `gotosocial.config.oidc.idpName`                         | Name of the oidc idp (identity provider). This will be shown to users when they log in.                                                      | `""`                                                    |
| `gotosocial.config.oidc.skipVerification`                | Skip the normal verification flow of tokens returned from the OIDC provider, ie., don't check the expiry or signature.                       | `""`                                                    |
| `gotosocial.config.oidc.issuer`                          | The OIDC issuer URI. This is where GtS will redirect users to for login.                                                                     | `""`                                                    |
| `gotosocial.config.oidc.clientID`                        | The ID for this client as registered with the OIDC provider.                                                                                 | `""`                                                    |
| `gotosocial.config.oidc.clientSecret`                    | The secret for this client as registered with the OIDC provider.                                                                             | `""`                                                    |
| `gotosocial.config.oidc.oidcScopes`                      | Scopes to request from the OIDC provider.                                                                                                    | `["openid","email","profile","groups"]`                 |
| `gotosocial.config.oidc.linkExisting`                    | Link OIDC authenticated users to existing ones based on their email address.                                                                 | `false`                                                 |
| `gotosocial.config.oidc.adminGroups`                     | If the returned ID token contains a 'groups' claim that matches one of the groups in oidc-admin-groups ...                                   | `[]`                                                    |
| `gotosocial.config.oidc.existingSecretName`              | Use an existing kubernetes Secret for issuer, clientID, and clientSecret. If set, ignores oidc.issuer, odic.clientID, and oidc.clientSecret. | `""`                                                    |
| `gotosocial.config.oidc.existingSecretKeys.issuer`       | The secretKey for the issuer.                                                                                                                | `""`                                                    |
| `gotosocial.config.oidc.existingSecretKeys.clientID`     | The secretKey for the clientID.                                                                                                              | `""`                                                    |
| `gotosocial.config.oidc.existingSecretKeys.clientSecret` | The secretKey for the clientSecret.                                                                                                          | `""`                                                    |
| `gotosocial.config.smtp.host`                            | The hostname of the smtp server you want to use.                                                                                             | `""`                                                    |
| `gotosocial.config.smtp.port`                            | Port to use to connect to the smtp server.                                                                                                   | `""`                                                    |
| `gotosocial.config.smtp.userName`                        | Username to use when authenticating with the smtp server.                                                                                    | `""`                                                    |
| `gotosocial.config.smtp.password`                        | Password to use when authenticating with the smtp server.                                                                                    | `""`                                                    |
| `gotosocial.config.smtp.existingSecretName`              | Existing Secret for the gotosocial.smtp.password (e.g. gts-smtp-secret)                                                                      | `""`                                                    |
| `gotosocial.config.smtp.existingSecretKeys.host`         | The key in the specified Secret containing the SMTP server hostname.                                                                         | `""`                                                    |
| `gotosocial.config.smtp.existingSecretKeys.port`         | The key in the specified Secret containing the SMTP server port.                                                                             | `""`                                                    |
| `gotosocial.config.smtp.existingSecretKeys.username`     | The key in the specified Secret containing the username for SMTP authentication.                                                             | `""`                                                    |
| `gotosocial.config.smtp.existingSecretKeys.password`     | The key in the specified Secret containing the password for SMTP authentication.                                                             | `""`                                                    |
| `gotosocial.config.smtp.from`                            | From address for sent emails.                                                                                                                | `""`                                                    |
| `gotosocial.config.smtp.discloseRecipients`              | If true, when an email is sent that has multiple recipients, each recipient...                                                               | `false`                                                 |
| `gotosocial.extraConfig`                                 | Set ExtraConfig from [gotosocial/config.yaml](https://github.com/superseriousbusiness/gotosocial/blob/main/example/config.yaml) here.        | `nil`                                                   |
| `initContainers`                                         | Add additional init containers                                                                                                               | `[]`                                                    |
| `resources.limits.cpu`                                   | Set container limits for CPU.                                                                                                                | `500m`                                                  |
| `resources.limits.memory`                                | Set container limits for memory.                                                                                                             | `512Mi`                                                 |
| `resources.requests.cpu`                                 | Set container requests for CPU.                                                                                                              | `500m`                                                  |
| `resources.requests.memory`                              | Set container requests for memory.                                                                                                           | `512Mi`                                                 |
| `serviceAccount.create`                                  | whether a service account should be created                                                                                                  | `true`                                                  |
| `serviceAccount.annotations`                             | Annotations to add to the service account                                                                                                    | `{}`                                                    |
| `serviceAccount.name`                                    | The name of the service account to use, if not set and create is true, a name is generated using the fullname template                       | `""`                                                    |
| `podAnnotations`                                         | Pod annotations                                                                                                                              | `{}`                                                    |
| `podSecurityContext.runAsUser`                           | Security Context runAsUser                                                                                                                   | `1000`                                                  |
| `podSecurityContext.runAsGroup`                          | Security Context runAsGroup                                                                                                                  | `1000`                                                  |
| `podSecurityContext.fsGroup`                             | Security Context fsGroup                                                                                                                     | `1000`                                                  |
| `securityContext.capabilities.drop`                      | List of capabilities to be dropped                                                                                                           | `["ALL"]`                                               |
| `securityContext.readOnlyRootFilesystem`                 | Set primary container's Security Context readOnlyRootFilesystem                                                                              | `true`                                                  |
| `securityContext.allowPrivilegeEscalation`               | Set primary container's Security Context allowPrivilegeEscalation                                                                            | `false`                                                 |
| `securityContext.runAsNonRoot`                           | Set Controller container's Security Context runAsNonRoot                                                                                     | `true`                                                  |
| `securityContext.runAsUser`                              | Security Context runAsUser                                                                                                                   | `1000`                                                  |
| `securityContext.runAsGroup`                             | Security Context runAsGroup                                                                                                                  | `1000`                                                  |
| `startupProbe.enabled`                                   | Enable startupProbe. Set to false to disable during upgrades with long-running migrations.                                                   | `true`                                                  |
| `startupProbe.httpGet.path`                              | Path to access on the HTTP server                                                                                                            | `/livez`                                                |
| `startupProbe.httpGet.port`                              | Port for startupProbe                                                                                                                        | `http`                                                  |
| `startupProbe.failureThreshold`                          | Failure threshold for startupProbe. 90 * 10s = 15 minutes total startup budget.                                                              | `90`                                                    |
| `startupProbe.periodSeconds`                             | Period seconds for startupProbe                                                                                                              | `10`                                                    |
| `startupProbe.initialDelaySeconds`                       | Initial delay before the first probe, gives GoToSocial time to begin startup.                                                                | `30`                                                    |
| `livenessProbe.enabled`                                  | Enable livenessProbe. Set to false to disable.                                                                                               | `true`                                                  |
| `livenessProbe.httpGet.path`                             | Path to access on the HTTP server                                                                                                            | `/livez`                                                |
| `livenessProbe.httpGet.port`                             | Port for livenessProbe                                                                                                                       | `http`                                                  |
| `livenessProbe.failureThreshold`                         | Failure threshold for livenessProbe                                                                                                          | `2`                                                     |
| `livenessProbe.periodSeconds`                            | Period seconds for livenessProbe, Default: Check every 30 seconds to reduce overhead                                                         | `30`                                                    |
| `readinessProbe.enabled`                                 | Enable readinessProbe. Set to false to disable.                                                                                              | `true`                                                  |
| `readinessProbe.httpGet.path`                            | Path to access on the HTTP server                                                                                                            | `/readyz`                                               |
| `readinessProbe.httpGet.port`                            | Port for readinessProbe                                                                                                                      | `http`                                                  |
| `readinessProbe.failureThreshold`                        | Failure threshold for readinessProbe                                                                                                         | `5`                                                     |
| `readinessProbe.periodSeconds`                           | Period seconds for readinessProbe, Default: Check every 10 seconds for readiness                                                             | `10`                                                    |

### Traffic Exposure Parameters

| Name                  | Description                                                                                                                      | Value       |
| --------------------- | -------------------------------------------------------------------------------------------------------------------------------- | ----------- |
| `service.type`        | GoToSocial Service type                                                                                                          | `ClusterIP` |
| `service.port`        | GoToSocial service port                                                                                                          | `8080`      |
| `ingress.enabled`     | Enable ingress record generation for GoToSocial                                                                                  | `false`     |
| `ingress.className`   | IngressClass that will be used to implement the Ingress                                                                          | `""`        |
| `ingress.annotations` | Additional annotations for the Ingress resource. To enable certificate autogeneration, place here your cert-manager annotations. | `{}`        |
| `ingress.tls`         | TLS configuration                                                                                                                | `[]`        |

### Database Config

| Name                                           | Description                                                                                                                                                                                               | Value                           |
| ---------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------- |
| `postgresql.enabled`                           | Removed. Must stay false. Setting it to true makes the chart fail to render, so an upgrade cannot delete a bundled database that still exists. See "Migrating from the bundled PostgreSQL" in the README. | `false`                         |
| `externalPostgresql.enabled`                   | Enables externalPostgresql.                                                                                                                                                                               | `false`                         |
| `externalPostgresql.host`                      | Database host                                                                                                                                                                                             | `postgres.postgres.svc.local`   |
| `externalPostgresql.port`                      | Database port number                                                                                                                                                                                      | `5432`                          |
| `externalPostgresql.username`                  | Non-root username for GoToSocial                                                                                                                                                                          | `""`                            |
| `externalPostgresql.password`                  | Password for the non-root username for GoToSocial                                                                                                                                                         | `""`                            |
| `externalPostgresql.existingSecret`            | Name of an existing secret resource containing the database credentials                                                                                                                                   | `""`                            |
| `externalPostgresql.existingSecretUsernameKey` | Name of an existing secret key containing the database username                                                                                                                                           | `""`                            |
| `externalPostgresql.existingSecretPasswordKey` | Name of an existing secret key containing the database password                                                                                                                                           | `postgres-password`             |
| `externalPostgresql.tls_mode`                  | TLS Mode                                                                                                                                                                                                  | `disable`                       |
| `externalPostgresql.ca_cert`                   | CA Cert to use when tls mode is in required state                                                                                                                                                         | `""`                            |
| `externalPostgresql.database`                  | GoToSocial database name                                                                                                                                                                                  | `GoToSocial`                    |
| `sqLite.address`                               | For Sqlite, this should be the path to your sqlite database file. Eg., /opt/gotosocial/sqlite.db.                                                                                                         | `/gotosocial/storage/sqlite.db` |
| `sqLite.journalMode`                           | SQLite journaling mode                                                                                                                                                                                    | `WAL`                           |
| `sqLite.synchronous`                           | SQLite synchronous mode.                                                                                                                                                                                  | `NORMAL`                        |
| `sqLite.cacheSize`                             | SQlite cache size.                                                                                                                                                                                        | `8MiB`                          |
| `sqLite.busyTimeout`                           | SQlite busy timeout.                                                                                                                                                                                      | `30m`                           |

### Additional Config

| Name               | Description                                        | Value |
| ------------------ | -------------------------------------------------- | ----- |
| `nameOverride`     | String to partially override common.names.fullname | `""`  |
| `fullnameOverride` | String to fully override common.names.fullname     | `""`  |
| `nodeSelector`     | Node labels for pod assignment                     | `{}`  |
| `tolerations`      | Tolerations for pod assignment                     | `[]`  |
| `affinity`         | Affinity for pod assignment                        | `{}`  |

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
