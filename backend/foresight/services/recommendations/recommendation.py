import math
from collections.abc import Mapping
from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from foresight.database.enums import EventCategory, JobKind
from foresight.database.models.hotel import Hotel, RoomType
from foresight.database.models.model import PricingModel
from foresight.database.models.recommendation import RecommendationSnapshot
from foresight.repository import hotel as hotel_repo
from foresight.repository import job as job_repo
from foresight.repository import recommendation as recommendation_repo
from foresight.services.errors import InvalidRequestError
from foresight.services.events import event as event_service
from foresight.services.events.event import NightEvent
from foresight.services.hotels.city import local_date, local_today
from foresight.services.hotels.hotel import get_hotel
from foresight.services.ml.features import LEAD
from foresight.services.pricing.inputs import build_inputs
from foresight.services.pricing.model import get_active_model, load_model
from foresight.services.recommendations.explanation import (
    Explanation,
    explain_rate,
    explanation_from_json,
    explanation_to_json,
    money,
)
from foresight.services.recommendations.feedback import current_feedback

MAX_NIGHTS = 90

# Jobs that change what the model reads when it prices a night. Bookings aren't
# read when serving, so their uploads aren't here; a new model has a new id.
# Any new input source the model reads must add its job kind (decision 0092).
INPUT_JOB_KINDS = (JobKind.EVENTS,)


@dataclass(frozen=True, slots=True)
class Recommendation:
    """One night's rate, why, and what it was priced from.

    Attributes:
        hotel_id (int): The hotel.
        stay_date (date): The night.
        room_type (str): The room type's name.
        room_type_id (int): The room type.
        lead_days (int | None): Days from today it was priced at; None on old
            snapshots.
        recommended_rate (Decimal): The rate, before VAT.
        explanation (Explanation): Why.
        model_id (int): The version that priced it.
        events (list[NightEvent]): The events on the night, largest first.
        events_source (str | None): "fetched" or "missing"; None on old
            snapshots.
        snapshot_id (int | None): None for a past night priced but not saved.
        priced_at (datetime): When the model produced this rate.
        manager_rate (Decimal | None): The rate the manager set; None if they
            haven't. Read live, never stored in a snapshot, so it never
            triggers a new one.
        previous_rate (Decimal | None): The model's rate in the night's
            snapshot before this one; None on its first snapshot. The
            manager's rate never counts.
        previous_priced_at (datetime | None): When that earlier rate was
            priced; None with `previous_rate`.
    """

    hotel_id: int
    stay_date: date
    room_type: str
    room_type_id: int
    lead_days: int | None
    recommended_rate: Decimal
    explanation: Explanation
    model_id: int
    events: list[NightEvent]
    events_source: str | None
    snapshot_id: int | None
    priced_at: datetime
    manager_rate: Decimal | None = None
    previous_rate: Decimal | None = None
    previous_priced_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class _Night:
    """A night's inputs, before any model runs.

    Attributes:
        stay_date (date): The night.
        features (pd.DataFrame): The model's input, one row.
        events (list[NightEvent]): The events on the night.
        events_source (str): "fetched" or "missing".
        inputs (dict[str, Any]): What's stored with the snapshot.
    """

    stay_date: date
    features: pd.DataFrame
    events: list[NightEvent]
    events_source: str
    inputs: dict[str, Any]


@dataclass(frozen=True, slots=True)
class _Scored:
    """What the model said about one night.

    Attributes:
        rate (Decimal): The rate, in cents.
        explanation (Explanation): Why.
    """

    rate: Decimal
    explanation: Explanation


