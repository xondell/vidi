#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO="${1:-vidi}"
OWNER_ARG="${2:-}"
DESCRIPTION="vidi — local-first AI video editor with Whisper, Gemini and FFmpeg"

MAX_RETRIES="${GITHUB_MAX_RETRIES:-5}"
RETRY_DELAY="${GITHUB_RETRY_DELAY:-3}"

die() {
  echo >&2
  echo "ERROR: $*" >&2
  exit 1
}

retry_quiet() {
  local attempt=1
  local delay="$RETRY_DELAY"

  while (( attempt <= MAX_RETRIES )); do
    if "$@"; then
      return 0
    fi

    if (( attempt == MAX_RETRIES )); then
      return 1
    fi

    echo "Temporary GitHub error. Retry ${attempt}/${MAX_RETRIES} in ${delay}s..." >&2
    sleep "$delay"
    attempt=$((attempt + 1))
    if (( delay < 15 )); then
      delay=$((delay * 2))
      (( delay > 15 )) && delay=15
    fi
  done
}

valid_owner() {
  [[ "$1" =~ ^[A-Za-z0-9]([A-Za-z0-9-]{0,37}[A-Za-z0-9])?$ ]]
}

for cmd in git gh rsync zip; do
  if ! command -v "$cmd" >/dev/null 2>&1; then
    echo "Installing missing dependency: $cmd"
    sudo apt update
    sudo apt install -y git gh rsync zip
    break
  fi
done

# OWNER resolution:
# 1. CLI argument: ./deploy_to_github.sh vidi xondell
# 2. GITHUB_OWNER env var
# 3. gh api user ONLY if API works cleanly
OWNER="${OWNER_ARG:-${GITHUB_OWNER:-}}"

if [[ -n "$OWNER" ]]; then
  valid_owner "$OWNER" || die "Invalid GitHub owner: '$OWNER'"
  echo "Using explicitly supplied GitHub owner: $OWNER"
else
  echo "Detecting GitHub account through the GitHub API..."

  TMP_OWNER="$(mktemp)"
  TMP_ERR="$(mktemp)"
  trap 'rm -f "$TMP_OWNER" "$TMP_ERR"' EXIT

  if ! retry_quiet gh api user --jq .login >"$TMP_OWNER" 2>"$TMP_ERR"; then
    cat "$TMP_ERR" >&2 || true
    echo >&2
    echo "GitHub API is unavailable right now." >&2
    echo "No repository changes were made." >&2
    echo >&2
    echo "You can bypass ONLY the username lookup by running:" >&2
    echo "  ./deploy_to_github.sh \"$REPO\" YOUR_GITHUB_USERNAME" >&2
    echo >&2
    echo "Example:" >&2
    echo "  ./deploy_to_github.sh \"$REPO\" xondell" >&2
    exit 75
  fi

  OWNER="$(tr -d '\r\n ' <"$TMP_OWNER")"
  valid_owner "$OWNER" || {
    echo "Unexpected gh output:" >&2
    cat "$TMP_OWNER" >&2 || true
    die "GitHub API did not return a valid username."
  }
fi

REPO_FULL="$OWNER/$REPO"
REPO_URL="https://github.com/$REPO_FULL"
PAGES_URL="https://${OWNER}.github.io/${REPO}/"

echo
echo "============================================="
echo "vidi deployment"
echo "GitHub account : $OWNER"
echo "Repository     : $REPO_FULL"
echo "Pages URL      : $PAGES_URL"
echo "============================================="
echo

# Always rebuild the downloadable application before publishing.
chmod +x "$ROOT/build_download.sh"
"$ROOT/build_download.sh"

# Check repository existence. 404 means it does not exist.
REPO_STATUS="$(mktemp)"
REPO_ERROR="$(mktemp)"
trap 'rm -f "$REPO_STATUS" "$REPO_ERROR"' EXIT

repo_exists="unknown"

