#!/bin/sh

# FRR-1: Restore interface addresses
ip addr replace 10.0.12.1/30 dev eth0
ip addr replace 10.0.14.1/30 dev eth1

ip link set eth0 up
ip link set eth1 up

# Restore locally originated prefixes
ip route replace blackhole 10.10.0.0/24
ip route replace blackhole 10.11.0.0/24

echo "FRR-1 Linux network settings restored"
ip -br addr