From the existing Pod `probe`, make `http://stock-mockcoredns.lab.test` return the same response as `http://inventory`. Configure CoreDNS centrally and preserve Service discovery.

**5 points**

<details>
<summary>Theory</summary>

CoreDNS processes DNS queries through plugins configured in its Corefile. A DNS rewrite can map an alias to a Service name that CoreDNS already knows. The answer still needs to match what the client expects for the original query.

</details>
