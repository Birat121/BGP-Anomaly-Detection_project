#!/bin/sh

ip addr replace 10.0.25.2/30 dev eth0
ip addr replace 10.0.35.2/30 dev eth1

ip link set eth0 up
ip link set eth1 up

ip route replace blackhole 10.50.0.0/24

echo "FRR-5 restored"
ip -br addr