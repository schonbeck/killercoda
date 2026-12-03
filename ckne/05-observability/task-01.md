Query live Prometheus in namespace `labmetrics`. Find the maximum value of `edge_request_duration_seconds` and its `backend` label.

Save the answer in `~/ckne/labmetrics.txt` as plain text with one value per line in the order shown. Replace each placeholder, including the angle brackets, with the value you found.

```text
<backend-label-value>
<duration-in-seconds-as-a-number>
```

<details>
<summary>Guidance and verification</summary>

From the host, forward port 9090 of `svc/prometheus`. Query the Prometheus UI or API with `topk(1, edge_request_duration_seconds)` and record the label and sample value.

[Reference](https://prometheus.io/docs/prometheus/latest/querying/basics/)

</details>
