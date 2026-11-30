# public-email-domains

An evidence-backed list of domains where email addresses are offered to the public, including customers of internet providers and subscribers to alias services. Use it as one signal when separating publicly provisioned addresses from dedicated organisational domains. The repository runs on Python and GitHub Actions. Consumers can use the static files offline.

**A public domain match does not prove personal use. An unmatched domain does not prove business use.**

| Category | Meaning |
| --- | --- |
| `freemail` | General-purpose public mailbox service, including provider domains with signup or plan restrictions |
| `isp` | Mailbox offered to internet or telecom customers, including legacy addresses |
| `disposable` | Temporary or public inbox intended for short-term use |
| `forwarding` | Provider-issued alias that relays to a separate mailbox |

## Downloads

The links use the planned upstream, `martinellimakes/public-email-domains`. They become live after the first successful Publish workflow. If you fork or rename the upstream, update the owner and repository components.

| File | Contents |
| --- | --- |
| [domains.txt](https://raw.githubusercontent.com/martinellimakes/public-email-domains/dist/domains.txt) | All active categories, one ASCII domain per line |
| [domains.json](https://raw.githubusercontent.com/martinellimakes/public-email-domains/dist/domains.json) | Active records with evidence and dates |
| [domains.csv](https://raw.githubusercontent.com/martinellimakes/public-email-domains/dist/domains.csv) | Active records with JSON arrays in the `countries` and `sources` columns |
| [personal.txt](https://raw.githubusercontent.com/martinellimakes/public-email-domains/dist/personal.txt) | Active freemail, ISP and forwarding domains |
| [freemail.txt](https://raw.githubusercontent.com/martinellimakes/public-email-domains/dist/freemail.txt) | Active freemail domains |
| [isp.txt](https://raw.githubusercontent.com/martinellimakes/public-email-domains/dist/isp.txt) | Active ISP domains |
| [disposable.txt](https://raw.githubusercontent.com/martinellimakes/public-email-domains/dist/disposable.txt) | Active disposable domains |
| [forwarding.txt](https://raw.githubusercontent.com/martinellimakes/public-email-domains/dist/forwarding.txt) | Active forwarding domains |
| [metadata.json](https://raw.githubusercontent.com/martinellimakes/public-email-domains/dist/metadata.json) | Schema version, category and status counts, and newest evidence verification date |

The `dist` branch holds generated files and the data licence. Pin a commit from that branch if your application requires a reproducible snapshot. Checked-in files under [dist/](dist/) are available for local builds and review.

## Usage

Download a copy of `domains.txt` and load it once. Extract the domain with your application's address parser, then perform an exact lookup against its lowercase IDNA ASCII form. These examples take a domain that has already been parsed and validated. Different runtimes can disagree on rare Unicode cases. Use the Python normalization method when identical canonicalization across services is required.

### JavaScript (Node.js)

```js
import { readFileSync } from "node:fs";
import { domainToASCII } from "node:url";

const domains = new Set(readFileSync("domains.txt", "utf8").trim().split(/\r?\n/).filter(Boolean));
const isPublic = (domain) => domains.has(domainToASCII(domain).toLowerCase());
console.log(isPublic("GMAIL.COM"));
```

### Python

```python
from pathlib import Path
import idna  # python -m pip install idna

domains = set(Path("domains.txt").read_text(encoding="ascii").splitlines())

def is_public(domain: str) -> bool:
    try:
        key = idna.encode(domain, uts46=True, std3_rules=True).decode("ascii").lower()
    except idna.IDNAError:
        return False
    return key in domains

print(is_public("GMAIL.COM"))
```

### C# (.NET)

```csharp
using System;
using System.Collections.Generic;
using System.Globalization;
using System.IO;

var domains = new HashSet<string>(File.ReadLines("domains.txt"), StringComparer.Ordinal);
var idn = new IdnMapping { UseStd3AsciiRules = true };

bool IsPublic(string domain)
{
    try { return domains.Contains(idn.GetAscii(domain).ToLowerInvariant()); }
    catch (ArgumentException) { return false; }
}

Console.WriteLine(IsPublic("GMAIL.COM"));
```

## Data schema

Canonical records live under [data/](data/) and conform to the [JSON Schema](schema/domain.schema.json). All fields are required.

| Field | Meaning |
| --- | --- |
| `domain` | Exact lower-case DNS name in ASCII, with Punycode A-labels for internationalised labels |
| `provider` | Operator currently responsible for provisioning on this domain |
| `category` | One of the four categories above |
| `status` | `active` for supported addresses, `uncertain` for unresolved evidence, `retired` for confirmed discontinuation |
| `registration` | `open` for general registration, `restricted` for limited eligibility, `legacy` for usable addresses with no new registration, `closed` for no new registration and no documented grandfathered service, or `unknown` |
| `countries` | Sorted ISO 3166-1 alpha-2 codes for evidenced markets. An empty list means no specific market was recorded |
| `sources` | HTTPS evidence URLs with type `provider`, `registry`, `regulator`, `independent` or `archive`. At least one source must support provisioning beyond registry ownership |
| `first_added` | UTC date first added, in `YYYY-MM-DD` |
| `last_verified` | UTC date someone last checked the cited evidence against the record, in `YYYY-MM-DD` |

Uncertain and retired records remain in canonical files for provenance and are excluded from matching distributions. Active legacy records appear in matching distributions. Retirement is terminal under the current lifecycle rules.

## Contributing and maintenance

See [CONTRIBUTING.md](CONTRIBUTING.md) for local checks, evidence standards and review rules. The [research instructions](research/agent-instructions.md) support AI-assisted discovery and verification via pull requests. The weekly DNS audit identifies possible changes for investigation. The audit leaves dataset lifecycle decisions to evidence-based review.

Coverage starts with selected international and regional providers. Exact matching misses undocumented domains and dynamic customer subdomains. A matching domain says nothing about a mailbox's existence, current deliverability or actual use. Shared MX providers, domain names and DNS records alone cannot establish public provisioning. Country codes describe evidence of coverage and cannot determine a user's location. Some providers change eligibility or retire old addresses without updating support immediately.

The dataset and its generated files are [CC0 1.0](LICENSE-DATA). Tooling and documentation are [MIT](LICENSE).
