The Linux namespace `labpacketa` cannot ping `192.0.2.2` in `labpacketb`. Restore ICMP with the existing interfaces and addresses. Save a text packet capture showing an echo request and reply as `~/ckne/labpacket.txt`.

<details>
<summary>Guidance and verification</summary>

Check each side with `ip -n labpacketb address`. Compare traffic on the wire and the receive chain. Run `ip netns exec labpacketb iptables -L INPUT -n -v`; remove the matching ICMP DROP rule. Start `ip netns exec labpacketb timeout 10 tcpdump -ni right -c 2 icmp > ~/ckne/labpacket.txt &`, then ping from `labpacketa` after the capture starts.

[Reference](https://www.tcpdump.org/manpages/tcpdump.1.html)

</details>
