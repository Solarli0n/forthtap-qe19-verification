#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p dist
swiftc -O Sources/*.swift -o dist/QEInput
codesign --force --sign - dist/QEInput
codesign --verify --strict dist/QEInput
python3 -B test_dry.py
swiftc Sources/Witness.swift Tests/WitnessCheck.swift -o dist/TestWitness
./dist/TestWitness
