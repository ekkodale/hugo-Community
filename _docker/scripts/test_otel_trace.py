#!/usr/bin/env python3
"""
OpenTelemetry Trace Test Script for Langfuse Integration.

This script sends dummy traces to the OpenTelemetry Collector to verify
the tracing pipeline is working correctly. Traces are exported via OTLP
to the collector, which forwards them to Langfuse.

Usage:
    python test_otel_trace.py [--endpoint ENDPOINT] [--service-name NAME]

Examples:
    # Default: send to localhost OTel Collector
    python test_otel_trace.py

    # Custom endpoint
    python test_otel_trace.py --endpoint http://localhost:4318

Requirements:
    pip install -r requirements-otel-test.txt
"""

import argparse
import logging
import os
import sys
import time
from typing import Optional

from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import \
    OTLPSpanExporter
from opentelemetry.sdk.resources import SERVICE_NAME, SERVICE_VERSION, Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import (BatchSpanProcessor,
                                            ConsoleSpanExporter)
from opentelemetry.trace import Status, StatusCode

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def setup_tracing(
    service_name: str,
    otlp_endpoint: str,
    enable_console_export: bool = True
) -> trace.Tracer:
    """
    Configure OpenTelemetry tracing with OTLP HTTP exporter.

    Parameters:
        service_name (str): Name of the service for trace attribution.
        otlp_endpoint (str): OTLP HTTP endpoint URL (e.g., http://localhost:4318).
        enable_console_export (bool): Also print spans to console for debugging.

    Returns:
        trace.Tracer: Configured tracer instance.
    """
    # Create resource with service metadata
    resource = Resource.create({
        SERVICE_NAME: service_name,
        SERVICE_VERSION: "1.0.0",
        "deployment.environment": os.getenv("OTEL_RESOURCE_ENVIRONMENT", "local"),
        "service.namespace": "hugo-community",
    })

    # Create tracer provider with resource
    provider = TracerProvider(resource=resource)

    # Add OTLP HTTP exporter
    otlp_exporter = OTLPSpanExporter(
        endpoint=f"{otlp_endpoint}/v1/traces",
    )
    provider.add_span_processor(BatchSpanProcessor(otlp_exporter))

    # Optionally add console exporter for debugging
    if enable_console_export:
        console_exporter = ConsoleSpanExporter()
        provider.add_span_processor(BatchSpanProcessor(console_exporter))

    # Set the global tracer provider
    trace.set_tracer_provider(provider)

    return trace.get_tracer(service_name)


def simulate_llm_request(tracer: trace.Tracer) -> None:
    """
    Simulate an LLM request with nested spans.

    This creates a trace structure similar to what a real LLM pipeline
    would produce, with parent-child span relationships.

    Parameters:
        tracer (trace.Tracer): The tracer instance to use.
    """
    # Root span: API request
    with tracer.start_as_current_span(
        "api.chat.completion",
        attributes={
            "http.method": "POST",
            "http.url": "/api/v1/chat/completions",
            "http.status_code": 200,
        }
    ) as root_span:
        logger.info("Started root span: api.chat.completion")

        # Child span: Input validation
        with tracer.start_as_current_span(
            "validation.input",
            attributes={
                "validation.type": "chat_request",
                "validation.passed": True,
            }
        ):
            time.sleep(0.05)  # Simulate validation time
            logger.info("  └─ Input validation completed")

        # Child span: LLM call
        with tracer.start_as_current_span(
            "llm.generate",
            attributes={
                "llm.model": "gpt-4.1",
                "llm.provider": "azure-openai",
                "llm.request.type": "chat",
                "llm.usage.prompt_tokens": 150,
                "llm.usage.completion_tokens": 89,
                "llm.usage.total_tokens": 239,
            }
        ) as llm_span:
            time.sleep(0.2)  # Simulate LLM latency
            logger.info("  └─ LLM generation completed")

            # Nested span: Token counting
            with tracer.start_as_current_span(
                "llm.token_count",
                attributes={
                    "token.encoder": "cl100k_base",
                }
            ):
                time.sleep(0.01)
                logger.info("      └─ Token counting completed")

        # Child span: Response formatting
        with tracer.start_as_current_span(
            "response.format",
            attributes={
                "response.format": "json",
                "response.size_bytes": 1024,
            }
        ):
            time.sleep(0.02)
            logger.info("  └─ Response formatting completed")

        root_span.set_status(Status(StatusCode.OK))
        logger.info("Root span completed successfully")


