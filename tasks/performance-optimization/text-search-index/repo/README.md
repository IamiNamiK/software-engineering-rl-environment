# searchengine

A small in-memory full-text index for service documentation.

```python
from searchengine import Document, SearchEngine

engine = SearchEngine()
engine.index([
    Document("runbook-deploy", "Deploy the service and verify the rollout"),
    Document("runbook-rollback", "Roll back the service to the previous release"),
])
engine.search("service rollout")
```
