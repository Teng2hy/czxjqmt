"""Strategy version management service.

State machine: DRAFT → PUBLISHED → ARCHIVED
Version numbering: semantic (1.0.0, 1.1.0, 2.0.0)
Each strategy can have multiple versions; running strategies bind to a fixed version.
"""
from __future__ import annotations

import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from sqlalchemy import select, and_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.strategy import Strategy, StrategyVersion

logger = logging.getLogger(__name__)


class StrategyStatus(str, Enum):
    DRAFT = "draft"
    PUBLISHED = "published"
    ARCHIVED = "archived"


class RunMode(str, Enum):
    BACKTEST = "backtest"
    PAPER = "paper"
    TESTNET = "testnet"
    LIVE = "live"


class RunState(str, Enum):
    STOPPED = "stopped"
    RUNNING = "running"
    PAUSED = "paused"
    ERROR = "error"


def parse_version(v: str) -> tuple[int, int, int]:
    """Parse semantic version string '1.2.3' → (1, 2, 3)."""
    parts = v.split(".")
    return (int(parts[0]), int(parts[1]), int(parts[2]))


def format_version(major: int, minor: int, patch: int) -> str:
    """Format version tuple → string."""
    return f"{major}.{minor}.{patch}"


def next_version(current: str, bump: str = "patch") -> str:
    """Calculate next version number.

    Args:
        current: Current version string (e.g. "1.0.0")
        bump: "patch" → x.y.z+1, "minor" → x.y+1.0, "major" → x+1.0.0
    """
    major, minor, patch = parse_version(current)
    if bump == "major":
        return format_version(major + 1, 0, 0)
    elif bump == "minor":
        return format_version(major, minor + 1, 0)
    else:  # patch
        return format_version(major, minor, patch + 1)


async def publish_strategy(
    db: AsyncSession,
    strategy_id: str,
    change_description: str = "",
) -> StrategyVersion:
    """Publish a DRAFT strategy, creating a version snapshot.

    1. Load the strategy (must be in DRAFT status)
    2. Create a StrategyVersion snapshot
    3. Update strategy status to PUBLISHED
    """
    # Load strategy
    result = await db.execute(select(Strategy).where(Strategy.id == strategy_id))
    strategy = result.scalar_one_or_none()
    if strategy is None:
        raise ValueError(f"Strategy not found: {strategy_id}")
    if strategy.status != StrategyStatus.DRAFT:
        raise ValueError(f"Strategy must be in DRAFT status, current: {strategy.status}")

    # Compute version number
    # Find the latest version for this strategy
    ver_result = await db.execute(
        select(StrategyVersion)
        .where(StrategyVersion.strategy_id == strategy_id)
        .order_by(StrategyVersion.created_at.desc())
        .limit(1)
    )
    latest_ver = ver_result.scalar_one_or_none()

    if latest_ver:
        new_version = next_version(latest_ver.version, bump="patch")
    else:
        new_version = "1.0.0"

    # Create version snapshot
    version = StrategyVersion(
        strategy_id=strategy_id,
        version=new_version,
        params_json=strategy.params_json,
        code=strategy.code,
        description=change_description or f"Version {new_version}",
        status=StrategyStatus.PUBLISHED,
    )
    db.add(version)

    # Update strategy status and version
    strategy.version = parse_version(new_version)[0]  # major version
    strategy.status = StrategyStatus.PUBLISHED
    await db.flush()

    logger.info("Published strategy %s as version %s", strategy_id, new_version)
    return version


async def archive_strategy_version(
    db: AsyncSession,
    strategy_id: str,
    version: str,
) -> None:
    """Archive a specific version of a strategy."""
    result = await db.execute(
        select(StrategyVersion).where(
            and_(
                StrategyVersion.strategy_id == strategy_id,
                StrategyVersion.version == version,
            )
        )
    )
    ver = result.scalar_one_or_none()
    if ver is None:
        raise ValueError(f"Version not found: {strategy_id}@{version}")
    ver.status = StrategyStatus.ARCHIVED
    await db.flush()


