from collections.abc import Collection, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from foresight.database.enums import JobKind, JobStatus
from foresight.database.models.hotel import Hotel
from foresight.database.models.job import Job
from foresight.repository.pagination import fetch_page

_UNFINISHED = (JobStatus.QUEUED, JobStatus.RUNNING)


async def create_job(
    session: AsyncSession, *, hotel_id: int, kind: JobKind, params: dict[str, Any]
) -> Job | None:
    """Queues a job.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.
        kind (JobKind): What it does.
        params (dict[str, Any]): Its inputs, as resolved.

    Returns:
        Job | None: The new job, queued, or None if the hotel already has an
            unfinished job of this kind (`uq_jobs_one_unfinished_per_kind`).
    """
    job = Job(hotel_id=hotel_id, kind=kind, params=params, progress={})
    try:
        async with session.begin_nested():
            session.add(job)
            await session.flush()
    except IntegrityError:
        return None
    await session.refresh(job)
    return job


async def uploaded_hashes(
    session: AsyncSession,
    hotel_id: int,
    kinds: Sequence[JobKind],
    hashes: Sequence[str],
) -> set[str]:
    """Finds which file hashes the hotel has already uploaded.

    A cancelled job never ran, so it saved nothing and doesn't count. A
    stopped or failed one may have saved some chunks, so it does.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.
        kinds (Sequence[JobKind]): The file job kinds.
        hashes (Sequence[str]): The sha256 hashes to look for.

    Returns:
        set[str]: Those among `hashes` that a file job of the hotel, not
            cancelled, recorded.
    """
    sha = Job.params["sha256"].astext
    stmt = select(sha).where(
        Job.hotel_id == hotel_id,
        Job.kind.in_(kinds),
        Job.status != JobStatus.CANCELLED,
        sha.in_(hashes),
    )
    return set((await session.scalars(stmt)).all())


async def get_job(session: AsyncSession, job_id: int) -> Job | None:
    """Gets a job.

    Args:
        session (AsyncSession): The database session.
        job_id (int): The job.

    Returns:
        Job | None: The job, or None if it doesn't exist.
    """
    return await session.get(Job, job_id)


async def list_jobs(
    session: AsyncSession, hotel_id: int, *, limit: int, offset: int
) -> tuple[Sequence[Job], int]:
    """Lists one page of the hotel's jobs, newest first.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.
        limit (int): Most jobs to return.
        offset (int): Jobs to skip.

    Returns:
        tuple[Sequence[Job], int]: The page, and how many jobs there are.
    """
    stmt = select(Job).where(Job.hotel_id == hotel_id).order_by(Job.id.desc())
    return await fetch_page(session, stmt, limit=limit, offset=offset)


async def update_job(session: AsyncSession, job_id: int, **values: Any) -> None:
    """Changes a job's columns.

    Args:
        session (AsyncSession): The database session.
        job_id (int): The job.
        **values (Any): The columns to change.
    """
    await session.execute(update(Job).where(Job.id == job_id).values(**values))


async def finish_job(session: AsyncSession, job_id: int, **values: Any) -> None:
    """Changes a job's columns and stamps `finished_at` from the database clock.

    The database clock, like snapshots' `created_at`, so the two can be
    compared: a snapshot made after a job finished saw its data.

    Args:
        session (AsyncSession): The database session.
        job_id (int): The job.
        **values (Any): The other columns to change, e.g. its status.
    """
    await update_job(session, job_id, **values, finished_at=func.now())


async def start_queued_job(session: AsyncSession, job_id: int) -> bool:
    """Marks a queued job running, from the database clock.

    Args:
        session (AsyncSession): The database session.
        job_id (int): The job.

    Returns:
        bool: False if it isn't queued any more.
    """
    result = await session.execute(
        update(Job)
        .where(Job.id == job_id, Job.status == JobStatus.QUEUED)
        .values(status=JobStatus.RUNNING, started_at=func.now())
    )
    return result.rowcount == 1


async def cancel_queued_job(session: AsyncSession, job_id: int) -> bool:
    """Marks a queued job cancelled.

    Args:
        session (AsyncSession): The database session.
        job_id (int): The job.

    Returns:
        bool: False if it isn't queued, or doesn't exist.
    """
    result = await session.execute(
        update(Job)
        .where(Job.id == job_id, Job.status == JobStatus.QUEUED)
        .values(status=JobStatus.CANCELLED, finished_at=func.now())
    )
    return result.rowcount == 1


async def fail_unfinished_jobs(
    session: AsyncSession,
    error: str,
    *,
    keep: Collection[int],
    created_before: datetime,
) -> int:
    """Marks queued or running jobs failed, except some.

    Args:
        session (AsyncSession): The database session.
        error (str): Why they failed.
        keep (Collection[int]): Jobs to leave alone.
        created_before (datetime): Only jobs created before this are failed.

    Returns:
        int: How many jobs were failed.
    """
    result = await session.execute(
        update(Job)
        .where(
            Job.status.in_(_UNFINISHED),
            Job.id.not_in(keep),
            Job.created_at < created_before,
        )
        .values(status=JobStatus.FAILED, error=error, finished_at=func.now())
    )
    return result.rowcount


