#!/bin/bash
set -eu
cd "$(dirname "$0")"
mkdir -p dist
swiftc Sources/Release.swift Tests/main.swift -o dist/Test
./dist/Test
swiftc -O Sources/*.swift -o dist/Undo
codesign --force --sign - dist/Undo
codesign --verify --strict dist/Undo
if ./dist/Undo /dev/null 2> bad-path.log; then exit 1; else test $? -eq 2; fi
grep -q 'expected signed-off' bad-path.log
echo 'Wrong binary rejected before any GUI call'