async def rollback_strategy(
    db: AsyncSession,
    strategy_id: str,
    target_version: str,
) -> Strategy:
    """Roll back a strategy to a previous version.

    1. Load the target version snapshot
    2. Create a new DRAFT with the old params/code
    3. The user can then review and publish
    """
    # Load target version
    ver_result = await db.execute(
        select(StrategyVersion).where(
            and_(
                StrategyVersion.strategy_id == strategy_id,
                StrategyVersion.version == target_version,
            )
        )
    )
    target_ver = ver_result.scalar_one_or_none()
    if target_ver is None:
        raise ValueError(f"Version not found: {strategy_id}@{target_version}")

    # Load current strategy
    result = await db.execute(select(Strategy).where(Strategy.id == strategy_id))
    strategy = result.scalar_one_or_none()
    if strategy is None:
        raise ValueError(f"Strategy not found: {strategy_id}")

    # Roll back params and code
    strategy.params_json = target_ver.params_json
    strategy.code = target_ver.code
    strategy.status = StrategyStatus.DRAFT
    await db.flush()

    logger.info("Rolled back strategy %s to version %s", strategy_id, target_version)
    return strategy


async def get_version_diff(
    db: AsyncSession,
    strategy_id: str,
    version_a: str,
    version_b: str,
) -> dict:
    """Compare two versions of a strategy (param differences)."""
    result_a = await db.execute(
        select(StrategyVersion).where(
            and_(StrategyVersion.strategy_id == strategy_id, StrategyVersion.version == version_a)
        )
    )
    result_b = await db.execute(
        select(StrategyVersion).where(
            and_(StrategyVersion.strategy_id == strategy_id, StrategyVersion.version == version_b)
        )
    )
    va = result_a.scalar_one_or_none()
    vb = result_b.scalar_one_or_none()

    if va is None or vb is None:
        raise ValueError("One or both versions not found")

    # Compare params_json
    params_a = va.params_json or {}
    params_b = vb.params_json or {}

    all_keys = set(list(params_a.keys()) + list(params_b.keys()))
    diff = {}
    for key in all_keys:
        val_a = params_a.get(key)
        val_b = params_b.get(key)
        if val_a != val_b:
            diff[key] = {"from": val_a, "to": val_b}

    return {
        "version_a": version_a,
        "version_b": version_b,
        "param_diff": diff,
        "code_changed": va.code != vb.code,
    }


async def start_strategy(
    db: AsyncSession,
    strategy_id: str,
    run_mode: str = RunMode.PAPER,
    account_id: str | None = None,
) -> Strategy:
    """Start a strategy in the given run mode."""
    result = await db.execute(select(Strategy).where(Strategy.id == strategy_id))
    strategy = result.scalar_one_or_none()
    if strategy is None:
        raise ValueError(f"Strategy not found: {strategy_id}")
    if strategy.status != StrategyStatus.PUBLISHED:
        raise ValueError(f"Strategy must be PUBLISHED before starting, current: {strategy.status}")

    strategy.is_active = True
    strategy.status = "running"
    if account_id:
        strategy.account_id = account_id
    await db.flush()

    logger.info("Started strategy %s in %s mode", strategy_id, run_mode)
    return strategy


async def stop_strategy(
    db: AsyncSession,
    strategy_id: str,
) -> Strategy:
    """Stop a running strategy."""
    result = await db.execute(select(Strategy).where(Strategy.id == strategy_id))
    strategy = result.scalar_one_or_none()
    if strategy is None:
        raise ValueError(f"Strategy not found: {strategy_id}")

    strategy.is_active = False
    strategy.status = StrategyStatus.PUBLISHED
    await db.flush()

    logger.info("Stopped strategy %s", strategy_id)
    return strategy
