{{- define "orders.labels" -}}
app.kubernetes.io/part-of: orders
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ .Chart.Name }}-{{ .Chart.Version }}
{{- end }}

{{- define "orders.selectorLabels" -}}
app.kubernetes.io/name: {{ .component }}
app.kubernetes.io/instance: {{ .root.Release.Name }}
{{- end }}

{{- define "orders.dbName" -}}{{ .Release.Name }}-db{{- end }}
{{- define "orders.mqName" -}}{{ .Release.Name }}-mq{{- end }}

{{- define "orders.image" -}}
{{ .image.repository }}:{{ required (printf "%s.image.tag is required" .component) .image.tag }}
{{- end }}

{{- define "orders.podSecurityContext" -}}
runAsNonRoot: true
runAsUser: 10001
runAsGroup: 10001
seccompProfile:
  type: RuntimeDefault
{{- end }}

{{- define "orders.containerSecurityContext" -}}
allowPrivilegeEscalation: false
readOnlyRootFilesystem: true
capabilities:
  drop: ["ALL"]
{{- end }}

{{- define "orders.connectionEnv" -}}
- name: DATABASE_URL
  valueFrom:
    secretKeyRef:
      name: {{ include "orders.dbName" . }}-app
      key: uri
- name: RABBITMQ_HOST
  valueFrom:
    secretKeyRef:
      name: {{ include "orders.mqName" . }}-default-user
      key: host
- name: RABBITMQ_PORT
  valueFrom:
    secretKeyRef:
      name: {{ include "orders.mqName" . }}-default-user
      key: port
- name: RABBITMQ_USERNAME
  valueFrom:
    secretKeyRef:
      name: {{ include "orders.mqName" . }}-default-user
      key: username
- name: RABBITMQ_PASSWORD
  valueFrom:
    secretKeyRef:
      name: {{ include "orders.mqName" . }}-default-user
      key: password
- name: QUEUE_NAME
  value: {{ .Values.queue.name | quote }}
{{- end }}
