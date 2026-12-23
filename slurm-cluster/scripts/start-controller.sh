#!/bin/bash
set -e

mkdir -p /var/spool/slurmctld
chown slurm:slurm /var/spool/slurmctld

mkdir -p /var/log/slurm
chown slurm:slurm /var/log/slurm

mkdir -p /run/munge /var/lib/munge
chown munge:munge /run/munge /var/lib/munge
chmod 0755 /run/munge
chmod 0700 /var/lib/munge

runuser -u munge -- munged --foreground &
sleep 2

exec slurmctld -D
