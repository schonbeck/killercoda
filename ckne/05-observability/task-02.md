In Jaeger in namespace `labtrace`, inspect trace ID `5a99ee08123456a1`. Find the longest non-root span.

Save the answer in `~/ckne/labtrace.txt` as plain text with one value per line in the order shown. Replace each placeholder, including the angle brackets, with the value you found.

```text
<service-name>
<operation-name>
<duration-in-microseconds-as-an-integer>
```

<details>
<summary>Guidance and verification</summary>

Forward port 16686 of `svc/jaeger` and open the trace or get `/api/traces/5a99ee08123456a1`. Compare child spans only. The Jaeger API reports span durations in microseconds.

[Reference](https://www.jaegertracing.io/docs/1.76/apis/)

</details>
