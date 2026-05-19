from __future__ import annotations

from typing import Any, Dict, Optional


def resultform(
    *,
    ok: bool,
    data: Any,
    error: Optional[Dict[str, str]],
    content_type: str,
) -> Dict[str, Any]:
    return {
        "ok": ok,
        "data": data,
        "error": error,
        "content_type": content_type,
    }