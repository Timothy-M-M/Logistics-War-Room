"""Shared site context and naming constants."""

SITE_NAME = "Logistics War Room"
PRODUCT_TAGLINE = "Multi-agent procurement and disruption-recovery with mandatory adversarial review"


def site_context(request):
    return {
        "SITE_NAME": SITE_NAME,
        "PRODUCT_TAGLINE": PRODUCT_TAGLINE,
    }
