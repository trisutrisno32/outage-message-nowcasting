# Data

No ENTSO-E data are redistributed in this repository. All inputs are public and can be
obtained by any registered user of the ENTSO-E Transparency Platform
(https://transparency.entsoe.eu), subject to its terms and conditions.

| Input | Transparency Platform item | Script |
|---|---|---|
| Unavailability of production and generation units, all versions | Articles 15.1.A–D (File Library) | `download/entsoe_file_library_download.py` |
| Actual generation per generation unit | Article 16.1.A (File Library) | `download/entsoe_file_library_download.py`, `download/split_generation.py` |
| Production and generation unit master data (installed capacity) | Master data (File Library) | `download/entsoe_master_units.py` |
| Outage messages via REST API (optional cross-check) | 15.1.A–D | `download/entsoe_api_outages.py` |
| Day-ahead prices, load and wind/solar forecasts (companion analysis only) | 12.1.D, 6.1.B, 14.1.D | `download/entsoe_api_market.py` |

Countries: Germany, Italy, the Netherlands, Poland. Period: 2015–2025.
The snapshot used in the article contains publications up to 26 November 2026.

Credentials: the File Library scripts ask for the Transparency Platform user name and
password at run time (not echoed, not stored); the REST scripts read the API token from
the `ENTSOE_TOKEN` environment variable or ask for it. Never commit credentials.

Place the downloaded files in `data/raw/` (ignored by git).
