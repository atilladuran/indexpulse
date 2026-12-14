# IndexPulse

**English** | [Türkçe](README.tr.md)

Read-only Elasticsearch index analytics, estimated document rates and SIEM capacity planning. Python standard library only.

## Architecture

```mermaid
flowchart LR
 A["Connection<br/>REST / TLS / Auth"] --> B["Discovery<br/>Cluster / Indices"] --> C["Data Engine<br/>Docs / Size / Date"] --> D["Analytics<br/>EPS / Capacity"] --> E["Reports<br/>TXT / CSV / JSON / HTML"]
 classDef input fill:#1e3a5f,stroke:#60a5fa,color:#fff;
 classDef engine fill:#134e4a,stroke:#2dd4bf,color:#fff;
 classDef output fill:#433878,stroke:#a78bfa,color:#fff;
 class A,B input;
 class C,D engine;
 class E output;
```

## Terminal preview

![Illustrative terminal output](docs/terminal-preview.svg)

Synthetic data and abbreviated layout; not a captured execution.

## Usage

```bash
git clone https://github.com/atilladuran/indexpulse.git
cd indexpulse
python3 indexpulse.py --interactive
python3 indexpulse.py --url https://localhost:9200 --pattern 'logs-*' --auth basic --username elastic --ca /path/to/http_ca.crt --retention 90 --replicas 1
python3 indexpulse.py --url http://localhost:9200 --pattern 'logs-*' --start 2026-11-01 --end 2026-11-30
python3 indexpulse.py --help
```

Use a least-privilege account with cluster monitor and index monitor permissions for selected indices. Interactive discovery additionally needs visibility into discovered indices. TLS verification is enabled; credentials require HTTPS. Basic passwords and encoded API keys can be entered through hidden prompts or INDEXPULSE_PASSWORD / INDEXPULSE_API_KEY environment variables. No credentials are written to reports. Only GET requests are used. No index settings or retention policies are changed.

## Metrics and assumptions

- Dates are extracted from the last YYYY.MM.DD or YYYY-MM-DD token in each index name. This is a naming heuristic, not an event timestamp query.
- Current UTC day is excluded by default. If included, its rate still uses a full 86400-second denominator and can underestimate activity.
- Average EPS = retained document count / (observed days × 86400). Missing dates between observed dates are reported, not treated as zero.
- CAT docs.count may include nested Lucene documents and excludes deleted documents. It is not measured ingestion or license EPS.
- Primary and total store sizes are reported separately in GiB. Provisioned capacity = average daily primary GiB × retention × (1 + replicas) / (1 - reserved free fraction).
- Planning daily EPS = maximum observed daily estimated EPS × (1 + headroom fraction). It is not an instantaneous peak or a license recommendation.
- Forecast assumes stable daily volume and replica allocation; excludes other indices, system overhead, transient merge space and node-level allocation constraints.
- Reports are disabled by default; --output-dir enables private exports. Index patterns and cluster names may be sensitive.

## Production safeguards

- Three sequential GET requests in normal mode; interactive discovery may add one. No automatic retries.
- Default socket timeout and cooperative response deadline: 15 seconds; --timeout accepts 1–60.
- Response limit: 8 MiB; index list limit: 20,000 rows. Adjust with --max-response-mib and --max-indices.
- CPU nice increased by 19; Linux address-space cap 256 MiB; per-user execution lock.
- TLS verification, redirect blocking and direct connections without environment proxies.
- No persistent application logs; optional reports capped at ten entries per destination and user. Move old reports manually.
- Client limits do not cap Elasticsearch server-side work. Use narrow index patterns; interactive discovery can be expensive. DNS and blocking socket operations can exceed the cooperative deadline. Date filters are applied locally.

## Tests

```bash
python3 -m py_compile indexpulse.py
python3 -m unittest discover -s tests -v
```

## Status

Version 1.1.0. Elasticsearch 7/8/9 compatibility is a target, not a verified claim. Live integration and runtime testing pending. HTML report is a static text summary. No license selected.

## Related tools

[SyslogRadar](https://github.com/atilladuran/syslogradar) · [SyslogPulse](https://github.com/atilladuran/syslogpulse) · [ArchiveLens](https://github.com/atilladuran/archivelens)
