#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
: "${ATLAS_CONTAINER:=laureate-atlas}"
COPYFILE_DISABLE=1 tar -C data -czf - import | "${DOCKER_BIN:-docker}" exec -i "$ATLAS_CONTAINER" tar -xzf - -C /atlas
"${DOCKER_BIN:-docker}" exec "$ATLAS_CONTAINER" lgraph_import -c /atlas/import/manifest.json -d /atlas/db --generate_sst_threads 4 --read_rocksdb_threads 4
"${DOCKER_BIN:-docker}" exec -d "$ATLAS_CONTAINER" lgraph_server -c /usr/local/etc/lgraph.json --directory /atlas/db -d run
