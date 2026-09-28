"""IDNA (punycode) decoding for domain-like inputs.

Browsers canonicalize Unicode domains to punycode A-labels
(``pаypal.com`` -> ``xn--pypl-53dc.com``), so a link target collected by
the extension arrives already encoded. The detector must decode it back
to the U-label the victim actually saw before running script and skeleton
analysis. Non-domain inputs are returned unchanged.
"""

from __future__ import annotations

from urllib.parse import urlsplit


def decode_domain(text: str) -> str | None:
    """Decode the host of a domain/URL-like string to its Unicode form.

    Returns ``None`` when the input does not look like a domain or URL
    (spaces, no dot, parse failure); callers then analyze the original.
    """
    candidate = text.strip()
    if not candidate or any(ch.isspace() for ch in candidate):
        return None

    probe = candidate if "://" in candidate else f"https://{candidate}"
    try:
        parts = urlsplit(probe)
    except ValueError:
        return None

    host = parts.netloc.split("@")[-1].split(":")[0].strip(".")
    if not host or "." not in host:
        return None

    decoded_labels = []
    try:
        for label in host.split("."):
            if label.lower().startswith("xn--"):
                decoded_labels.append(label.encode("ascii").decode("idna"))
            else:
                decoded_labels.append(label)
    except (UnicodeError, ValueError):
        return None
    return ".".join(decoded_labels)
