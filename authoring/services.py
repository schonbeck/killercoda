def gateway_resource(ns, *, tls=False):
    listener = {"name": "https" if tls else "http", "port": 443 if tls else 80,
                "protocol": "HTTPS" if tls else "HTTP", "hostname": f"{ns}.lab.test"}
    if tls:
        listener["tls"] = {"mode": "Terminate", "certificateRefs": [{"name": "gateway-tls"}]}
    apply(obj(f"{APP_GROUP}/v1", "Gateway", "front", ns, spec={
        "gatewayClassName": "istio", "listeners": [listener],
        "infrastructure": {"parametersRef": {"group": "", "kind": "ConfigMap", "name": "gateway-options"}}
    }), obj("v1", "ConfigMap", "gateway-options", ns,
           data={"service": "spec:\n  type: ClusterIP\n"}))

def route_resource(ns, refs, path="/", *, name="front"):
    rule = {"matches": [{"path": {"type": "PathPrefix", "value": path}}],
            "backendRefs": refs}
    return obj(f"{APP_GROUP}/v1", "HTTPRoute", name, ns, spec={
        "parentRefs": [{"name": "front"}], "hostnames": [f"{ns}.lab.test"], "rules": [rule]})

def gateway_request(ns, path="/", *, tls=False):
    port = 443 if tls else 80
    loopback = 18443 if tls else 18080
    url = f"{'https' if tls else 'http'}://{ns}.lab.test:{loopback}{path}"
    relay = subprocess.Popen(["kubectl", "-n", ns, "port-forward", "--address", "127.0.0.1",
                              "service/front-istio", f"{loopback}:{port}"],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        extra = ["--cacert", str(WORK / f"{ns}-ca.pem")] if tls else []
        return poll(lambda: host_request(url, "--resolve", f"{ns}.lab.test:{loopback}:127.0.0.1", *extra), 5)
    finally:
        relay.terminate()
        relay.wait(timeout=5)

def setup_route(ns):
    namespace(ns)
    web(ns, "weather", "weather-ready")
    svc(ns, "weather", selector="weather")
    gateway_resource(ns)
    target = "stale" if PREFIX == "mock" else "forecast"
    apply(route_resource(ns, [{"name": target, "port": 80}], path="/weather"))
    ready(ns)

def check_route(ns):
    assert gateway_request(ns, "/weather") == "weather-ready", "The Gateway must serve /weather."

def setup_weights(ns):
    namespace(ns)
    for name in ("stable", "canary"):
        web(ns, name, name)
        svc(ns, name, selector=name)
    gateway_resource(ns)
    apply(route_resource(ns, [{"name": "stable", "port": 80, "weight": 100},
                              {"name": "canary", "port": 80, "weight": 0}]))
    ready(ns)

def check_weights(ns):
    refs = get("httproute", "front", ns)["spec"]["rules"][0]["backendRefs"]
    weights = {ref["name"]: ref.get("weight", 1) for ref in refs}
    expected = 4 if PREFIX == "mock" else 3
    assert len(refs) == 2 and weights["canary"] > 0 and weights["stable"] == expected * weights["canary"]
    assert gateway_request(ns) in {"stable", "canary"}, "Send traffic through the Gateway."

def setup_tls(ns):
    namespace(ns)
    web(ns, "secure", "secure-ready")
    svc(ns, "secure", selector="secure")
    gateway_resource(ns, tls=True)
    apply(route_resource(ns, [{"name": "secure", "port": 80}]))
    # Keep issuance local to the sandbox. cert-manager uses this CA as an Issuer.
    ca = WORK / f"{ns}-ca.pem"
    key = STATE / f"{ns}-ca.key"
    command("openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "2",
            "-subj", "/CN=CKNE training CA", "-keyout", str(key), "-out", str(ca))
    helm("upgrade", "--install", "cert-manager", "oci://quay.io/jetstack/charts/cert-manager",
         "--version", "v1.20.4", "--namespace", "cert-manager", "--create-namespace",
         "--set", "crds.enabled=true", "--wait", "--timeout", "180s")
    k("create", "secret", "tls", "lab-ca", "--cert", str(ca), "--key", str(key), ns=ns)
    poll(lambda: apply(obj("cert-manager.io/v1", "Issuer", "lab-ca", ns, spec={
        "ca": {"secretName": "lab-ca"}})), 45)
    ready(ns)

def check_tls(ns):
    certificates = json.loads(k("get", "certificate", "-o", "json", ns=ns))["items"]
    assert any(cert["spec"]["secretName"] == "gateway-tls" and
               any(item["type"] == "Ready" and item["status"] == "True"
                   for item in cert.get("status", {}).get("conditions", [])) for cert in certificates)
    assert gateway_request(ns, tls=True) == "secure-ready", "Verify TLS trust and hostname through the Gateway."

def setup_auth(ns):
    namespace(ns, **{"istio-injection": "enabled"})
    for name in ("operator", "guest"):
        apply(obj("v1", "ServiceAccount", name, ns))
        probe(ns, name, account=name)
    web(ns, "reports", "reports-ready")
    svc(ns, "reports", selector="reports")
    ready(ns)

def check_auth(ns):
    strict = json.loads(k("get", "peerauthentication", "-o", "json", ns=ns))["items"]
    assert any(policy["spec"].get("mtls", {}).get("mode") == "STRICT" for policy in strict)
    assert wget(ns, "http://reports", pod="operator") == "reports-ready", "Preserve the operator's access."
    # Inspect the HTTP reply. A general timeout or broken workload is not a pass.
    reply = run(ns, "sh", "-c", "wget -SO- -T 3 http://reports 2>&1 || true", pod="guest")
    assert re.search(r"HTTP/\S+ 403\b", reply), "The guest must receive HTTP 403."

def setup_l7(ns):
    namespace(ns)
    web(ns, "manual", "runbook")
    svc(ns, "manual", selector="manual")
    gateway_resource(ns)
    apply(route_resource(ns, [{"name": "manual", "port": 80}], path="/old"))
    ready(ns)

def check_l7(ns):
    assert gateway_request(ns, "/reference") == "runbook"
    route = get("httproute", "front", ns)
    assert all(match["path"]["value"] != "/old" for rule in route["spec"]["rules"] for match in rule["matches"])

def setup_egress_policy(ns):
    namespace(ns)
    for target in ("registry", "sandbox"):
        web(ns, target, target)
        svc(ns, target, selector=target)
    probe(ns, "builder")
    probe(ns, "unrestricted")
    ready(ns)

def check_egress_policy(ns):
    registry = get("svc", "registry", ns)["spec"]["clusterIP"]
    sandbox = get("svc", "sandbox", ns)["spec"]["clusterIP"]
    assert wget(ns, f"http://{registry}", pod="builder") == "registry"
    assert wget(ns, f"http://{sandbox}", pod="unrestricted") == "sandbox"
    status = run(ns, "sh", "-c",
                 'wget -qO- -T 2 "http://$1" >/dev/null 2>&1; printf "%s" "$?"',
                 "check", sandbox, pod="builder")
    assert status == "1", "Block only the builder's path to sandbox."
    assert any("Egress" in policy["spec"].get("policyTypes", [])
               for policy in json.loads(k("get", "netpol", "-o", "json", ns=ns))["items"])
