"""Version helpers for releases."""

import re

_PRE = re.compile(r"^(\d+)\.(\d+)\.0-(beta|rc)\.(\d+)$")
_FINAL = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")
# Third MSI field per kind of version, so each release sorts above the last:
# X.Y.0-beta.N -> X.Y.N, X.Y.0-rc.N -> X.Y.(50+N), final X.Y.Z -> X.Y.(100+Z).
_PRE_BASE = {"beta": 0, "rc": 50}
_PRE_MAX = 49


def msi_version(app_version: str) -> str:
    """Map an app version to a Windows MSI version that rises with each release.

    The MSI format cannot hold a pre-release suffix (and Windows upgrades an
    MSI only to a higher version), so pre-releases and finals share the third
    field: betas 0-49, release candidates 50-99, finals from 100. 0.9.0-beta.3
    is 0.9.3, 1.0.0-rc.1 is 1.0.51, 1.0.0 is 1.0.100 and 1.0.1 is 1.0.101.
    """
    pre = _PRE.match(app_version)
    if pre:
        major, minor, kind, n = pre.groups()
        if not 0 <= int(n) <= _PRE_MAX:
            raise ValueError(f"Pre-release number out of range (0-{_PRE_MAX}): {app_version!r}")
        return f"{major}.{minor}.{_PRE_BASE[kind] + int(n)}"
    final = _FINAL.match(app_version)
    if final:
        major, minor, patch = final.groups()
        return f"{major}.{minor}.{100 + int(patch)}"
    raise ValueError(f"Unsupported app version: {app_version!r}")
