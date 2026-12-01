# areti-gas

ICCS code for the ADMS-Gas proof of concept with Areti (Pescara gas network), Fraunhofer FIT
and INESC TEC. ICCS delivers the demand forecasting service and the operator HMI.
Specification 15 Dec 2026, integrated PoC 28 Feb 2027.

## Layout

| Path | What |
|---|---|
| `forecasting/` | The forecasting pipeline: past-hour estimates per GR / MP customer, 48 h forecasts with P10/P50/P90, evaluation. Runs on its own. See its README |
| `services/forecast-gas-iccs/` | The pipeline as an OpenEnergyTwin (SOGNO) service: publishes forecasts to Kafka |

## Quick start

```bash
cd forecasting
pip install pandas numpy lightgbm scikit-learn tabulate
python run.py --synthetic        # synthetic Areti-like data -> estimates, forecasts, outputs/results.md
```

Service without Kafka:

```bash
cd services/forecast-gas-iccs
pip install -r requirements.txt
DATA_DIR=../../forecasting/data python service/run_service.py --dry-run
```

Service inside the OET stack: see the header of `services/forecast-gas-iccs/compose.forecast-gas-iccs.yaml`.
It expects this repo checked out next to `open-energy-twin/` and `external-adapters/`
(INESC TEC GitLab, OpenAIFlex group).

## Service contract (proposal, to agree with FIT and INESC TEC)

- Topic `Forecast.ICCS.GasDemand`, one message per node and forecast run, key = node id.
- Envelope modelled on the ProLoaf one in external-adapters (horizon x quantiles), plus
  `unit` (Sm3/h), `timestamps` (needed for 23/25-hour gas days), `lead_days`, `node_type`.
- Optional mirror to `Forecast.Proloaf.Load`: today the only forecast topic that
  `measurement-timescaledb` persists.
- Kafka PLAINTEXT on `kafka-1:9092` by default, SSL supported.

## Open points with FIT

1. `measurement-timescaledb` timestamps records with the Kafka arrival time, so historical
   Areti data cannot be loaded through it. The service reads files from `DATA_DIR` until there
   is a historical store.
2. No gas data model yet: node ids are placeholders for asset mRIDs.
3. `measurement-timescaledb` has no subscriber for our topic.
4. The external-adapters checkout lacks `pyproject.toml` and `samples/`, which its Dockerfile needs.
