#!/usr/bin/env bash
# Run from Cloud Shell when the team is ready to create billable resources.
set -euo pipefail
cd "$(dirname "$0")"
project="${PROJECT_ID:-bigdata-project-group08}"
region="${REGION:-asia-southeast1}"
: "${TEAM_MEMBER:?Set TEAM_MEMBER to user:email or group:email}"
[[ "$TEAM_MEMBER" =~ ^(user|group):[^[:space:]]+@[^[:space:]]+$ ]] || { echo "Invalid team principal" >&2; exit 2; }
cli=gcloud
if command -v cygpath >/dev/null && command -v gcloud.cmd >/dev/null; then
  cli=gcloud.cmd
  export MSYS2_ARG_CONV_EXCL='*'
fi
g() { "$cli" "$@" --project="$project" | tr -d '\r'; }
number=$(g projects describe "$project" --format='value(projectNumber)')
[[ "$number" =~ ^[0-9]+$ ]] || { echo "Cannot determine project number" >&2; exit 1; }
bucket="${project}-trust-workspace-v1"
repo=trust-workspace
service=trust-workspace
job=trust-workspace-worker
web_sa="trust-workspace-web@${project}.iam.gserviceaccount.com"
worker_sa="trust-workspace-job@${project}.iam.gserviceaccount.com"
g services enable run.googleapis.com cloudbuild.googleapis.com artifactregistry.googleapis.com firestore.googleapis.com storage.googleapis.com iap.googleapis.com iam.googleapis.com
g beta services identity create --service=iap.googleapis.com
for short in trust-workspace-web trust-workspace-job; do
  g iam service-accounts describe "${short}@${project}.iam.gserviceaccount.com" >/dev/null 2>&1 || g iam service-accounts create "$short"
done
g artifacts repositories describe "$repo" --location="$region" >/dev/null 2>&1 || g artifacts repositories create "$repo" --repository-format=docker --location="$region"
g storage buckets describe "gs://$bucket" >/dev/null 2>&1 || g storage buckets create "gs://$bucket" --location="$region" --uniform-bucket-level-access --public-access-prevention
owner=$(g storage buckets describe "gs://$bucket" --raw --format='value(projectNumber)')
[[ "$owner" == "$number" ]] || { echo "Check the dedicated bucket owner before proceeding" >&2; exit 1; }
g firestore databases describe --database='(default)' >/dev/null 2>&1 || g firestore databases create --location="$region" --database='(default)' --type=firestore-native
for account in "$web_sa" "$worker_sa"; do
  g projects add-iam-policy-binding "$project" --member="serviceAccount:$account" --role=roles/datastore.user --condition=None >/dev/null
  for role in roles/storage.objectViewer roles/storage.objectCreator; do
    g storage buckets add-iam-policy-binding "gs://$bucket" --member="serviceAccount:$account" --role="$role" >/dev/null
  done
done
g storage buckets add-iam-policy-binding "gs://$bucket" --member="serviceAccount:$worker_sa" --role=roles/storage.bucketViewer >/dev/null
image="${region}-docker.pkg.dev/${project}/${repo}/workspace:$(date -u +%Y%m%d%H%M%S)"
g builds submit . --tag="$image"
g run jobs deploy "$job" --image="$image" --region="$region" --service-account="$worker_sa" --tasks=1 --parallelism=1 --cpu=2 --memory=4Gi --max-retries=0 --task-timeout=3600 --args=worker.py --set-env-vars="BACKEND=gcp,RAW_BUCKET=$bucket,PROFILE_ENGINE=duckdb"
g run jobs add-iam-policy-binding "$job" --region="$region" --member="serviceAccount:$web_sa" --role=roles/run.jobsExecutorWithOverrides
audience="${IAP_AUDIENCE:-/projects/$number/locations/$region/services/$service}"
g run deploy "$service" --region="$region" --image="$image" --service-account="$web_sa" --iap --no-allow-unauthenticated --port=8080 --cpu=1 --memory=512Mi --min=0 --max=2 --set-env-vars="BACKEND=gcp,RAW_BUCKET=$bucket,WORKER_JOB=projects/$project/locations/$region/jobs/$job,IAP_AUDIENCE=$audience"
g run services add-iam-policy-binding "$service" --region="$region" --member="serviceAccount:service-${number}@gcp-sa-iap.iam.gserviceaccount.com" --role=roles/run.invoker
g iap web add-iam-policy-binding --resource-type=cloud-run --service="$service" --region="$region" --member="$TEAM_MEMBER" --role=roles/iap.httpsResourceAccessor
url=$(g run services describe "$service" --region="$region" --format='value(status.url)')
cors=$(mktemp)
trap 'rm -f "$cors"' EXIT
printf '[{"origin":["%s"],"method":["PUT"],"responseHeader":["Content-Type","Range"],"maxAgeSeconds":3600}]' "$url" > "$cors"
cors_arg="$cors"
if [[ "$cli" == gcloud.cmd ]]; then cors_arg=$(cygpath -w "$cors"); fi
g storage buckets update "gs://$bucket" --cors-file="$cors_arg"
echo "Service URL: $url"

