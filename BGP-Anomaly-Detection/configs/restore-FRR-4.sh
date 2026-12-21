#!/bin/sh

ip addr replace 10.0.14.2/30 dev eth0
ip addr replace 10.0.34.2/30 dev eth1

ip link set eth0 up
ip link set eth1 up

echo "FRR-4 restored"
ip -br addr