Query live Prometheus in namespace `mockmetrics`. Find the maximum value of `edge_request_duration_seconds` and its `backend` label.

Save the answer in `~/ckne/mockmetrics.txt` as plain text with one value per line in the order shown. Replace each placeholder, including the angle brackets, with the value you found.

```text
<backend-label-value>
<duration-in-seconds-as-a-number>
```

**5 points**

<details>
<summary>Theory</summary>

Prometheus represents each unique set of metric labels as a separate time series. An instant query compares values at one evaluation time. Labels identify the backend or other dimension associated with each value.

</details>
