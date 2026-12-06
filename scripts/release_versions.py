"""Version helpers for releases."""

import re

_BETA = re.compile(r"^(\d+)\.(\d+)\.0-beta\.(\d+)$")
_FINAL = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def msi_version(app_version: str) -> str:
    """Map an app version to a Windows MSI version that rises with each release.

    The MSI format cannot hold a pre-release suffix, so 0.9.0-beta.N becomes
    0.9.N, and the final 0.9.0 becomes 0.9.100 so it sorts above every beta.
    Any other final X.Y.Z version is used as it is.
    """
    beta = _BETA.match(app_version)
    if beta:
        major, minor, n = beta.groups()
        return f"{major}.{minor}.{int(n)}"
    final = _FINAL.match(app_version)
    if final:
        major, minor, patch = final.groups()
        if (major, minor, patch) == ("0", "9", "0"):
            return "0.9.100"
        return app_version
    raise ValueError(f"Unsupported app version: {app_version!r}")
