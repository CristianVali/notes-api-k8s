# notes-api-k8s

A Kubernetes practice project and personal cheat sheet. Everything is done with manifests (YAML files) applied with kubectl apply -f, on a single-node minikube cluster running in Google Cloud Shell (no cloud account, no card).

## What is in this repo

- manifests/configmap.yaml: non-secret settings (DB_HOST, DB_NAME, DB_USER).
- manifests/secret.example.yaml: example Secret. Copy it to manifests/secret.yaml and set your own password. secret.yaml is in .gitignore and is never committed.
- manifests/test-pod.yaml: minimal busybox pod.
- manifests/test-pod-env.yaml: ConfigMap read as environment variables (envFrom).
- manifests/test-pod-vol.yaml: ConfigMap mounted as files.
- manifests/test-pod-secret.yaml: Secret read as an environment variable (secretKeyRef) and mounted as a file.
- manifests/postgres-pvc.yaml, postgres-deployment.yaml, postgres-service.yaml: PostgreSQL with a persistent volume claim.
- app/, manifests/app-deployment.yaml, manifests/app-service.yaml: a small FastAPI notes API (/health, POST /notes, GET /notes) and its manifests.

## What was verified

All steps were run in Google Cloud Shell with minikube.

- ConfigMap as environment variables: the keys appeared in the container with env.
- ConfigMap as mounted files: each key appeared as a file in /etc/notes-config.
- Secret as an environment variable and as a mounted file: the same value was read both ways.
- PVC reached Bound and was mounted in the Postgres pod at /var/lib/postgresql/data.
- Postgres pod running, Service endpoint correct, table notes created with kubectl exec.
- App image built inside minikube; GET /health returned {"status":"ok"} through kubectl port-forward.

## Known limitation

The app could not reach the database in this environment (Cloud Shell with minikube, Docker driver). POST /notes returned Internal Server Error, and the app log showed: could not translate host name "notes-db" to address. The app code and manifests were not shown to work end to end.

## Troubleshooting

- kubectl get pods: check that pods are Running. Use kubectl describe pod NAME (section Events) and kubectl logs deployment/NAME for details.
- kubectl exec test-pod-env -- env: confirm the ConfigMap values reached the container.
- kubectl exec test-pod-vol -- ls /etc/notes-config: confirm the ConfigMap keys appear as files.
- kubectl get pvc and kubectl get pv: the claim should be Bound.
- kubectl get endpoints notes-db: an address means the Service selector matches the pod; none means the labels do not match.
- DNS inside a pod failed (Temporary failure in name resolution). CoreDNS was Running and answered when queried directly at its pod IP, but a UDP socket created with connect() towards the kube-dns Service IP (10.96.0.10) timed out. Restarting kube-proxy and CoreDNS did not fix it. The root cause was not found.
- port-forward stops working when the pod is recreated. Stop the old process and start it again. If the port is busy, find the process with ps aux | grep port-forward and stop it with kill PID.
