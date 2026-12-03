The Linux namespace `labpacketa` cannot ping `192.0.2.2` in `labpacketb`. Restore ICMP with the existing interfaces and addresses. Save the plain-text output from `tcpdump` to `~/ckne/labpacket.txt`. The output must show at least one ICMP echo request and one ICMP echo reply.

<details>
<summary>Theory</summary>

A Linux network namespace has its own interfaces, routes, and firewall rules. A virtual Ethernet pair connects two interfaces so packets sent through one arrive at the other. An ICMP ping needs an echo request and a return reply.

</details>

<details>
<summary>Guidance and verification</summary>

Check each side with `ip -n labpacketb address`. Compare traffic on the wire and the receive chain. Run `ip netns exec labpacketb iptables -L INPUT -n -v`; remove the matching ICMP DROP rule. Start `ip netns exec labpacketb timeout 10 tcpdump -ni right -c 2 icmp > ~/ckne/labpacket.txt &`, then ping from `labpacketa` after the capture starts.

[Reference](https://www.tcpdump.org/manpages/tcpdump.1.html)

</details>
