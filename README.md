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

## Steps

### 1. Start the cluster

- minikube start --driver=docker --cpus=2 --memory=2200
  Creates a single-node cluster; the node is a Docker container. --driver=docker runs the node as a container, --cpus and --memory (MB) size it.
- minikube status and kubectl get nodes
  Expected: host Running, node minikube with STATUS Ready.
- To free memory when you pause: minikube stop. To remove everything: minikube delete (also deletes the data in the cluster).

### 2. ConfigMap and Secret

- kubectl apply -f manifests/configmap.yaml
  SOURCE: the YAML file. DESTINATION: the cluster (namespace default). Creates the ConfigMap notes-config.
- kubectl get configmap and kubectl describe configmap notes-config
  Expected: 3 keys (DB_HOST, DB_NAME, DB_USER) with their values.
- cp manifests/secret.example.yaml manifests/secret.yaml, then edit DB_PASSWORD in secret.yaml
  SOURCE: the example file. DESTINATION: secret.yaml, which Git ignores.
- kubectl apply -f manifests/secret.yaml
  Creates the Secret notes-secret. kubectl describe secret notes-secret shows only key names and sizes, not values.

### 3. Test pods: environment variables and mounted files

- kubectl apply -f manifests/test-pod-env.yaml
  The ConfigMap is read with envFrom. SOURCE: the ConfigMap notes-config. DESTINATION: environment variables of the process.
- kubectl exec test-pod-env -- env
  Expected: DB_HOST, DB_NAME, DB_USER with their values. Before the double dash is for kubectl, after it runs inside the container.
- kubectl apply -f manifests/test-pod-vol.yaml
  The ConfigMap is mounted as a volume. SOURCE: volumes (the ConfigMap). DESTINATION: volumeMounts, mountPath /etc/notes-config. The name in volumes and volumeMounts must match.
- kubectl exec test-pod-vol -- ls /etc/notes-config
  Expected: three files named DB_HOST, DB_NAME, DB_USER. ls shows only names; the values are the file contents.
- kubectl apply -f manifests/test-pod-secret.yaml
  The Secret is read with secretKeyRef (SOURCE: key DB_PASSWORD of notes-secret, DESTINATION: variable DB_PASSWORD) and mounted at /etc/notes-secret. In a Secret volume the field is secretName, not name.
- kubectl exec test-pod-secret -- ls /etc/notes-secret
  Expected: one file named DB_PASSWORD.

### 4. PostgreSQL with a persistent volume

- kubectl apply -f manifests/postgres-pvc.yaml
  Creates a PersistentVolumeClaim of 1Gi, access mode ReadWriteOnce. minikube provisions the real volume on the node automatically.
- kubectl get pvc and kubectl get pv
  Expected: the claim is Bound to a volume created by minikube.
- kubectl apply -f manifests/postgres-deployment.yaml
  POSTGRES_DB and POSTGRES_USER come from the ConfigMap (configMapKeyRef), POSTGRES_PASSWORD from the Secret (secretKeyRef). The data directory /var/lib/postgresql/data is the DESTINATION (volumeMounts), the claim postgres-pvc is the SOURCE (volumes, claimName).
- kubectl apply -f manifests/postgres-service.yaml
  A ClusterIP Service named notes-db, port 5432. The name must match DB_HOST in the ConfigMap.
- kubectl get pods, kubectl logs deployment/notes-db, kubectl get endpoints notes-db
  Expected: pod Running, log says the database is ready to accept connections, endpoint shows an IP:5432.
- kubectl exec deployment/notes-db -- psql -U notesuser -d notesdb -c "CREATE TABLE notes (id SERIAL PRIMARY KEY, content TEXT NOT NULL, created_at TIMESTAMP DEFAULT now());"
  Creates the table by hand, once. deployment/notes-db is the type/name notation: kubectl picks a pod of that Deployment. -U is the user, -d the database, -c runs one SQL command.
- kubectl exec deployment/notes-db -- psql -U notesuser -d notesdb -c "\dt"
  Expected: the table notes, owner notesuser.

### 5. The app image and the health check

- cd app, then: minikube image build -t notes-api-k8s:1.0 .
  Builds the image from the Dockerfile INSIDE the minikube node. SOURCE: the current directory (app/) with Dockerfile, app.py, requirements.txt. DESTINATION: the Docker runtime of the node. The node has its own runtime, so a plain docker build in Cloud Shell would not be visible to the cluster.
- minikube image ls | grep notes-api
  Expected: docker.io/library/notes-api-k8s:1.0
- kubectl apply -f manifests/app-deployment.yaml
  image must match the tag above, imagePullPolicy: Never means use the local image and do not pull. DB_HOST, DB_NAME, DB_USER come from the ConfigMap (envFrom), DB_PASSWORD from the Secret (secretKeyRef).
- kubectl apply -f manifests/app-service.yaml
  A ClusterIP Service named notes-app, port 8000 to targetPort 8000 (port is the Service side, targetPort the container side).
- kubectl port-forward service/notes-app 8080:8000
  Local tunnel, keep this terminal open. Format is local-port:target-port. In a second terminal: curl http://localhost:8080/health
  Expected: {"status":"ok"}

## Troubleshooting

- kubectl get pods: check that pods are Running. Use kubectl describe pod NAME (section Events) and kubectl logs deployment/NAME for details.
- kubectl exec test-pod-env -- env: confirm the ConfigMap values reached the container.
- kubectl exec test-pod-vol -- ls /etc/notes-config: confirm the ConfigMap keys appear as files.
- kubectl get pvc and kubectl get pv: the claim should be Bound.
- kubectl get endpoints notes-db: an address means the Service selector matches the pod; none means the labels do not match.
- DNS inside a pod failed (Temporary failure in name resolution). CoreDNS was Running and answered when queried directly at its pod IP, but a UDP socket created with connect() towards the kube-dns Service IP (10.96.0.10) timed out. Restarting kube-proxy and CoreDNS did not fix it. The root cause was not found.
- port-forward stops working when the pod is recreated. Stop the old process and start it again. If the port is busy, find the process with ps aux | grep port-forward and stop it with kill PID.
