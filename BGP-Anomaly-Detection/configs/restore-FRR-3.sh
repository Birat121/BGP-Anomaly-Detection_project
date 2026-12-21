#!/bin/sh

ip addr replace 10.0.23.2/30 dev eth0
ip addr replace 10.0.34.1/30 dev eth1
ip addr replace 10.0.35.1/30 dev eth2

ip link set eth0 up
ip link set eth1 up
ip link set eth2 up

ip route replace blackhole 10.30.0.0/24

echo "FRR-3 restored"
ip -br addr