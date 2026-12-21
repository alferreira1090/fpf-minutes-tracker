"""Vercel's FastAPI entrypoint. Local runs use the fpf-tracker command instead."""

from fpf_tracker.web.hosted import create_hosted_app

app = create_hosted_app()
