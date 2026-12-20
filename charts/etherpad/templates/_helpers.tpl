{{/*
Expand the name of the chart.
*/}}
{{- define "etherpad.name" -}}
{{- default .Chart.Name .Values.nameOverride | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Create a default fully qualified app name.
We truncate at 63 chars because some Kubernetes name fields are limited to this (by the DNS naming spec).
If release name contains chart name it will be used as a full name.
*/}}
{{- define "etherpad.fullname" -}}
{{- if .Values.fullnameOverride }}
{{- .Values.fullnameOverride | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- $name := default .Chart.Name .Values.nameOverride }}
{{- if contains $name .Release.Name }}
{{- .Release.Name | trunc 63 | trimSuffix "-" }}
{{- else }}
{{- printf "%s-%s" .Release.Name $name | trunc 63 | trimSuffix "-" }}
{{- end }}
{{- end }}
{{- end }}

{{/*
Create chart name and version as used by the chart label.
*/}}
{{- define "etherpad.chart" -}}
{{- printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" | trunc 63 | trimSuffix "-" }}
{{- end }}

{{/*
Common labels
*/}}
{{- define "etherpad.labels" -}}
helm.sh/chart: {{ include "etherpad.chart" . }}
{{ include "etherpad.selectorLabels" . }}
{{- if .Chart.AppVersion }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
{{- end }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
{{- end }}

{{/*
Selector labels
*/}}
{{- define "etherpad.selectorLabels" -}}
app.kubernetes.io/name: {{ include "etherpad.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end }}

{{/*
Create the name of the service account to use
*/}}
{{- define "etherpad.serviceAccountName" -}}
{{- if .Values.serviceAccount.create }}
{{- default (include "etherpad.fullname" .) .Values.serviceAccount.name }}
{{- else }}
{{- default "default" .Values.serviceAccount.name }}
{{- end }}
{{- end }}

{{/*
Stop rendering when the removed bundled PostgreSQL is still enabled. Without
this guard an upgrade would delete the old Bitnami StatefulSet and Service and
Etherpad would fall back to its ephemeral DirtyDB backend.
*/}}
{{- define "etherpad.validateRemovedPostgresql" -}}
{{- if .Values.postgresql.enabled -}}
{{- fail "postgresql.enabled=true is no longer supported: chart 0.6.0 removed the bundled Bitnami PostgreSQL subchart. Upgrading would delete its StatefulSet and Service. Stay on chart 0.5.x, dump the database with pg_dump, restore it into an external PostgreSQL (for example CloudNativePG), then set postgresql.enabled=false and configure externalPostgresql.*. See \"Migrating from the bundled PostgreSQL\" in the chart README." -}}
{{- end -}}
{{- end -}}