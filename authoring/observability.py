def simple_pod(ns, name, image, ports, *, command_line=None, args=None, config=None, env=None):
    container = {"name": name, "image": image, "ports": [{"containerPort": port} for port in ports]}
    spec = {"containers": [container]}
    if command_line:
        container["command"] = command_line
    if args:
        container["args"] = args
    if env:
        container["env"] = [{"name": key, "value": value} for key, value in env.items()]
    if config:
        spec["volumes"] = [{"name": "config", "configMap": {"name": config}}]
        container["volumeMounts"] = [{"name": "config", "mountPath": "/fixture", "readOnly": True}]
    resource = obj("v1", "Pod", name, ns, spec=spec)
    resource["metadata"]["labels"] = {"app": name}
    apply(resource)

def setup_metrics(ns):
    namespace(ns)
    metrics = ('# TYPE edge_request_duration_seconds gauge\n'
               'edge_request_duration_seconds{backend="routing"} 0.081\n'
               'edge_request_duration_seconds{backend="settlement"} 0.642\n'
               'edge_request_duration_seconds{backend="reporting"} 0.193\n')
    if PREFIX == "mock":
        metrics = metrics.replace("0.081", "0.781")
    apply(obj("v1", "ConfigMap", "fixtures", ns, data={"metrics": metrics,
        "prometheus.yml": "global:\n  scrape_interval: 3s\nscrape_configs:\n"
                          "  - job_name: edge\n    fallback_scrape_protocol: PrometheusText0.0.4\n    static_configs:\n      - targets: ['exporter:8080']\n"}))
    simple_pod(ns, "exporter", BUSYBOX, [8080], command_line=["httpd", "-f", "-p", "8080", "-h", "/fixture"],
               config="fixtures")
    svc(ns, "exporter", selector="exporter", port=8080)
    simple_pod(ns, "prometheus", "prom/prometheus:v3.5.0", [9090],
               args=["--config.file=/fixture/prometheus.yml", "--storage.tsdb.path=/prometheus"],
               config="fixtures")
    svc(ns, "prometheus", selector="prometheus", port=9090, target=9090)
    probe(ns)
    ready(ns)

def check_metrics(ns):
    backend, seconds = read_answer_lines(ns, 2)
    wanted = ("routing", 0.781) if PREFIX == "mock" else ("settlement", 0.642)
    assert (backend, float(seconds)) == wanted, "Report the maximum and its backend."

def setup_trace(ns):
    namespace(ns)
    simple_pod(ns, "jaeger", "jaegertracing/all-in-one:1.76.0", [16686, 9411],
               env={"COLLECTOR_ZIPKIN_HOST_PORT": ":9411"})
    svc(ns, "jaeger", selector="jaeger", port=16686, target=16686)
    svc(ns, "collector", selector="jaeger", port=9411, target=9411)
    probe(ns)
    ready(ns)
    durations = [18000, 380000, 70000] if PREFIX == "mock" else [18000, 38000, 490000]
    start = time.time_ns() // 1000
    trace_id = "5a99ee08123456a1"
    spans = []
    for index, (service, name, duration) in enumerate(zip(
            ("edge", "pricing", "billing"), ("POST /submit", "resolve-quote", "commit-ledger"), durations), 1):
        spans.append({"traceId": trace_id, "id": f"{index:016x}", "name": name,
                      "timestamp": start + (index - 1) * 10000, "duration": duration,
                      "localEndpoint": {"serviceName": service}})
        if index > 1:
            spans[-1]["parentId"] = "0000000000000001"
    # The span for the ingress request encloses the backend work.
    spans[0]["duration"] = 620000
    poll(lambda: run(ns, "wget", "-qO-", "-T", "2", "--header", "Content-Type: application/json",
                     f"--post-data={json.dumps(spans)}", "http://collector:9411/api/v2/spans"), 45)

def check_trace(ns):
    service, operation, microseconds = read_answer_lines(ns, 3)
    wanted = ("pricing", "resolve-quote", 380000) if PREFIX == "mock" else ("billing", "commit-ledger", 490000)
    assert (service, operation, int(microseconds)) == wanted, "Report the longest non-root span."

def setup_logs(ns):
    namespace(ns)
    good = 'edge request_id=r887 route=orders status=200 upstream=10.10.0.18:8080 detail=ok'
    issue = ('edge request_id=r888 route=orders status=503 upstream=none detail=no_healthy_upstream'
             if PREFIX == "mock" else 'edge request_id=r888 route=orders status=504 upstream=10.10.0.42:8080 detail=upstream_timeout')
    simple_pod(ns, "proxy", BUSYBOX, [], command_line=[
        "sh", "-ec", f"printf '%s\\n' '{good}' '{issue}'; sleep 86400"])
    ready(ns)

def check_logs(ns):
    request_id, status, detail = read_answer_lines(ns, 3)
    wanted = (503, "no_healthy_upstream") if PREFIX == "mock" else (504, "upstream_timeout")
    assert (request_id, int(status), detail) == ("r888", *wanted), "Report the values from the requested log entry."