async def get_recommendations(
    session: AsyncSession,
    hotel_id: int,
    *,
    start: date,
    end: date,
) -> list[Recommendation]:
    """Recommends a rate for each night in a range, from the active model.

    Reads only what's already ingested; a night with missing data gets an
    empty input, which the model learned an effect for. Days booked ahead are
    an input: the rate is what the night would sell for if booked today, so a
    future night is priced again each day. A future night's latest snapshot
    is returned while nothing it was priced from has changed (see `_trusted`);
    that's decided from change times alone, so a range that is all trusted
    builds no inputs. The rest are built and scored in one batch and, from
    today on, saved as new snapshots. Past nights keep the snapshot they have
    and are never saved after the fact.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.
        start (date): First night, inclusive.
        end (date): Last night, inclusive.

    Returns:
        list[Recommendation]: One per night, oldest first, for the room type
            the active model prices.

    Raises:
        NotFoundError: Unknown hotel, or no active model.
        InvalidRequestError: `end` before `start`, more than `MAX_NIGHTS`
            nights, or an active model that predates the main room type.
    """
    if end < start:
        raise InvalidRequestError("end must not be before start")
    if (end - start).days + 1 > MAX_NIGHTS:
        raise InvalidRequestError(f"at most {MAX_NIGHTS} nights at a time")

    hotel = await get_hotel(session, hotel_id)
    version_row = await get_active_model(session, hotel.id)
    room_type = await _room_type(session, version_row)
    today = local_today(hotel.city)
    latest = await recommendation_repo.latest_snapshots(
        session, room_type.id, start=start, end=end
    )
    changed = await _inputs_changed(session, hotel)
    days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
    to_price = [
        day
        for day in days
        if (snap := latest.get(day)) is None
        or (day >= today and not _trusted(snap, hotel, version_row, today, changed))
    ]
    nights = await _load_nights(session, hotel, version_row, today, to_price)
    scored = await _score(session, version_row, list(nights.values()), latest)
    out = []
    for day in days:
        night = nights.get(day)
        if night is None:
            out.append(_from_snapshot(latest[day], hotel, room_type))
        elif day >= today:
            result = scored[day]
            snap = await _save(session, hotel, room_type, version_row, night, result)
            out.append(_from_snapshot(snap, hotel, room_type))
        else:
            out.append(_unsaved(hotel, room_type, version_row, night, scored[day]))
    feedback = await current_feedback(session, room_type.id, start=start, end=end)
    rates = feedback.manager_rates
    # Read after saving, so a night priced just now compares with the rate
    # it replaced.
    previous = await recommendation_repo.previous_snapshots(
        session, room_type.id, start=start, end=end
    )
    return [_with_feedback_and_previous(r, rates, previous) for r in out]


def _with_feedback_and_previous(
    rec: Recommendation,
    manager_rates: dict[date, Decimal],
    previous: dict[date, Mapping[str, Any]],
) -> Recommendation:
    """Adds the manager's rate and the model's earlier rate to a night.

    A past night priced now has no snapshot, so it gets no earlier rate.

    Args:
        rec (Recommendation): The night.
        manager_rates (dict[date, Decimal]): The manager's rate per night.
        previous (dict[date, Mapping[str, Any]]): Each night's second newest
            snapshot.

    Returns:
        Recommendation: The night with both added.
    """
    prev = previous.get(rec.stay_date) if rec.snapshot_id is not None else None
    return replace(
        rec,
        manager_rate=manager_rates.get(rec.stay_date),
        previous_rate=prev["rate"] if prev else None,
        previous_priced_at=prev["created_at"] if prev else None,
    )


#          ╭──────────────────────────────────────────────────────────╮
#          │                    Reusing snapshots                     │
#          ╰──────────────────────────────────────────────────────────╯


@dataclass(frozen=True, slots=True)
class _InputsChanged:
    """When what the model reads for a hotel last changed.

    Attributes:
        at (datetime | None): The newest change: a job in `INPUT_JOB_KINDS`
            finishing in the city, or the hotel's own fields changing. None if
            neither has happened.
        ongoing (bool): Such a job is running, so its data is half saved.
    """

    at: datetime | None
    ongoing: bool


async def _inputs_changed(session: AsyncSession, hotel: Hotel) -> _InputsChanged:
    """Finds when what the model reads for the hotel last changed.

    Args:
        session (AsyncSession): The database session.
        hotel (Hotel): The hotel.

    Returns:
        _InputsChanged: The newest change, and whether one is under way.
    """
    times = [hotel.inputs_changed_at]
    ongoing = False
    for kind in INPUT_JOB_KINDS:
        finished_at, running = await job_repo.kind_activity_in_city(
            session, city_id=hotel.city_id, kind=kind
        )
        times.append(finished_at)
        ongoing = ongoing or running
    known = [t for t in times if t is not None]
    return _InputsChanged(max(known) if known else None, ongoing)


