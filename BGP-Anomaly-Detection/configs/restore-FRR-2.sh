#!/bin/sh

ip addr replace 10.0.12.2/30 dev eth0
ip addr replace 10.0.23.1/30 dev eth1
ip addr replace 10.0.25.1/30 dev eth2

ip link set eth0 up
ip link set eth1 up
ip link set eth2 up

echo "FRR-2 restored"
ip -br addr