async def find_unfinished_job(
    session: AsyncSession, *, hotel_id: int, kind: JobKind
) -> Job | None:
    """Finds a queued or running job of a kind for the hotel.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.
        kind (JobKind): The kind.

    Returns:
        Job | None: The job, or None if there isn't one.
    """
    return await session.scalar(
        select(Job).where(
            Job.hotel_id == hotel_id,
            Job.kind == kind,
            Job.status.in_(_UNFINISHED),
        )
    )


async def kind_activity_in_city(
    session: AsyncSession, *, city_id: int, kind: JobKind
) -> tuple[datetime | None, bool]:
    """Says when a kind of job last finished in a city, and if one is running.

    Counts every hotel in the city. A finished job counts whatever its status,
    since one that stopped or failed may have saved some chunks; a cancelled
    one never ran.

    Args:
        session (AsyncSession): The database session.
        city_id (int): The city.
        kind (JobKind): The kind.

    Returns:
        tuple[datetime | None, bool]: When the newest one finished (None if
            none has), and whether one is running now.
    """
    finished_at, running = (
        await session.execute(
            select(
                func.max(Job.finished_at).filter(Job.status != JobStatus.CANCELLED),
                func.bool_or(Job.status == JobStatus.RUNNING),
            )
            .join(Hotel, Job.hotel_id == Hotel.id)
            .where(Hotel.city_id == city_id, Job.kind == kind)
        )
    ).one()
    return finished_at, bool(running)


async def last_succeeded_start(
    session: AsyncSession, *, hotel_id: int, kind: JobKind, params: dict[str, Any]
) -> datetime | None:
    """Finds when the newest succeeded job of a kind started.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.
        kind (JobKind): The kind.
        params (dict[str, Any]): Params the job's must contain.

    Returns:
        datetime | None: When it started, or None if none succeeded.
    """
    return await session.scalar(
        select(func.max(Job.started_at)).where(
            Job.hotel_id == hotel_id,
            Job.kind == kind,
            Job.status == JobStatus.SUCCEEDED,
            Job.params.contains(params),
        )
    )


async def count_jobs_since(
    session: AsyncSession,
    *,
    hotel_id: int,
    kind: JobKind,
    params: dict[str, Any],
    since: datetime,
    statuses: Sequence[JobStatus],
) -> int:
    """Counts the jobs of a kind queued since a time, in the given statuses.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.
        kind (JobKind): The kind.
        params (dict[str, Any]): Params the jobs' must contain.
        since (datetime): The earliest creation time that counts.
        statuses (Sequence[JobStatus]): The statuses that count.

    Returns:
        int: How many there are.
    """
    count = await session.scalar(
        select(func.count(Job.id)).where(
            Job.hotel_id == hotel_id,
            Job.kind == kind,
            Job.created_at >= since,
            Job.status.in_(statuses),
            Job.params.contains(params),
        )
    )
    return count or 0


async def latest_finished_job(
    session: AsyncSession,
    *,
    hotel_id: int,
    kind: JobKind,
    params: dict[str, Any],
    status: JobStatus | None = None,
) -> Job | None:
    """Finds the newest finished job of a kind; a cancelled job never ran.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.
        kind (JobKind): The kind.
        params (dict[str, Any]): Params the job's must contain.
        status (JobStatus | None): Only this status; None for any.

    Returns:
        Job | None: The job, or None if there isn't one.
    """
    stmt = select(Job).where(
        Job.hotel_id == hotel_id,
        Job.kind == kind,
        Job.finished_at.is_not(None),
        Job.status != JobStatus.CANCELLED,
        Job.params.contains(params),
    )
    if status is not None:
        stmt = stmt.where(Job.status == status)
    return await session.scalar(stmt.order_by(Job.finished_at.desc()).limit(1))


async def list_finished_jobs_in_city(
    session: AsyncSession,
    *,
    city_id: int,
    kind: JobKind,
    params: dict[str, Any],
) -> Sequence[Job]:
    """Lists finished jobs of a kind for any hotel in a city, oldest first.

    Args:
        session (AsyncSession): The database session.
        city_id (int): The city.
        kind (JobKind): The kind.
        params (dict[str, Any]): Params the jobs' must contain.

    Returns:
        Sequence[Job]: The jobs.
    """
    result = await session.scalars(
        select(Job)
        .join(Hotel, Job.hotel_id == Hotel.id)
        .where(
            Hotel.city_id == city_id,
            Job.finished_at.is_not(None),
            Job.kind == kind,
            Job.params.contains(params),
        )
        .order_by(Job.id)
    )
    return result.all()
