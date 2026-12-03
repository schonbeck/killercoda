The Linux namespace `mockpacketa` cannot ping `192.0.2.2` in `mockpacketb`. Restore ICMP with the existing interfaces and addresses. Save the plain-text output from `tcpdump` to `~/ckne/mockpacket.txt`. The output must show at least one ICMP echo request and one ICMP echo reply.

**5 points**

<details>
<summary>Theory</summary>

A Linux network namespace has its own interfaces, routes, and firewall rules. A virtual Ethernet pair connects two interfaces so packets sent through one arrive at the other. An ICMP ping needs an echo request and a return reply.

</details>
