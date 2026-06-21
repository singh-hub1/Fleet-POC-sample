# Automated Deployments POC — Simple Flask App

A minimal, known-working app to test Fleet Manager Automated Deployments
without fighting someone else's repo quirks.

## What's in this folder
```
app.py              - tiny Flask app, returns hostname so you can see which pod answered
requirements.txt    - just flask
Dockerfile           - builds the app
k8s/namespace.yaml   - fleet-poc-app namespace
k8s/deployment.yaml  - 2 replicas, image is a PLACEHOLDER you must edit
k8s/service.yaml     - ClusterIP service on port 80 -> 8080
fleet/deploy-fleet-poc-app-placement.yaml - ClusterResourcePlacement (PickAll)
```

## Step 1 — Push this to your own GitHub repo

```bash
cd automated-deployments-sample
git init
git add .
git commit -m "Initial commit: fleet automated deployments POC sample"
git branch -M main
# create an empty repo on github.com first, then:
git remote add origin https://github.com/<your-username>/<your-repo-name>.git
git push -u origin main
```

## Step 2 — Grant AcrPull to both member clusters

```bash
az aks update -n a0031-hcshared-aks  -g <member1-resource-group> --attach-acr <your-acr-name>
az aks update -n a0031-testfleet-aks -g <member2-resource-group> --attach-acr <your-acr-name>
```

## Step 3 — Create the staging namespace on the hub

```bash
az fleet get-credentials --resource-group $RG --name $FLEET --overwrite-existing
kubectl create namespace fleet-poc-staging
```
(This is just the staging namespace Automated Deployments writes manifests
into on the hub — separate from `fleet-poc-app`, the namespace your *app*
actually runs in once placed on members.)

## Step 4 — Azure portal: configure Automated Deployments

1. Fleet Manager resource -> **Fleet resources** -> **Automated deployments** -> **+ Create**
2. **Repository tab:**
   - Workflow name: `fleet-poc-deploy`
   - Authorize GitHub access
   - Pick **My repositories**, your new repo, branch `main`
3. **Container image tab:**
   - Select **Existing Dockerfile**
   - Dockerfile: `Dockerfile` (repo root)
   - Build context: `.` (repo root)
   - Azure Container Registry: pick yours
   - Image name: `fleet-poc-app`
4. **Kubernetes manifest tab:**
   - Select **Use existing Kubernetes manifest deployment files**
   - Manifest folder: `k8s/`
   - Namespace: `fleet-poc-staging` (the one from Step 3)
5. Review -> **Next** -> this creates federated credentials + opens a PR on your repo

## Step 5 — Fix the image placeholder BEFORE merging

In the generated PR, edit `k8s/deployment.yaml`:
```yaml
image: <YOUR_ACR_LOGIN_SERVER>/fleet-poc-app:latest
```
Replace `<YOUR_ACR_LOGIN_SERVER>` with your real ACR login server, e.g.:
```yaml
image: myregistry.azurecr.io/fleet-poc-app:latest
```
Get your login server with:
```bash
az acr show --name <your-acr-name> --query loginServer -o tsv
```

## Step 6 — Add the CRP to the workflow's manifest path

Still in the PR (or in a follow-up commit after merge), edit the generated
GitHub Action workflow file under `.github/workflows/` and find the
`DEPLOYMENT_MANIFEST_PATH` field. Add the fleet placement file:

```yaml
DEPLOYMENT_MANIFEST_PATH: |
  ./k8s
  ./fleet/deploy-fleet-poc-app-placement.yaml
```

## Step 7 — Merge the PR

This triggers the GitHub Action: builds the image, pushes to ACR, stages
manifests (including the CRP) into `fleet-poc-staging` on the hub.

## Step 8 — Verify staging on the hub

```bash
kubectl get all -n fleet-poc-staging
kubectl describe deployment fleet-poc-app -n fleet-poc-staging
```
Replicas should show `0/0` here — that's expected, nothing runs ON the hub.
Confirm the `Image:` field shows your real ACR image, not the placeholder.

## Step 9 — Verify the CRP actually placed it

```bash
kubectl get clusterresourceplacement fleet-poc-app-placement
```
Wait for `SCHEDULED=True` and `AVAILABLE=True`.

## Step 10 — Verify on both member clusters

```bash
az fleet get-credentials --resource-group $RG --name $FLEET --member a0031-hcshared-aks --overwrite-existing
kubectl get pods -n fleet-poc-app
kubectl port-forward -n fleet-poc-app svc/fleet-poc-app 8080:80 &
curl localhost:8080/

az fleet get-credentials --resource-group $RG --name $FLEET --member a0031-testfleet-aks --overwrite-existing
kubectl get pods -n fleet-poc-app
```

You should see the Flask "Hello from Fleet Manager..." response, including
the pod hostname — confirming the app is genuinely running on the member,
not just sitting staged on the hub.

## Step 11 — Test the full GitOps loop

Make a small change to `app.py` (e.g. change the greeting text), commit,
push directly to `main`. This should auto-trigger the GitHub Action again
without any manual `kubectl apply` — new image builds, pushes to ACR, and
rolls out to both clusters via the existing CRP.
