#!/bin/sh

case "$1" in
  FRR-1)
    ip addr replace 10.0.12.1/30 dev eth0
    ip addr replace 10.0.14.1/30 dev eth1
    ip route replace blackhole 10.10.0.0/24
    ip route replace blackhole 10.11.0.0/24
    ;;
  FRR-2)
    ip addr replace 10.0.12.2/30 dev eth0
    ip addr replace 10.0.23.1/30 dev eth1
    ip addr replace 10.0.25.1/30 dev eth2
    ;;
  FRR-3)
    ip addr replace 10.0.23.2/30 dev eth0
    ip addr replace 10.0.34.1/30 dev eth1
    ip addr replace 10.0.35.1/30 dev eth2
    ip route replace blackhole 10.30.0.0/24
    ;;
  FRR-4)
    ip addr replace 10.0.14.2/30 dev eth0
    ip addr replace 10.0.34.2/30 dev eth1
    ;;
  FRR-5)
    ip addr replace 10.0.25.2/30 dev eth0
    ip addr replace 10.0.35.2/30 dev eth1
    ip route replace blackhole 10.50.0.0/24
    ;;
  *)
    echo "Usage: sh restore-ip.sh FRR-1|FRR-2|FRR-3|FRR-4|FRR-5"
    exit 1
    ;;
esac