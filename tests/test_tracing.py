import json
from functools import partial
from io import StringIO
from unittest.mock import patch

from opentelemetry.sdk.trace.export import ConsoleSpanExporter

from hyperscout import tracing


def test_configured_provider_exports_json():
    output = StringIO()
    with (
        patch.object(tracing.trace, "set_tracer_provider") as install,
        patch.object(
            tracing, "ConsoleSpanExporter", partial(ConsoleSpanExporter, out=output)
        ),
    ):
        tracing.setup_tracing()

    install.assert_called_once()
    provider = install.call_args.args[0]
    try:
        with patch.object(tracing.trace, "get_tracer_provider", return_value=provider):
            tracer = tracing.get_tracer("test")
            with tracer.start_as_current_span("test_span"):
                pass
    finally:
        provider.shutdown()

    span = json.loads(output.getvalue())
    assert span["name"] == "test_span"
    assert span["resource"]["attributes"]["service.name"] == "hyperscout"
