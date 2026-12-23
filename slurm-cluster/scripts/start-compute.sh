#!/bin/bash
set -e

mkdir -p /var/spool/slurmd
chown slurm:slurm /var/spool/slurmd

mkdir -p /run/munge /var/lib/munge
chown munge:munge /run/munge /var/lib/munge
chmod 0755 /run/munge
chmod 0700 /var/lib/munge

runuser -u munge -- munged --foreground &
sleep 2

exec slurmd -D
