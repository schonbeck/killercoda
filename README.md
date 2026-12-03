# CKNE Practice Labs

Independent hands-on practice for the Certified Kubernetes Network Engineer exam. The GitHub repository contains the lab definitions, startup scripts, and automated checks used by Killercoda.

## Practice options

| Format | What you get |
|---|---|
| 11 guided scenarios | 24 task types across the five exam domains. Each prompt has expandable guidance, an upstream reference, and a check. |
| Full mock | 18 tasks in 120 minutes, with a score out of 100. Start the practice timer after provisioning. |
| Two shorter sections | The same mock split into two nine-task sessions, with 45 minutes for each section after setup. |

The full mock uses one disposable Kubernetes environment, with separate namespaces for most tasks. Absolute timing and scoring are practice conventions. The learner can check the elapsed time and run the grader at any point. Allow extra time for downloads and provisioning. Free Killercoda sessions have a one-hour lifetime. The full mock needs a session longer than two hours. [Killercoda environment limits](https://killercoda.com/creators#lifetimes)

## What the tasks cover

| Official domain | Mock points | Guided exercises |
|---|---:|---|
| Core infrastructure and CNI | 15 | IPAM, packet capture and iptables, Pod DNS, Cilium installation, kube-proxy replacement, secondary interfaces with Multus |
| Service networking and DNS | 25 | Service ports, EndpointSlices, readiness, CoreDNS, HTTPRoute |
| Advanced traffic management | 20 | NodePort, path and weighted routing, Cilium egress gateway, service discovery across two clusters, InferencePool wiring |
| Network security and policy | 25 | Ingress and egress NetworkPolicy, Gateway TLS with cert-manager, Istio mTLS and identity, Cilium WireGuard |
| Observability | 15 | Prometheus metrics, Jaeger spans, proxy log evidence |

The inference lab checks API configuration using CPU-only fixtures. The two-cluster lab registers endpoints manually and checks that traffic reaches both Kubernetes clusters. Both are separate guided scenarios because provisioning is heavier than for the mock.

The course uses the public [CKNE curriculum](https://training.linuxfoundation.org/certification/certified-kubernetes-network-engineer-ckne/), [exam instructions](https://docs.linuxfoundation.org/tc-docs/certification/important-instructions-ckne), and [allowed documentation list](https://docs.linuxfoundation.org/tc-docs/certification/certification-resources-allowed#certified-kubernetes-network-engineer-ckne). Public beta accounts shaped the pacing and symptom-led troubleshooting. The tasks and scoring were written for this course. [Jan-Otto Kröpke's account](https://jkroepke.de/2026/09/preparing-for-ckne-what-i-learned-from-the-beta-exam/) · [Nourhan Mohamed's account](https://www.linkedin.com/posts/nourhan-mohamed-15a610126_kubernetes-ckne-cncf-activity-7510757837862703104-NwfN)

## Creator setup

In [Creator Repository](https://killercoda.com/creator/repository), set the repository to `schonbeck/killercoda` and the branch to `main`. Add the Creator page's read-only deploy key and JSON webhook to this GitHub repository, then inspect [Creator Scenarios](https://killercoda.com/creator/scenarios). The webhook URL and secret come from the Creator page. [Killercoda's setup instructions](https://killercoda.com/creators/get-started)

## Maintainer workflow

Edit the scenario prompts and fixtures in `authoring/`. Rebuild before pushing changes. Run these commands from the repository root.

```bash
python3 authoring/build.py
python3 authoring/build.py --check
```

The check validates the scenario tree, scripts, generated files, and score distribution. Hosted verification also requires starting a fresh scenario in Killercoda, waiting for setup, and testing each check before and after the documented fix.