def simulate_rag_pipeline(tracer: trace.Tracer) -> None:
    """
    Simulate a RAG (Retrieval-Augmented Generation) pipeline trace.

    Parameters:
        tracer (trace.Tracer): The tracer instance to use.
    """
    with tracer.start_as_current_span(
        "rag.pipeline",
        attributes={
            "rag.query": "What is the capital of France?",
            "rag.top_k": 5,
        }
    ) as root_span:
        logger.info("Started RAG pipeline trace")

        # Embedding generation
        with tracer.start_as_current_span(
            "rag.embed_query",
            attributes={
                "embedding.model": "text-embedding-3-large",
                "embedding.dimensions": 3072,
            }
        ):
            time.sleep(0.1)
            logger.info("  └─ Query embedding generated")

        # Vector search
        with tracer.start_as_current_span(
            "rag.vector_search",
            attributes={
                "vectordb.type": "qdrant",
                "vectordb.collection": "documents",
                "vectordb.results_count": 5,
            }
        ):
            time.sleep(0.08)
            logger.info("  └─ Vector search completed")

        # Context assembly
        with tracer.start_as_current_span(
            "rag.assemble_context",
            attributes={
                "context.chunks": 5,
                "context.total_tokens": 1200,
            }
        ):
            time.sleep(0.02)
            logger.info("  └─ Context assembled")

        # LLM generation with context
        with tracer.start_as_current_span(
            "rag.generate_answer",
            attributes={
                "llm.model": "gpt-4.1",
                "llm.usage.prompt_tokens": 1350,
                "llm.usage.completion_tokens": 120,
            }
        ):
            time.sleep(0.25)
            logger.info("  └─ Answer generated")

        root_span.set_status(Status(StatusCode.OK))
        logger.info("RAG pipeline completed successfully")


def simulate_error_trace(tracer: trace.Tracer) -> None:
    """
    Simulate a trace with an error for testing error visibility.

    Parameters:
        tracer (trace.Tracer): The tracer instance to use.
    """
    with tracer.start_as_current_span(
        "api.error_example",
        attributes={
            "http.method": "POST",
            "http.url": "/api/v1/chat/completions",
        }
    ) as span:
        logger.info("Started error simulation trace")

        try:
            # Simulate an error condition
            with tracer.start_as_current_span("llm.generate"):
                time.sleep(0.1)
                raise ValueError("Simulated API rate limit exceeded")
        except ValueError as e:
            span.set_status(Status(StatusCode.ERROR, str(e)))
            span.record_exception(e)
            logger.warning(f"  └─ Error recorded: {e}")


def main(
    endpoint: Optional[str] = None,
    service_name: Optional[str] = None
) -> int:
    """
    Main function to run the trace test.

    Parameters:
        endpoint (Optional[str]): OTLP HTTP endpoint URL.
        service_name (Optional[str]): Service name for traces.

    Returns:
        int: Exit code (0 for success, 1 for failure).
    """
    # Use environment variables or defaults
    otlp_endpoint = endpoint or os.getenv(
        "OTEL_EXPORTER_OTLP_ENDPOINT",
        "http://localhost:4318"
    )
    svc_name = service_name or os.getenv(
        "OTEL_SERVICE_NAME",
        "hugo-otel-test"
    )

    logger.info("=" * 60)
    logger.info("OpenTelemetry Trace Test for Langfuse")
    logger.info("=" * 60)
    logger.info(f"OTLP Endpoint: {otlp_endpoint}")
    logger.info(f"Service Name:  {svc_name}")
    logger.info("=" * 60)

    try:
        # Setup tracing
        tracer = setup_tracing(
            service_name=svc_name,
            otlp_endpoint=otlp_endpoint,
            enable_console_export=True
        )

        # Run test traces
        logger.info("\n[1/3] Simulating LLM request trace...")
        simulate_llm_request(tracer)

        logger.info("\n[2/3] Simulating RAG pipeline trace...")
        simulate_rag_pipeline(tracer)

        logger.info("\n[3/3] Simulating error trace...")
        simulate_error_trace(tracer)

        # Force flush to ensure all spans are exported
        logger.info("\nFlushing traces to collector...")
        provider = trace.get_tracer_provider()
        if hasattr(provider, 'force_flush'):
            provider.force_flush(timeout_millis=5000)

        logger.info("\n" + "=" * 60)
        logger.info("SUCCESS: All test traces sent!")
        logger.info("=" * 60)
        logger.info("\nNext steps:")
        logger.info("1. Open Langfuse UI: http://localhost:3001")
        logger.info("2. In your project, navigate to 'Tracing' in the left sidebar")
        logger.info("3. You should see 3 new traces from 'hugo-otel-test'")
        logger.info("=" * 60)

        return 0

    except Exception as e:
        logger.error(f"Failed to send traces: {e}")
        logger.exception("Full traceback:")
        return 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Send test traces to OpenTelemetry Collector for Langfuse"
    )
    parser.add_argument(
        "--endpoint",
        type=str,
        default=None,
        help="OTLP HTTP endpoint (default: http://localhost:4318)"
    )
    parser.add_argument(
        "--service-name",
        type=str,
        default=None,
        help="Service name for traces (default: hugo-otel-test)"
    )

    args = parser.parse_args()
    sys.exit(main(endpoint=args.endpoint, service_name=args.service_name))
