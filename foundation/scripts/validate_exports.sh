#!/usr/bin/env bash
# Spec-named entry point; the implementation lives in foundation/model-training/export.
exec "$(dirname "$0")/dc" --profile tools run --rm toolchain python foundation/model-training/export/validate_exports.py "$@"
