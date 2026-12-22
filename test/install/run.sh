#!/bin/sh
# Runs install.sh in a fresh container of each Linux distribution it was tested on: as root, as a
# normal user, and - where there is apt, dnf or zypper - as a user sudo lets in without a
# password. Needs docker and the network; installs from the real release and pkg.dmarts.app.
#
#     sh test/install/run.sh > test/install/results.txt
#
# Each case prints one line: the exit status, the way the script took, and where a new login
# shell finds shint. The images it pulled stay behind: `docker rmi` them when done.
set -u
cd "$(dirname "$0")" || exit 1
IMAGES=${IMAGES:-"debian:12 debian:13 ubuntu:22.04 ubuntu:24.04 fedora:latest rockylinux:9 almalinux:9 quay.io/centos/centos:stream9 oraclelinux:8 oraclelinux:9 registry.access.redhat.com/ubi9/ubi amazonlinux:2023 opensuse/leap:15.6 opensuse/tumbleweed alpine:latest archlinux:latest"}
for img in $IMAGES; do
  docker run --rm -i -v "$PWD/in-container.sh:/in-container.sh:ro" "$img" sh /in-container.sh "$img" < ../../install.sh 2>/dev/null
done
