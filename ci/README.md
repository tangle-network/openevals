# Synthetic evaluator integrations

Both SDK suites run against the same disposable loopback service. Run the following from the repository root after installing the locked dependencies in each language directory.

```sh
python3 ci/replay.py python
python3 ci/replay.py js
```

The launcher gives the suite a fresh home and a small environment with one fake credential. It binds a random port on 127.0.0.1. Python and Node restrict outgoing connections to that peer. The prompt hub and evaluation dataset stay in memory. Neither tracing nor results upload is enabled. CI runners refuse a direct launch without the fixture.

The examples exercise message formatting, structured grading, embeddings, tool use, simulators and error handling. Each canned answer identifies a particular input. An unknown request fails the run. Add an explicit response alongside any new conversation. The examples provide no measurement of model quality. Optional external environments are unavailable in CI.

Real provider use belongs to a separate, authorized task. State what useful work the result will support and how it will be judged. Do not add provider credentials to a workflow.
