Query live Prometheus and identify the maximum value of `edge_request_duration_seconds`. Write `~/ckne/labmetrics.json` with `backend` and numeric `seconds`.

<details>
<summary>Guidance and verification</summary>

From the host, forward port 9090 of `svc/prometheus`. Query the Prometheus UI or API with `topk(1, edge_request_duration_seconds)` and record the label and sample value.

[Reference](https://prometheus.io/docs/prometheus/latest/querying/basics/)

</details>