def _trusted(
    snap: RecommendationSnapshot,
    hotel: Hotel,
    version_row: PricingModel,
    today: date,
    changed: _InputsChanged,
) -> bool:
    """Says whether a future night's snapshot still holds, without its inputs.

    It holds when it was priced from what the model would read now: the
    active version, today's days booked ahead, and every input source as it
    is. Both times come from the database clock.

    Args:
        snap (RecommendationSnapshot): The night's latest snapshot.
        hotel (Hotel): The hotel, with its city loaded.
        version_row (PricingModel): The active version.
        today (date): Today in the hotel's city.
        changed (_InputsChanged): When the model's inputs last changed.

    Returns:
        bool: True if the snapshot can be returned as it is.
    """
    return (
        snap.model_id == version_row.id
        and local_date(hotel.city, snap.created_at) == today
        and not changed.ongoing
        and (changed.at is None or snap.created_at > changed.at)
    )


#          ╭──────────────────────────────────────────────────────────╮
#          │                          Inputs                          │
#          ╰──────────────────────────────────────────────────────────╯


async def _room_type(session: AsyncSession, version_row: PricingModel) -> RoomType:
    """Gets the room type the active version prices.

    Args:
        session (AsyncSession): The database session.
        version_row (PricingModel): The active version.

    Returns:
        RoomType: The room type.

    Raises:
        InvalidRequestError: The version predates room types and prices none.
    """
    if version_row.room_type_id is None:
        raise InvalidRequestError(
            f"model v{version_row.version} predates the main room type; "
            "train a new version"
        )
    room_type = await hotel_repo.get_room_type(session, version_row.room_type_id)
    assert room_type is not None
    return room_type


async def _load_nights(
    session: AsyncSession,
    hotel: Hotel,
    version_row: PricingModel,
    today: date,
    days: list[date],
) -> dict[date, _Night]:
    """Builds the inputs of the nights to price, from the database only.

    Keeps only the inputs this version trained on. Days booked ahead are
    counted from today; a past night gets 0. The events shown on each night
    are the ones its inputs were built from, so they're loaded once.

    Args:
        session (AsyncSession): The database session.
        hotel (Hotel): The hotel, with its city loaded.
        version_row (PricingModel): The active version.
        today (date): Today in the hotel's city.
        days (list[date]): The nights, oldest first; may be empty.

    Returns:
        dict[date, _Night]: One per night; empty, with nothing read, for no
            nights.
    """
    if not days:
        return {}
    inputs = await build_inputs(
        session, hotel, pd.DataFrame({"stay_date": days}), booked_on=today
    )
    x = inputs.x[version_row.features]
    events = event_service.spread_by_night(inputs.events, days[0], days[-1])
    nights = {}
    for i, day in enumerate(days):
        features = x.iloc[[i]]
        events_source = "fetched" if day in inputs.events_fetched else "missing"
        nights[day] = _Night(
            stay_date=day,
            features=features,
            events=events[day],
            events_source=events_source,
            inputs={
                "features": {k: _plain(v) for k, v in features.iloc[0].items()},
                "events": [_event_json(e) for e in events[day]],
                "events_source": events_source,
            },
        )
    return nights


def _plain(value: Any) -> Any:
    """Turns a feature value into plain JSON.

    Args:
        value (Any): The value, possibly a numpy scalar.

    Returns:
        Any: The value unwrapped; NaN as None.
    """
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    if hasattr(value, "item"):
        return _plain(value.item())
    if isinstance(value, bool | int | float):
        return value
    return None if pd.isna(value) else str(value)


def _event_json(event: NightEvent) -> dict[str, Any]:
    """Stores a night's event as JSON.

    Args:
        event (NightEvent): The event.

    Returns:
        dict[str, Any]: The JSON.
    """
    return {**asdict(event), "category": event.category.value}


def _event_from_json(data: dict[str, Any]) -> NightEvent:
    """Reads a night's event stored by `_event_json`.

    Args:
        data (dict[str, Any]): The JSON.

    Returns:
        NightEvent: The event.
    """
    return NightEvent(**{**data, "category": EventCategory(data["category"])})


#          ╭──────────────────────────────────────────────────────────╮
#          │                         Scoring                          │
#          ╰──────────────────────────────────────────────────────────╯


