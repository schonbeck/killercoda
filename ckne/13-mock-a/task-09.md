In Jaeger in namespace `mocktrace`, inspect trace ID `5a99ee08123456a1`. Find the longest non-root span.

Save the answer in `~/ckne/mocktrace.txt` as plain text with one value per line in the order shown. Replace each placeholder, including the angle brackets, with the value you found.

```text
<service-name>
<operation-name>
<duration-in-microseconds-as-an-integer>
```

**5 points**

<details>
<summary>Theory</summary>

A trace groups the operations that handled one request. A span records one operation and its duration, and a parent relationship shows where the span fits in the request. The root span often covers the entire request, including time spent in child spans.

</details>
