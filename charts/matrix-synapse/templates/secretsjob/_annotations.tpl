{{/*
The secrets Job and its RBAC run before the Deployment changes: as Helm
pre-install/pre-upgrade hooks (Helm CLI, Flux) and as PreSync hooks in Argo
CD. All of them are removed once the hook phase succeeds, so the permissions
exist only while the Job runs.
*/}}
{{- define "matrix-synapse.secretsJobAnnotations" -}}
helm.sh/hook: pre-install,pre-upgrade
helm.sh/hook-weight: {{ .weight | quote }}
helm.sh/hook-delete-policy: before-hook-creation,hook-succeeded
argocd.argoproj.io/hook: PreSync
argocd.argoproj.io/sync-wave: {{ .weight | quote }}
argocd.argoproj.io/hook-delete-policy: BeforeHookCreation,HookSucceeded
{{- end -}}

{{- define "matrix-synapse.secretsJobName" -}}
{{- printf "%s-secrets" (include "matrix-synapse.fullname" .) | trunc 63 | trimSuffix "-" -}}
{{- end -}}
