{{/*
Synapse reads registration_shared_secret and macaroon_secret_key from files
(registration_shared_secret_path, macaroon_secret_key_path). Each comes from
one of three sources:

- existing:  config.*.existingSecret, mounted as it is.
- explicit:  the plain value from values.yaml, stored in the chart's config
             Secret.
- generated: neither is set. The secrets Job keeps the value in the Secret
             <fullname>-generated; see templates/secretsjob/.
*/}}
{{- define "matrix-synapse.registrationSource" -}}
{{- $existing := .Values.config.registration.existingSecret -}}
{{- if and $existing.name $existing.keys.registration_shared_secret -}}
existing
{{- else if .Values.config.registration.registration_shared_secret -}}
explicit
{{- else -}}
generated
{{- end -}}
{{- end -}}

{{- define "matrix-synapse.macaroonSource" -}}
{{- $existing := .Values.config.apiConfiguration.existingSecret -}}
{{- if and $existing.name $existing.keys.macaroon_secret_key -}}
existing
{{- else if .Values.config.apiConfiguration.macaroon_secret_key -}}
explicit
{{- else -}}
generated
{{- end -}}
{{- end -}}

{{- define "matrix-synapse.generatedSecretsName" -}}
{{- printf "%s-generated" (include "matrix-synapse.fullname" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{/* Comma-separated keys the secrets Job must provide; empty when none. */}}
{{- define "matrix-synapse.generatedSecretKeys" -}}
{{- $keys := list -}}
{{- if eq (include "matrix-synapse.registrationSource" .) "generated" -}}
{{- $keys = append $keys "registration_shared_secret" -}}
{{- end -}}
{{- if eq (include "matrix-synapse.macaroonSource" .) "generated" -}}
{{- $keys = append $keys "macaroon_secret_key" -}}
{{- end -}}
{{- join "," $keys -}}
{{- end -}}

{{/* Projected volume sources that place both secrets under /synapse/secret-files. */}}
{{- define "matrix-synapse.secretFileSources" -}}
{{- $fullName := include "matrix-synapse.fullname" . -}}
{{- $generated := include "matrix-synapse.generatedSecretsName" . -}}
{{- $registration := include "matrix-synapse.registrationSource" . -}}
{{- $macaroon := include "matrix-synapse.macaroonSource" . -}}
- secret:
    {{- if eq $registration "existing" }}
    name: {{ .Values.config.registration.existingSecret.name | quote }}
    items:
      - key: {{ .Values.config.registration.existingSecret.keys.registration_shared_secret | quote }}
        path: registration_shared_secret
    {{- else }}
    name: {{ eq $registration "explicit" | ternary $fullName $generated | quote }}
    items:
      - key: registration_shared_secret
        path: registration_shared_secret
    {{- end }}
- secret:
    {{- if eq $macaroon "existing" }}
    name: {{ .Values.config.apiConfiguration.existingSecret.name | quote }}
    items:
      - key: {{ .Values.config.apiConfiguration.existingSecret.keys.macaroon_secret_key | quote }}
        path: macaroon_secret_key
    {{- else }}
    name: {{ eq $macaroon "explicit" | ternary $fullName $generated | quote }}
    items:
      - key: macaroon_secret_key
        path: macaroon_secret_key
    {{- end }}
{{- end -}}

{{/* Placeholders in the config Secret and the environment variables that fill them. */}}
{{- define "matrix-synapse.placeholders" -}}
{{- $map := dict -}}
{{- if .Values.config.server.email.enabled -}}
{{- $_ := set $map "SMTPHOST" "SYNAPSE_SMTP_HOST" -}}
{{- $_ := set $map "SMTPPORT" "SYNAPSE_SMTP_PORT" -}}
{{- $_ := set $map "SMTPUSER" "SYNAPSE_SMTP_USER" -}}
{{- $_ := set $map "SMTPPASSWORD" "SYNAPSE_SMTP_PASS" -}}
{{- end -}}
{{- if .Values.externalPostgresql.enabled -}}
{{- $_ := set $map "POSTGRESUSER" "SYNAPSE_POSTGRES_USER" -}}
{{- $_ := set $map "POSTGRESPASSWORD" "SYNAPSE_POSTGRES_PASSWORD" -}}
{{- $_ := set $map "POSTGRESDATABASE" "SYNAPSE_POSTGRES_DATABASE" -}}
{{- $_ := set $map "POSTGRESHOST" "SYNAPSE_POSTGRES_HOST" -}}
{{- $_ := set $map "POSTGRESPORT" "SYNAPSE_POSTGRES_PORT" -}}
{{- end -}}
{{- if .Values.config.oidc_providers_enabled -}}
{{- range .Values.config.oidc_providers -}}
{{- $_ := set $map (printf "CLIENTID%s" (upper .idp_id)) (printf "OIDC_CLIENT_ID_%s" (upper .idp_id)) -}}
{{- $_ := set $map (printf "CLIENTSECRET%s" (upper .idp_id)) (printf "OIDC_CLIENT_SECRET_%s" (upper .idp_id)) -}}
{{- end -}}
{{- end -}}
{{- toJson $map -}}
{{- end -}}