for ((i=1; i<=MAX_RETRIES; i++)); do
  code="$(
    gh api \
      -H "Accept: application/vnd.github+json" \
      "repos/$REPO_FULL" \
      --include 2>"$REPO_ERROR" \
      | head -n 1 \
      | awk '{print $2}' || true
  )"

  if [[ "$code" == "200" ]]; then
    repo_exists="yes"
    break
  elif [[ "$code" == "404" ]]; then
    repo_exists="no"
    break
  fi

  if grep -Eqi 'HTTP 404|Not Found' "$REPO_ERROR"; then
    repo_exists="no"
    break
  fi

  echo "GitHub repository API unavailable (attempt $i/$MAX_RETRIES)." >&2

  if (( i < MAX_RETRIES )); then
    sleep "$RETRY_DELAY"
  fi
done

if [[ "$repo_exists" == "unknown" ]]; then
  cat "$REPO_ERROR" >&2 || true
  echo >&2
  echo "GitHub REST API is still unavailable." >&2
  echo "Deployment stopped BEFORE creating/changing a repository." >&2
  echo "Run the same command again when GitHub API responds." >&2
  exit 75
fi

if [[ "$repo_exists" == "no" ]]; then
  echo "Creating public repository: $REPO_FULL"

  if ! retry_quiet gh repo create "$REPO_FULL" \
      --public \
      --description "$DESCRIPTION"; then
    die "GitHub could not create the repository because its API is unavailable."
  fi
else
  echo "Repository already exists."
fi

TMP="$(mktemp -d)"
cleanup_repo() {
  rm -rf "$TMP"
}
trap cleanup_repo EXIT

echo "Cloning $REPO_FULL..."

if ! retry_quiet gh repo clone "$REPO_FULL" "$TMP/repo" -- --quiet; then
  echo "gh clone failed; trying plain HTTPS git clone..." >&2
  retry_quiet git clone "https://github.com/$REPO_FULL.git" "$TMP/repo" \
    || die "Could not clone repository."
fi

rsync -a --delete \
  --exclude ".git" \
  --exclude ".venv" \
  --exclude "__pycache__" \
  "$ROOT/" "$TMP/repo/"

cat >"$TMP/repo/site-config.js" <<EOF
window.VIDI_CONFIG = {
  repoUrl: "$REPO_URL",
  pagesUrl: "$PAGES_URL",
  downloadUrl: "./downloads/vidi-ubuntu.zip"
};
EOF

cd "$TMP/repo"

git config user.name "$(git config --global user.name || true)"
if [[ -z "$(git config user.name || true)" ]]; then
  git config user.name "$OWNER"
fi
if [[ -z "$(git config user.email || true)" ]]; then
  git config user.email "${OWNER}@users.noreply.github.com"
fi

git checkout -B main
git add -A

if git diff --cached --quiet; then
  echo "No repository content changes detected."
else
  git commit -m "Deploy vidi website and latest Ubuntu package"
  retry_quiet git push -u origin main || die "git push failed."
fi

echo "Updating GitHub repository metadata..."
retry_quiet gh api \
  --method PATCH \
  -H "Accept: application/vnd.github+json" \
  "repos/$REPO_FULL" \
  -f description="$DESCRIPTION" \
  -f homepage="$PAGES_URL" \
  >/dev/null \
  || echo "WARNING: repository metadata update failed; files are already pushed." >&2

echo "Configuring GitHub Pages..."

PAGES='{"source":{"branch":"main","path":"/"}}'

if gh api "repos/$REPO_FULL/pages" >/dev/null 2>&1; then
  printf '%s' "$PAGES" | retry_quiet gh api \
    --method PUT \
    -H "Accept: application/vnd.github+json" \
    "repos/$REPO_FULL/pages" \
    --input - \
    >/dev/null \
    || echo "WARNING: Pages update failed. Repo itself is deployed." >&2
else
  printf '%s' "$PAGES" | retry_quiet gh api \
    --method POST \
    -H "Accept: application/vnd.github+json" \
    "repos/$REPO_FULL/pages" \
    --input - \
    >/dev/null \
    || echo "WARNING: automatic Pages activation failed. Enable it in Settings → Pages." >&2
fi

echo
echo "============================================="
echo "vidi repository deployment completed"
echo
echo "Repository:"
echo "  $REPO_URL"
echo
echo "Expected Pages URL:"
echo "  $PAGES_URL"
echo
echo "Direct download:"
echo "  ${PAGES_URL}downloads/vidi-ubuntu.zip"
echo "============================================="
