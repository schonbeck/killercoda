In Jaeger in namespace `labtrace`, inspect trace ID `5a99ee08123456a1`. Find the longest non-root span.

Save the answer in `~/ckne/labtrace.txt` as plain text with one value per line in the order shown. Replace each placeholder, including the angle brackets, with the value you found.

```text
<service-name>
<operation-name>
<duration-in-microseconds-as-an-integer>
```

<details>
<summary>Theory</summary>

A trace groups the operations that handled one request. A span records one operation and its duration, and a parent relationship shows where the span fits in the request. The root span often covers the entire request, including time spent in child spans.

</details>

<details>
<summary>Guidance and verification</summary>

Forward port 16686 of `svc/jaeger` and open the trace or get `/api/traces/5a99ee08123456a1`. Compare child spans only. The Jaeger API reports span durations in microseconds.

[Reference](https://www.jaegertracing.io/docs/1.76/apis/)

</details>
