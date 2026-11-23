"""Analysis modules (module_sdk.py): list, install from a .zip, uninstall."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile

import module_sdk
from analyzer import TEST_REGISTRY
from routers.deps import get_datasets

router = APIRouter()


def _user_dir(datasets) -> Path:
    return Path(datasets.data_dir) / "modules"


@router.get("/api/modules")
def modules_list():
    return {"modules": [{"test_id": k, **v} for k, v in module_sdk.LOADED.items()],
            "problems": module_sdk.PROBLEMS}


@router.post("/api/modules/install")
async def modules_install(file: UploadFile, datasets=Depends(get_datasets)):
    try:
        return module_sdk.install_zip(await file.read(), _user_dir(datasets), TEST_REGISTRY)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/api/modules/{module_id}")
def modules_uninstall(module_id: str, datasets=Depends(get_datasets)):
    if not module_sdk.uninstall(module_id, _user_dir(datasets), TEST_REGISTRY):
        raise HTTPException(status_code=404, detail="no installed module with that id")
    return {"removed": module_id}
