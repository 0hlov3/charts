# Matrix Synapse Helm chart

This chart deploys a [Matrix Synapse](https://github.com/element-hq/synapse)
homeserver with SQLite or external PostgreSQL. Configure the public server name
and database before installation. Persist the database, media, and signing key.

## Upgrade warning

This chart was refactored after earlier releases. Compare your existing values
with `values.yaml` and back up the database, media, and signing key before
upgrading. Keep `config.server.server_name` unchanged for an existing server.

## Upgrade to chart 1.4.0

Synapse now reads `registration_shared_secret` and `macaroon_secret_key` from
files instead of environment variables, and the chart no longer generates new
values on every render. No values change.

| Your configuration | What 1.4.0 does |
| --- | --- |
| `existingSecret` | Mounts the same Secret key as a file. No Job, no extra RBAC |
| A value in `values.yaml` | Stores it in the chart's config Secret instead of the Deployment |
| Neither (default) | A hook Job copies the value the running Deployment uses into the Secret `<release>-matrix-synapse-generated` before the Deployment changes, and keeps it there |

The hook Job runs before every install and upgrade: as a Helm
`pre-install`/`pre-upgrade` hook for the Helm CLI and Flux, and as a `PreSync`
hook in Argo CD. It never replaces a stored value. If it cannot copy a value,
for example because the release used an `existingSecret` before, it fails and
the Deployment stays unchanged. Set `secretsJob.allowGenerateOnUpgrade: true`
once to accept a new value instead.

**Additional RBAC requirement.** With generated values (the default), the chart
now creates a ServiceAccount, a Role and a RoleBinding for the hook Job and
deletes them once it succeeds. The user or controller that installs the chart
(Helm, Argo CD, Flux) therefore needs permission to create and delete Roles
and RoleBindings in the namespace. Chart 1.3.0 and earlier did not need this
unless `signingkey.job.enabled` was set. If the installer lacks it, the
upgrade fails before anything changes; nothing falls back to the old
behaviour. The fix is to set both secrets through `existingSecret`. The Role
allows:

- `create` on Secrets (Kubernetes cannot limit create to one name);
- `get` and `patch` on `<release>-matrix-synapse-generated`;
- `get` on the Synapse Deployment.

**Existing Secrets.** `config.registration.existingSecret` and
`config.apiConfiguration.existingSecret` work unchanged. The chart mounts the
same keys as files, renders no Job and no RBAC for them, and never writes to
those Secrets.

**Rollback.** A rollback to chart 1.3.0 or earlier works, but those charts
render new random values again for generated secrets, so the running values
change. Upgrading to 1.4.0 again restores the stored values, which changes
them once more. Values from `existingSecret` or `values.yaml` are not
affected.

**Backup.** Back up `<release>-matrix-synapse-generated` together with the
signing key (see [Signing key](#signing-key)):

```shell
kubectl get secret <release>-matrix-synapse-generated -o yaml > generated-secrets-backup.yaml
```

To restore, remove `metadata.resourceVersion`, `metadata.uid` and
`metadata.creationTimestamp` from the file and apply it before the next
upgrade. If the Secret is lost from a 1.4.0 release, the hook Job refuses to
generate new values and the upgrade stops until you restore it or set
`secretsJob.allowGenerateOnUpgrade: true` once.

## Upgrade to chart 1.3.0

Chart 1.3.0 fixes a signing key bug in releases that use `signingkey.job.enabled`
without `signingkey.existingSecret`. The chart rendered the key as an empty
value, so each upgrade with the Helm CLI or Flux overwrote the stored key.
Depending on how Helm applied the change, the Job then generated a new key, the
Synapse pod failed with `No signing keys in file`, or Helm 4 reported a conflict
on `.data.signing.key`. A new key changes the server's identity in federation.

No values change. On the first upgrade to 1.3.0, the Job keeps the key that is
in the Secret, records its public key ID in the Secret's annotations, and marks
the Secret immutable. Back up the Secret before upgrading; see
[Signing key](#signing-key).

After the upgrade:

- A rollback to chart 1.2.0 or earlier fails, because those charts would empty
  the immutable Secret. Upgrade to 1.3.0 again instead.
- The Job no longer generates a key for an existing release whose Secret has
  none, including a Secret that was deleted and recreated. It fails and asks
  you to restore the key from a backup.
- Releases that use `signingkey.existingSecret` keep working without changes.

## Upgrade to chart 1.2.0

The signing key Job no longer uses the `bitnami/kubectl:latest` image. Bitnami
stopped publishing free images, and the official kubectl images have no shell.
The Job now runs both steps in the Synapse image: an init container generates
the key, and the main container stores it in the chart's Secret through the
Kubernetes API, using the Python standard library and the Job's service
account. As before, an existing key in the Secret is never replaced.

`signingkey.job.storeSecretImage.*` is ignored. Remove it from your values. It
is still accepted, so existing values files keep working. Releases that use
`signingkey.existingSecret` are not affected.

## Features

- Flexible database configurations: Supports both SQLite and external PostgreSQL.
- Persistent volume support for media storage.
- Customizable secrets management for secure deployments.
- Integration with external SMTP for email notifications.
- Health checks for liveness and readiness probes.
- Optional Ingress configuration for public access.
- Optional metrics, ServiceMonitor, and PrometheusRule resources.

## Prerequisites

- Kubernetes 1.19+
- Helm 3.7.0+
- PV provisioner for persistent volume support (if enabled)

## Install

Add the chart repository:

```shell
helm repo add schoenwald https://charts.schoenwald.aero
helm repo update schoenwald
```

Set the public server name and enable SQLite in `values.yaml`. Both database
backends are disabled by default, so the chart cannot install without a choice.
Use external PostgreSQL instead for an existing PostgreSQL installation.

```yaml
config:
  server:
    server_name: example.com
    public_baseurl: https://example.com/
sqlite:
  enabled: true
signingkey:
  job:
    enabled: true
```

```shell
helm upgrade --install matrix-synapse schoenwald/matrix-synapse \
  --namespace synapse --create-namespace -f values.yaml
```

## Configuration

### Database
Enable exactly one database backend. The chart fails to render when both or
neither are enabled.

#### SQLite

```yaml
sqlite:
  enabled: true
externalPostgresql:
  enabled: false
```
#### External PostgreSQL

Create a Secret for the database credentials in the `synapse` namespace, then
reference its keys in `values.yaml`:

```yaml
sqlite:
  enabled: false
externalPostgresql:
  enabled: true
  host: postgres.example.internal
  port: 5432
  database: synapse
  existingSecret:
    name: synapse-postgres
    keys:
      username: username
      password: password
```
### Media Store
Enable persistent storage for media:
```yaml
config:
  mediaStore:
    enable_media_repo: true
    persistence:
      enabled: true
      size: 10Gi
      accessMode: ReadWriteOnce
```
### Secrets
Secure sensitive information such as database credentials and SMTP settings using Kubernetes secrets. Reference existing secrets in your values.yaml:
```yaml
externalPostgresql:
  existingSecret:
    name: "db-credentials"
    keys:
      username: "db-username-key"
      password: "db-password-key"
```

### Registration and macaroon secrets

`registration_shared_secret` lets anyone who knows it register users,
including admins. `macaroon_secret_key` signs guest access tokens, the
unsubscribe links in notification emails and single sign-on logins in progress.
Changing it invalidates those, but not regular logins.

Synapse reads both from files under `/synapse/secret-files`
(`registration_shared_secret_path`, `macaroon_secret_key_path`). Each comes
from one of three sources:

- `config.registration.existingSecret` and
  `config.apiConfiguration.existingSecret`: a Secret you manage, for example
  with External Secrets Operator. The chart only mounts it.
- `config.registration.registration_shared_secret` and
  `config.apiConfiguration.macaroon_secret_key`: plain values. They end up in
  the chart's config Secret, in your values files and in the Helm release
  history. Prefer `existingSecret`.
- Neither: the hook Job generates a value once for a new installation and
  keeps it in `<release>-matrix-synapse-generated`. The Secret is not part of
  the Helm release, so `helm uninstall` leaves it in place.

Releases installed with chart 1.3.0 or earlier passed generated and plain
values as environment variables of the Deployment. Anyone who could read the
Deployment could read them, and the Helm release history (the
`sh.helm.release.v1.*` Secrets) still contains them after the upgrade to 1.4.0.
If people outside the operators could read Deployments in the namespace,
consider replacing the values. Old release revisions expire with Helm's
history limit (`--history-max`, 10 by default; Flux keeps 5).

### Signing key

Synapse signs federation traffic with its signing key. Other servers cache the
public key, so the key must stay the same for the lifetime of the server. The
chart offers two sources, and exactly one of them owns the key:

- `signingkey.existingSecret`: you create the Secret, for example with
  External Secrets Operator, SOPS or Sealed Secrets. The chart only mounts it
  and never changes, annotates or deletes it. This suits GitOps setups best.
- `signingkey.job.enabled`: a Job creates the key in the Secret
  `signingkey-<release>` when the release is installed. The chart never writes
  the key itself.

The Job runs on every install and upgrade and never replaces a key:

| Secret contents | What the Job does |
| --- | --- |
| A valid key | Keeps it, records its public key ID in the annotation `charts.schoenwald.aero/signing-key-id`, and marks the Secret immutable |
| A malformed key | Fails and leaves the Secret unchanged |
| No key, new installation | Generates a key and marks the Secret immutable |
| No key, existing release | Fails. Restore the key from a backup |

The Job treats a release as existing when Helm reports an upgrade, or when the
Synapse Deployment is more than two minutes older than the Secret. The second
check covers Argo CD, which renders every sync as an installation, and a
Secret that was deleted and recreated. To read the Deployment, the Job's Role
has `get` on that one Deployment.

Set `signingkey.job.allowGenerateOnUpgrade: true` once only for a release
that never had a key. Remove it afterwards.

`immutable: true` protects the key from changes, not from deletion. Anyone who
may delete Secrets in the namespace can still delete it, for example with
`kubectl delete`, an Argo CD sync with `Force=true`, or a namespace deletion.
The Job then refuses to generate a new key, and Synapse cannot start until you
restore the key. Restrict delete permissions on Secrets and keep a backup.

The Secret has `helm.sh/resource-policy: keep`, so `helm uninstall` leaves it
in place, and a reinstall with the same release name uses the same key.

Back up the key after the first installation:

```shell
kubectl --namespace synapse get secret signingkey-matrix-synapse --output yaml \
  > signingkey-backup.yaml
```

Store the file like any other private key. To restore it, delete the Secret if
it still exists, remove `metadata.resourceVersion`, `metadata.uid` and
`metadata.creationTimestamp` from the file, create the Secret from it, and run
the upgrade or sync again. Delete a failed signing key Job first if it is still
present, so a new Job runs.

To replace the key on purpose, back up the old Secret, delete it, and create it
with the new key, without the two `charts.schoenwald.aero/signing-*`
annotations. The next Job run records and protects the new key. Publish the old
public key through Synapse's `old_signing_keys` option, for example with
`extraConfig`, so other servers can still verify older events.

## Register the first user

Run the registration command in the Synapse deployment:

```shell
kubectl --namespace synapse exec -it deployment/matrix-synapse -- \
  register_new_matrix_user http://localhost:8008 \
  -c /synapse/config/homeserver.yaml \
  -c /synapse/config/conf.d/secrets.yaml
```

## Argo CD

Since chart 1.3.0 the chart renders no signing key data when it cannot read
the cluster, which is the case in Argo CD, and the Job protects the stored key
with `immutable: true`. New installations need no `ignoreDifferences` entry.

Keep the entry below while you upgrade a release that was installed with chart
1.2.0 or earlier, so the first sync with 1.3.0 does not apply the old empty
value. You can remove it afterwards:

```yaml
spec:
  ignoreDifferences:
    - group: ""
      kind: Secret
      name: signingkey-matrix-synapse
      jsonPointers:
        - /data
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
      - RespectIgnoreDifferences=true
```

Avoid `Force=true` for this Application: it deletes and recreates resources
that fail to apply, including the signing key Secret.

## Parameters

### Synapse Image

| Name               | Description                                     | Value                |
| ------------------ | ----------------------------------------------- | -------------------- |
| `image.registry`   | Global Docker image registry                    | `ghcr.io`            |
| `image.repository` | Global Docker registry secret names as an array | `element-hq/synapse` |
| `image.pullPolicy` | default image pullPolicy                        | `IfNotPresent`       |
| `image.tag`        | default image tag                               | `""`                 |

### Synapse Config

| Name                                                                 | Description                                                                                                                                                                                        | Value           |
| -------------------------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------- |
| `config.server.server_name`                                          | This sets the public-facing domain of the server e.g. matrix.org or localhost:8080.                                                                                                                | `""`            |
| `config.server.public_baseurl`                                       | The public-facing base URL that clients use to access this Homeserver (not including _matrix/...). This is the same URL a user might enter into the 'Custom Homeserver URL' field on their client. | `""`            |
| `config.server.web_client_location`                                  | The absolute URL to the web client which / will redirect to. Defaults to none.                                                                                                                     | `""`            |
| `config.server.serve_server_wellknown`                               | By default, other servers will try to reach our server on port 8448, which can be inconvenient in some environments.                                                                               | `false`         |
| `config.server.email.enabled`                                        | Enabled the rendering of the emailconfig                                                                                                                                                           | `false`         |
| `config.server.email.smtp_host`                                      | The hostname of the outgoing SMTP server to use.                                                                                                                                                   | `""`            |
| `config.server.email.smtp_port`                                      | The port on the mail server for outgoing SMTP.                                                                                                                                                     | `""`            |
| `config.server.email.smtp_user`                                      | Username for authentication to the SMTP server                                                                                                                                                     | `""`            |
| `config.server.email.smtp_pass`                                      | password for authentication to the SMTP server                                                                                                                                                     | `""`            |
| `config.server.email.existingSecret.name`                            | the name for the SMTP Secret Configuration                                                                                                                                                         | `""`            |
| `config.server.email.existingSecret.keys.smtp_host`                  | The secret key of the smtp_host overrides smtp_host.                                                                                                                                               | `""`            |
| `config.server.email.existingSecret.keys.smtp_port`                  | The secret key of the smtp_port overrides smtp_port.                                                                                                                                               | `""`            |
| `config.server.email.existingSecret.keys.smtp_user`                  | The secret key of the smtp_user overrides smtp_user.                                                                                                                                               | `""`            |
| `config.server.email.existingSecret.keys.smtp_pass`                  | The secret key of the smtp_pass overrides smtp_pass.                                                                                                                                               | `""`            |
| `config.server.email.force_tls`                                      | By default, Synapse connects over plain text and then optionally upgrades to TLS via STARTTLS.                                                                                                     | `""`            |
| `config.server.email.require_transport_security`                     | Set to true to require TLS transport security for SMTP.                                                                                                                                            | `""`            |
| `config.server.email.enable_tls`                                     | By default, if the server supports TLS, it will be used, and the server must present a certificate that is valid for 'smtp_host'.                                                                  | `""`            |
| `config.server.email.notif_from`                                     | defines the "From" address to use when sending emails. It must be set if email sending is enabled.                                                                                                 | `""`            |
| `config.server.email.enable_notifs`                                  | Set to true to allow users to receive e-mail notifications.                                                                                                                                        | `""`            |
| `config.server.email.client_base_url`                                | Custom URL for client links within the email notifications.                                                                                                                                        | `""`            |
| `config.mediaStore.enable_media_repo`                                | Enable the media store service in the Synapse master. Defaults to true.                                                                                                                            | `true`          |
| `config.mediaStore.persistence.enabled`                              | Enable persistence mediaStore, if false refers to emptyDir (not recommendet).                                                                                                                      | `true`          |
| `config.mediaStore.persistence.size`                                 | Defines the Size of Peristant volume for Media.                                                                                                                                                    | `2Gi`           |
| `config.mediaStore.persistence.accessMode`                           | Enable persistence for SQLite data.                                                                                                                                                                | `ReadWriteOnce` |
| `config.mediaStore.persistence.storageClassName`                     | If empty uses the default storageClass.                                                                                                                                                            | `""`            |
| `config.metrics.enable_metrics`                                      | Set to true to enable collection and rendering of performance metrics. Defaults to false.                                                                                                          | `false`         |
| `config.metrics.report_stats`                                        | Whether or not to report homeserver usage statistics. This is originally set when generating the config.                                                                                           | `false`         |
| `config.metrics.serviceMonitor.enabled`                              | If the serviceMonitor should be deployed.                                                                                                                                                          | `false`         |
| `config.metrics.prometheusRule.enabled`                              | If the PrometheusRule should be deployed.                                                                                                                                                          | `false`         |
| `config.metrics.prometheusRule.rules`                                | Prometheus Rules to deploy.                                                                                                                                                                        | `[]`            |
| `config.registration.enable_registration`                            | Enable registration for new users. Defaults to false.                                                                                                                                              | `false`         |
| `config.registration.enable_registration_without_verification`       | Enable registration without email or captcha verification.                                                                                                                                         | `false`         |
| `config.registration.registration_shared_secret`                     | Enable registration without email or captcha verification.                                                                                                                                         | `""`            |
| `config.registration.existingSecret.name`                            | Enable registration without email or captcha verification.                                                                                                                                         | `""`            |
| `config.registration.existingSecret.keys.registration_shared_secret` | Enable registration without email or captcha verification.                                                                                                                                         | `""`            |
| `config.apiConfiguration.macaroon_secret_key`                        | A secret which is used to sign access token for guest users, short-term login token used during SSO logins (OIDC or SAML2) and token used for unsubscribing from email notifications.              | `""`            |
| `config.apiConfiguration.existingSecret.name`                        |                                                                                                                                                                                                    | `""`            |
| `config.apiConfiguration.existingSecret.keys.macaroon_secret_key`    |                                                                                                                                                                                                    | `""`            |
| `config.signingKeys.trusted_key_servers`                             | The trusted servers to download signing keys from.                                                                                                                                                 | `[]`            |
| `config.signingKeys.suppress_key_server_warning`                     | Set the following to true to disable the warning that is emitted when the trusted_key_servers include 'matrix.org'.                                                                                | `false`         |
| `config.oidc_providers_enabled`                                      | Enables an OIDC Providor config [#synapse-oidc-config](synapse-oidc-config)                                                                                                                        | `false`         |
| `config.oidc_providers`                                              | Configures an OIDC Providor [#synapse-oidc-config](synapse-oidc-config)                                                                                                                            | `[]`            |
| `extraListeners`                                                     | Configure Extra listeners if needed.                                                                                                                                                               | `[]`            |
| `extraConfig`                                                        | Provide custom Synapse configurations in this section.                                                                                                                                             | `{}`            |
| `extraCommands`                                                      | Extra commands to run when starting Synapse                                                                                                                                                        | `[]`            |

### Synapse Log Config

| Name                             | Description                             | Value   |
| -------------------------------- | --------------------------------------- | ------- |
| `logConfig.useStructuredLogging` | If Synapseshould use structured logging | `false` |
| `logConfig.logLevel`             | The Loglevel of Synapse                 | `INFO`  |
| `logConfig.extraLoggers`         | Configure extra loggers                 | `{}`    |

### Synapse Database Configuration

| Name                                              | Description                                                                        | Value                                     |
| ------------------------------------------------- | ---------------------------------------------------------------------------------- | ----------------------------------------- |
| `sqlite.enabled`                                  | Enable SQLite as the database backend.                                             | `false`                                   |
| `sqlite.persistence.enabled`                      | Enable persistence for SQLite data, if false refers to emptyDir (not recommendet). | `true`                                    |
| `sqlite.persistence.size`                         | Persistent Volume size for SQLite data.                                            | `2Gi`                                     |
| `sqlite.persistence.accessMode`                   | Access mode for the Persistent Volume.                                             | `ReadWriteOnce`                           |
| `sqlite.persistence.storageClassName`             | If empty uses the default storageClass.                                            | `""`                                      |
| `externalPostgresql.enabled`                      | Enable external PostgreSQL as the database backend.                                | `false`                                   |
| `externalPostgresql.host`                         | Hostname of the external PostgreSQL database.                                      | `postgresql.postgresql.svc.cluster.local` |
| `externalPostgresql.port`                         | Port for the external PostgreSQL database.                                         | `5432`                                    |
| `externalPostgresql.database`                     | Name of the database to use.                                                       | `synapse`                                 |
| `externalPostgresql.username`                     | Username of the database to use.                                                   | `""`                                      |
| `externalPostgresql.password`                     | Password of the database to use.                                                   | `""`                                      |
| `externalPostgresql.existingSecret.name`          | Name of an existing Kubernetes secret containing database credentials.             | `""`                                      |
| `externalPostgresql.existingSecret.keys.host`     | Key for the host in the existing secret.                                           | `""`                                      |
| `externalPostgresql.existingSecret.keys.port`     | Key for the port in the existing secret.                                           | `""`                                      |
| `externalPostgresql.existingSecret.keys.database` | Key for the port in the existing secret.                                           | `""`                                      |
| `externalPostgresql.existingSecret.keys.username` | Key for the username in the existing secret.                                       | `""`                                      |
| `externalPostgresql.existingSecret.keys.password` | Key for the password in the existing secret.                                       | `""`                                      |

### Redis/Dragonfly WiP Don't USE right NOW!

| Name                | Description                                                  | Value   |
| ------------------- | ------------------------------------------------------------ | ------- |
| `dragonfly.enabled` | Enables Deployment of dragonflyDB as Redis replacement [WiP] | `false` |

### General

| Name                                | Description                                                                                                                      | Value       |
| ----------------------------------- | -------------------------------------------------------------------------------------------------------------------------------- | ----------- |
| `imagePullSecrets`                  | Global registry secret names as an array                                                                                         | `[]`        |
| `nameOverride`                      | String to partially override common.names.fullname                                                                               | `""`        |
| `fullnameOverride`                  | String to fully override common.names.fullname                                                                                   | `""`        |
| `serviceAccount.create`             | Specifies whether a ServiceAccount should be created                                                                             | `true`      |
| `serviceAccount.automount`          | Automount service account token for the server service account                                                                   | `false`     |
| `serviceAccount.annotations`        | Additional custom annotations for the ServiceAccount                                                                             | `{}`        |
| `serviceAccount.name`               | The name of the ServiceAccount to use.                                                                                           | `""`        |
| `podAnnotations`                    | Annotations for pods                                                                                                             | `{}`        |
| `podLabels`                         | Labels for pods                                                                                                                  | `{}`        |
| `podSecurityContext.fsGroup`        | Set pod's Security Context fsGroup                                                                                               | `1000`      |
| `podSecurityContext.runAsGroup`     | Set pod's Security Context runAsGroup                                                                                            | `1000`      |
| `podSecurityContext.runAsUser`      | Set pod's Security Context runAsUser                                                                                             | `1000`      |
| `securityContext.capabilities.drop` | List of capabilities to be dropped                                                                                               | `["ALL"]`   |
| `securityContext.runAsNonRoot`      | Set containers Security Context runAsNonRoot                                                                                     | `true`      |
| `securityContext.runAsUser`         | Set containers Security Context runAsUser                                                                                        | `1000`      |
| `service.type`                      | Sets the Service Type.                                                                                                           | `ClusterIP` |
| `service.port`                      | Sets the Service port.                                                                                                           | `8008`      |
| `ingress.enabled`                   | Enable ingress record generation for Keycloak                                                                                    | `false`     |
| `ingress.className`                 | IngressClass that will be be used to implement the Ingress (Kubernetes 1.18+)                                                    | `""`        |
| `ingress.annotations`               | Additional annotations for the Ingress resource. To enable certificate autogeneration, place here your cert-manager annotations. | `{}`        |
| `ingress.tls`                       | Enable TLS configuration for the hostname defined at ingress.hostname parameter                                                  | `[]`        |
| `resources`                         | Set container requests and limits for different resources like CPU or memory (essential for production workloads) 	{}            | `{}`        |

### Synapse signing Key config

| Name                                    | Description                                                                                                                                                                                | Value   |
| --------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ | ------- |
| `signingkey.job.enabled`                | Run a Job that generates a signing key and stores it in the chart's Secret if that Secret holds no key yet. The Job uses the Synapse image for both steps                                  | `false` |
| `signingkey.job.allowGenerateOnUpgrade` | Let the Job generate a key for an existing release whose Secret holds none. Only for a server that never had a key: a new key changes its federation identity. Set it once, then remove it | `false` |
| `signingkey.existingSecret`             | The Secret of the SinginKey if Exists                                                                                                                                                      | `""`    |
| `signingkey.existingSecretKey`          | The Secret Key of the SinginKey where the key is stored                                                                                                                                    | `""`    |
| `signingkey.resources`                  | Resources of the SigningKeyJob Containers                                                                                                                                                  | `{}`    |

### Generated secrets

| Name                                | Description                                                                                                                                                                                                                                           | Value   |
| ----------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------- |
| `secretsJob.allowGenerateOnUpgrade` | Let the Job generate a value for an existing release when it cannot copy the current one, for example after switching away from an existingSecret. A new macaroon_secret_key invalidates guest sessions, unsubscribe links and SSO logins in progress | `false` |
| `secretsJob.resources`              | Resources of the secrets Job container                                                                                                                                                                                                                | `{}`    |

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

## Synapse OIDC Config

Set `config.oidc_providers_enabled` and define at least one provider in
`config.oidc_providers` to enable OIDC authentication.

### Prerequisites
Before enabling OIDC authentication, ensure the following:

- You have a running Synapse instance deployed using Helm.
- Your OIDC provider (e.g., Zitadel, Keycloak) is properly configured.
- A Kubernetes Secret exists to securely store the client_id and client_secret for OIDC authentication.

### Create the provider Secret

Create files containing the client ID and secret, then create the Secret in the
same namespace as Synapse:

```shell
kubectl --namespace synapse create secret generic oauth-provider1-secret \
  --from-file=clientId=./client-id \
  --from-file=clientSecret=./client-secret
```

### Configure the provider

```yaml
config:
  oidc_providers_enabled: true
  oidc_providers:
    - idp_id: zitadel
      idp_name: zitadel
      discover: true
      issuer: "https://auth.example.com/"
      scopes:
        - "openid"
        - "profile"
        - "email"
      allow_existing_users: true
      user_mapping_provider:
        config:
          localpart_template: "{{ user.preferred_username }}"
          display_name_template: "{{ user.preferred_username }}"
      existingSecretName: "oauth-provider1-secret"
      extra_oidc_provider_config: {}
```
| Parameter                  | Description                                                                                                                                                       |
|----------------------------|-------------------------------------------------------------------------------------------------------------------------------------------------------------------|
| oidc_providers_enabled     | Enables OIDC authentication in Synapse.                                                                                                                           |
| oidc_providers             | Defines a list of OIDC providers for authentication.                                                                                                              |
| idp_id                     | Unique identifier for the OIDC provider (e.g., zitadel).                                                                                                          |
| idp_name                   | Display name for the provider in Synapse.                                                                                                                         |
| discover                   | If true, Synapse will use discovery (.well-known/openid-configuration) for OIDC settings.                                                                         |
| issuer                     | The OIDC provider’s issuer URL (replace with your actual OIDC provider URL).                                                                                      |
| scopes                     | list of scopes to request. This should normally include the "openid" scope                                                                                        |
| allow_existing_users       | set to true to allow a user logging in via OIDC to match a pre-existing account instead of failing. This could be used if switching from password logins to OIDC. |
| existingSecretName         | The name of the Kubernetes Secret storing the client_id and client_secret.                                                                                        |
| extra_oidc_provider_config | Allows additional OIDC provider-specific configurations if needed.                                                                                                |

### OIDC Callback URL
Once deployed, you need to configure your OIDC provider (e.g., Zitadel, Keycloak) to allow authentication callbacks from Synapse.

Use the following callback URL format:
```shell
https://<your-synapse-domain>/_synapse/client/oidc/callback
```
For example:
```shell
https://auth.your-synapse.com/_synapse/client/oidc/callback
```
Make sure to update the redirect URIs in your OIDC provider’s settings to match this format.
