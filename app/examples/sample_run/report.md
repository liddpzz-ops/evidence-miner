# Evidence Miner -- findings report

Iterations used: 1  
Cost units (chars fetched): 3534

## demo-idor: Evidence on IDOR / broken object level authorization in public APIs

Keywords: idor, api, authorization, object, account

### /home/hatch/workspace/goals/agentware-hackathon/files/app/examples/sample_evidence.txt
- kind: file | fetched: 2026-11-28T12:33:54+00:00 | sha256: `ec606fcd014ca0ee...` | relevance: 8.304

> This class of flaw is called IDOR, or insecure direct object reference, and in API security taxonomies it is grouped under broken object level authorization.
> IDOR and broken object level authorization remain among the most common API findings in bug bounty programs.
> The researcher verified the fix by replaying the cross-account requests, and every object from account A now returns 404 for account B.
