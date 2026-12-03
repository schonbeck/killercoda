In Jaeger, inspect trace ID `5a99ee08123456a1`. Record the longest non-root span in `~/ckne/labtrace.json` with fields `service`, `operation`, and numeric `microseconds`.

<details>
<summary>Guidance and verification</summary>

Forward port 16686 of `svc/jaeger` and open the trace or get `/api/traces/5a99ee08123456a1`. Compare child spans only. Durations in the JSON are in microseconds.

[Reference](https://www.jaegertracing.io/docs/1.76/apis/)

</details>
