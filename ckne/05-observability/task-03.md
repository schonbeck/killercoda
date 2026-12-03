Find the edge proxy log entry for request `r888` in namespace `lablogs`.

Save the answer in `~/ckne/lablogs.txt` as plain text with one value per line in the order shown. Replace each placeholder, including the angle brackets, with the value you found.

```text
<request-id>
<http-status-code-as-an-integer>
<detail-value>
```

<details>
<summary>Theory</summary>

An access log records what a proxy observed while handling a request. A request ID can connect related log entries, the status code records the HTTP outcome, and a detail field can explain how the proxy reached that outcome.

</details>

<details>
<summary>Guidance and verification</summary>

Inspect `kubectl -n lablogs logs proxy`. Filter on the request ID before copying the status and detail to the answer file.

[Reference](https://kubernetes.io/docs/concepts/cluster-administration/logging/)

</details>
