#!/usr/bin/env bash
# Same gates as CI, on your laptop, in about fifteen seconds.
# Usage: ./validate.sh
set -euo pipefail

STRUCTURIZR_VERSION="${STRUCTURIZR_VERSION:-2025.11.09}"
CLI_DIR=".structurizr-cli"

if [ ! -x "${CLI_DIR}/structurizr.sh" ]; then
  echo "Installing Structurizr CLI ${STRUCTURIZR_VERSION}..."
  mkdir -p "${CLI_DIR}"
  curl -sSL -o /tmp/structurizr-cli.zip \
    "https://github.com/structurizr/cli/releases/download/v${STRUCTURIZR_VERSION}/structurizr-cli.zip"
  unzip -q -o /tmp/structurizr-cli.zip -d "${CLI_DIR}"
  chmod +x "${CLI_DIR}/structurizr.sh"
fi

echo "==> Parsing the model"
"./${CLI_DIR}/structurizr.sh" validate -workspace workspace.dsl

echo "==> Exporting model and diagrams"
"./${CLI_DIR}/structurizr.sh" export -workspace workspace.dsl -format json -output build
"./${CLI_DIR}/structurizr.sh" export -workspace workspace.dsl -format mermaid -output build

echo "==> Testing the rules"
( cd governance && python3 test_rules.py ../build/workspace.json )

echo "==> Enforcing architecture standards"
python3 governance/validate_architecture.py build/workspace.json

echo
echo "Diagrams and report are in ./build"
