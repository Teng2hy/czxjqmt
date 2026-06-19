"""Strategy version management API."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.db.session import get_db
from app.models.strategy import Strategy, StrategyVersion
from app.schemas.strategy_version import (
    StrategyVersionCreate, StrategyVersionOut, StrategyVersionPublish,
    StrategyVersionCompare, StrategyRunControl
)
from app.schemas.common import ApiResponse, PaginatedResponse

router = APIRouter(prefix="/strategies", tags=["strategy-versions"])

VALID_VERSION_STATUSES = {"draft", "published", "archived"}
VALID_STRATEGY_STATUSES = {"draft", "published", "archived", "running", "stopped", "paused", "error"}


@router.get("/{strategy_id}/versions", response_model=ApiResponse)
async def list_strategy_versions(
    strategy_id: str,
    db: AsyncSession = Depends(get_db),
):
    """List all versions of a strategy."""
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")

    result = await db.execute(
        select(StrategyVersion)
        .where(StrategyVersion.strategy_id == strategy_id)
        .order_by(StrategyVersion.version.desc())
    )
    versions = result.scalars().all()
    return ApiResponse(data=[StrategyVersionOut.model_validate(v).model_dump() for v in versions])


@router.post("/{strategy_id}/versions", response_model=ApiResponse, status_code=201)
async def create_strategy_version(
    strategy_id: str,
    body: StrategyVersionCreate,
    db: AsyncSession = Depends(get_db),
):
    """Create a new version of a strategy."""
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")

    # Auto-increment version
    result = await db.execute(
        select(StrategyVersion)
        .where(StrategyVersion.strategy_id == strategy_id)
        .order_by(StrategyVersion.version.desc())
        .limit(1)
    )
    latest = result.scalar_one_or_none()
    new_version = (latest.version + 1) if latest else strategy.version + 1

    # Generate version tag (semantic versioning)
    version_tag = body.version_tag or f"{new_version}.0.0"

    sv = StrategyVersion(
        strategy_id=strategy_id,
        version=new_version,
        version_tag=version_tag,
        params_json=body.params_json or strategy.params_json,
        code=body.code or strategy.code,
        change_note=body.change_note,
        change_log=body.change_log,
        status="draft",
    )
    db.add(sv)

    # Update strategy version pointer
    strategy.version = new_version
    strategy.params_json = sv.params_json
    if sv.code:
        strategy.code = sv.code

    await db.commit()
    await db.refresh(sv)
    return ApiResponse(data=StrategyVersionOut.model_validate(sv).model_dump())


@router.post("/{strategy_id}/versions/publish", response_model=ApiResponse)
async def publish_strategy_version(
    strategy_id: str,
    body: StrategyVersionPublish,
    db: AsyncSession = Depends(get_db),
):
    """Publish a strategy version (draft → published)."""
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")

    # Find the version to publish
    if body.version is not None:
        result = await db.execute(
            select(StrategyVersion).where(
                StrategyVersion.strategy_id == strategy_id,
                StrategyVersion.version == body.version,
            )
        )
        sv = result.scalar_one_or_none()
    else:
        # Publish the latest draft
        result = await db.execute(
            select(StrategyVersion)
            .where(StrategyVersion.strategy_id == strategy_id, StrategyVersion.status == "draft")
            .order_by(StrategyVersion.version.desc())
            .limit(1)
        )
        sv = result.scalar_one_or_none()

    if not sv:
        raise HTTPException(status_code=404, detail="Version not found")

    if sv.status == "published":
        raise HTTPException(status_code=400, detail="Version already published")

    # Archive previously published versions
    result = await db.execute(
        select(StrategyVersion).where(
            StrategyVersion.strategy_id == strategy_id,
            StrategyVersion.status == "published",
        )
    )
    for old_pub in result.scalars().all():
        old_pub.status = "archived"

    sv.status = "published"
    strategy.status = "published"
    await db.commit()
    await db.refresh(sv)
    return ApiResponse(data=StrategyVersionOut.model_validate(sv).model_dump())


@router.post("/{strategy_id}/versions/{version}/rollback", response_model=ApiResponse)
async def rollback_strategy_version(
    strategy_id: str,
    version: int,
    db: AsyncSession = Depends(get_db),
):
    """Rollback to a specific version (creates a new version with old params)."""
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")

    result = await db.execute(
        select(StrategyVersion).where(
            StrategyVersion.strategy_id == strategy_id,
            StrategyVersion.version == version,
        )
    )
    target = result.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=404, detail="Version not found")

    # Create a new version as a rollback
    return await create_strategy_version(
        strategy_id,
        StrategyVersionCreate(
            params_json=target.params_json,
            code=target.code,
            change_note=f"Rollback to version {version}",
            change_log=f"Rolled back from v{strategy.version} to v{version} params",
        ),
        db=db,
    )


@router.get("/{strategy_id}/versions/compare", response_model=ApiResponse)
async def compare_strategy_versions(
    strategy_id: str,
    from_version: int,
    to_version: int,
    db: AsyncSession = Depends(get_db),
):
    """Compare two versions of a strategy."""
    result = await db.execute(
        select(StrategyVersion).where(
            StrategyVersion.strategy_id == strategy_id,
            StrategyVersion.version.in_([from_version, to_version]),
        )
    )
    versions = {v.version: v for v in result.scalars().all()}

    if from_version not in versions:
        raise HTTPException(status_code=404, detail=f"Version {from_version} not found")
    if to_version not in versions:
        raise HTTPException(status_code=404, detail=f"Version {to_version} not found")

    v_from = versions[from_version]
    v_to = versions[to_version]

    from_params = v_from.params_json or {}
    to_params = v_to.params_json or {}

    # Calculate diff
    all_keys = set(list(from_params.keys()) + list(to_params.keys()))
    diffs = []
    for key in sorted(all_keys):
        old_val = from_params.get(key)
        new_val = to_params.get(key)
        if old_val != new_val:
            diffs.append({
                "key": key,
                "from": old_val,
                "to": new_val,
            })

    return ApiResponse(data={
        "from_version": from_version,
        "to_version": to_version,
        "from_tag": v_from.version_tag,
        "to_tag": v_to.version_tag,
        "param_diffs": diffs,
        "code_changed": v_from.code != v_to.code,
    })


@router.post("/{strategy_id}/start", response_model=ApiResponse)
async def start_strategy(
    strategy_id: str,
    body: StrategyRunControl,
    db: AsyncSession = Depends(get_db),
):
    """Start a strategy in the specified run mode."""
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")

    if strategy.status == "running":
        raise HTTPException(status_code=400, detail="Strategy already running")

    valid_modes = {"backtest", "paper", "testnet", "live"}
    if body.run_mode not in valid_modes:
        raise HTTPException(status_code=400, detail=f"Invalid run_mode. Must be one of {valid_modes}")

    # Live mode requires explicit confirmation
    if body.run_mode == "live" and not body.confirm:
        raise HTTPException(status_code=400, detail="Live mode requires confirm=true")

    strategy.status = "running"
    strategy.is_active = True
    # Store run_mode in params_json
    params = dict(strategy.params_json or {})
    params["_run_mode"] = body.run_mode
    strategy.params_json = params

    await db.commit()
    await db.refresh(strategy)
    return ApiResponse(data={"strategy_id": strategy_id, "status": "running", "run_mode": body.run_mode})


@router.post("/{strategy_id}/stop", response_model=ApiResponse)
async def stop_strategy(
    strategy_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Stop a running strategy."""
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")

    strategy.status = "stopped"
    strategy.is_active = False
    await db.commit()
    await db.refresh(strategy)
    return ApiResponse(data={"strategy_id": strategy_id, "status": "stopped"})


@router.post("/{strategy_id}/pause", response_model=ApiResponse)
async def pause_strategy(
    strategy_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Pause a running strategy."""
    strategy = await db.get(Strategy, strategy_id)
    if not strategy:
        raise HTTPException(status_code=404, detail="Strategy not found")

    if strategy.status != "running":
        raise HTTPException(status_code=400, detail="Strategy is not running")

    strategy.status = "paused"
    await db.commit()
    await db.refresh(strategy)
    return ApiResponse(data={"strategy_id": strategy_id, "status": "paused"})
