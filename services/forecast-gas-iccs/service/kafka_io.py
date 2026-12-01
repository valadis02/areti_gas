"""Kafka connection, following the OET guide (docs/integrating-new-services.md).

Default is PLAINTEXT on kafka-1:9092 (the guide's recommendation for new services on the
same Docker network). Set KAFKA_SECURITY_PROTOCOL=SSL and the SSL_* variables for mTLS;
that also needs the service registered in OET's scripts/generate-certs.sh.
"""
from __future__ import annotations

import os
import ssl


def _ssl_context() -> ssl.SSLContext:
    ctx = ssl.create_default_context(purpose=ssl.Purpose.SERVER_AUTH,
                                     cafile=os.environ.get("SSL_CA_FILE", "/certs/ca.pem"))
    ctx.load_cert_chain(certfile=os.environ.get("SSL_CERT_FILE", "/certs/cert.pem"),
                        keyfile=os.environ.get("SSL_KEY_FILE", "/certs/key.pem"),
                        password=os.environ.get("SSL_PASSWORD", "forecast-gas-iccs"))
    return ctx


def producer_kwargs(bootstrap: str) -> dict:
    kwargs: dict = {"bootstrap_servers": bootstrap}
    protocol = os.environ.get("KAFKA_SECURITY_PROTOCOL", "PLAINTEXT")
    if protocol == "SSL":
        kwargs["security_protocol"] = "SSL"
        kwargs["ssl_context"] = _ssl_context()
    elif protocol != "PLAINTEXT":
        raise ValueError(f"KAFKA_SECURITY_PROTOCOL must be SSL or PLAINTEXT, got {protocol!r}")
    return kwargs