async def _score(
    session: AsyncSession,
    version_row: PricingModel,
    nights: list[_Night],
    latest: dict[date, RecommendationSnapshot],
) -> dict[date, _Scored]:
    """Prices every night given, running the model once over those that need it.

    A night whose latest snapshot has this version and the same inputs gets
    that snapshot's rate and explanation: the model is deterministic, so it
    would give the same. That's a night priced again only because an input
    source changed somewhere else. The model is loaded only if a night is
    left to score.

    Args:
        session (AsyncSession): The database session.
        version_row (PricingModel): The active version.
        nights (list[_Night]): The nights to price.
        latest (dict[date, RecommendationSnapshot]): Each night's latest
            snapshot, where it has one.

    Returns:
        dict[date, _Scored]: Each night's rate and explanation.
    """
    out: dict[date, _Scored] = {}
    to_score = []
    for night in nights:
        snap = latest.get(night.stay_date)
        if (
            snap is not None
            and snap.model_id == version_row.id
            and snap.inputs == night.inputs
        ):
            out[night.stay_date] = _Scored(
                snap.rate, explanation_from_json(snap.factors)
            )
        else:
            to_score.append(night)
    if not to_score:
        return out
    nights = to_score
    model = await load_model(session, version_row)
    x = pd.concat([n.features for n in nights], ignore_index=True)
    pred = model.predict(x)
    contributions = model.explain(x)
    for i, night in enumerate(nights):
        out[night.stay_date] = _Scored(
            rate=money(float(pred[i])),
            explanation=explain_rate(
                model.intercept, contributions.iloc[i], x.iloc[i], float(pred[i])
            ),
        )
    return out


#          ╭──────────────────────────────────────────────────────────╮
#          │                        Snapshots                         │
#          ╰──────────────────────────────────────────────────────────╯


async def _save(
    session: AsyncSession,
    hotel: Hotel,
    room_type: RoomType,
    version_row: PricingModel,
    night: _Night,
    scored: _Scored,
) -> RecommendationSnapshot:
    """Stores a freshly priced night as a new snapshot.

    Args:
        session (AsyncSession): The database session.
        hotel (Hotel): The hotel.
        room_type (RoomType): The room type.
        version_row (PricingModel): The version that priced it.
        night (_Night): The night and its inputs.
        scored (_Scored): The rate and explanation.

    Returns:
        RecommendationSnapshot: The new snapshot.
    """
    return await recommendation_repo.create_recommendation_snapshot(
        session,
        hotel_id=hotel.id,
        room_type_id=room_type.id,
        stay_date=night.stay_date,
        model_id=version_row.id,
        rate=scored.rate,
        factors=explanation_to_json(scored.explanation),
        inputs=night.inputs,
    )


def _from_snapshot(
    snap: RecommendationSnapshot, hotel: Hotel, room_type: RoomType
) -> Recommendation:
    """Reads a stored snapshot back as a recommendation.

    Args:
        snap (RecommendationSnapshot): The snapshot; old ones have no inputs.
        hotel (Hotel): The hotel.
        room_type (RoomType): The room type.

    Returns:
        Recommendation: The recommendation.
    """
    inputs = snap.inputs or {}
    return Recommendation(
        hotel_id=hotel.id,
        stay_date=snap.stay_date,
        room_type=room_type.name,
        room_type_id=room_type.id,
        lead_days=_lead_days(inputs),
        recommended_rate=snap.rate,
        explanation=explanation_from_json(snap.factors),
        model_id=snap.model_id,
        events=[_event_from_json(e) for e in inputs.get("events", [])],
        events_source=inputs.get("events_source"),
        snapshot_id=snap.id,
        priced_at=snap.created_at,
    )


def _unsaved(
    hotel: Hotel,
    room_type: RoomType,
    version_row: PricingModel,
    night: _Night,
    scored: _Scored,
) -> Recommendation:
    """Builds the recommendation for a past night priced now but not stored.

    Args:
        hotel (Hotel): The hotel.
        room_type (RoomType): The room type.
        version_row (PricingModel): The version that priced it.
        night (_Night): The night and its inputs.
        scored (_Scored): The rate and explanation.

    Returns:
        Recommendation: The recommendation, without a snapshot.
    """
    return Recommendation(
        hotel_id=hotel.id,
        stay_date=night.stay_date,
        room_type=room_type.name,
        room_type_id=room_type.id,
        lead_days=_lead_days(night.inputs),
        recommended_rate=scored.rate,
        explanation=scored.explanation,
        model_id=version_row.id,
        events=night.events,
        events_source=night.events_source,
        snapshot_id=None,
        priced_at=datetime.now(UTC),
    )


def _lead_days(inputs: dict[str, Any]) -> int | None:
    """Reads the days ahead a night was priced at from its stored inputs.

    Args:
        inputs (dict[str, Any]): The snapshot's inputs.

    Returns:
        int | None: The days; None for versions that didn't read them.
    """
    value = inputs.get("features", {}).get(LEAD)
    return None if value is None else int(value)
