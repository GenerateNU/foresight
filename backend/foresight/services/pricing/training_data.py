from dataclasses import dataclass
from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from foresight.config import settings
from foresight.database.models.hotel import Hotel, RoomType
from foresight.repository import booking as booking_repo
from foresight.repository import hotel as hotel_repo
from foresight.services.bookings.rows import BOOKING_ROW_COLUMNS, booking_rows
from foresight.services.hotels.city import local_date, local_today
from foresight.services.ml.features import FEATURES
from foresight.services.pricing.inputs import build_inputs
from foresight.services.recommendations.feedback import current_feedback

MAIN_ROOM_CODE = "DOUBLE"
MAIN_RATE_PLAN = "BAR_RO"
MANAGER_SHARE = 0.25


@dataclass(frozen=True, slots=True)
class TrainingData:
    """Booked rooms, one row per room per night, oldest night first.

    Attributes:
        rows (pd.DataFrame): stay_date, booked_on and rate; one per row of x.
        x (pd.DataFrame): The model's inputs, in FEATURES order.
        y (pd.Series): Each room's rate per night before VAT.
        weights (np.ndarray): 1 per booked room; manager rows more.
        one_off_dropped (int): Nights left out as one-off.
    """

    rows: pd.DataFrame
    x: pd.DataFrame
    y: pd.Series
    weights: np.ndarray
    one_off_dropped: int


async def training_data(
    session: AsyncSession,
    hotel: Hotel,
    *,
    start: date | None,
    end: date | None,
) -> TrainingData:
    """Loads the hotel's booked rooms in a range, with their inputs.

    One row per booked room per night, from live bookings of the one product
    the model prices: Guestline's DOUBLE room, room only (`MAIN_ROOM_CODE`,
    `MAIN_RATE_PLAN`). Half of Beresford's room-nights are DOUBLE, and
    breakfast adds about €27 a night, so mixing room types and plans would
    blur the price. A night's rows are its rooms sold, so how full it was is
    already in how much it counts, and each room weighs 1. Nights the manager
    tagged one-off are left out. The one place training data is prepared, so
    `train` and the backtest see the same inputs. Reads only; the room type
    may not exist yet.

    Args:
        session (AsyncSession): The database session.
        hotel (Hotel): The hotel, with its city loaded.
        start (date | None): First night, inclusive; None for the first
            booked one.
        end (date | None): Last night, inclusive; None for the last booked
            one.

    Returns:
        TrainingData: The rows and their inputs.
    """
    loaded = await main_night_range(session, hotel)
    if loaded is None:
        booked = pd.DataFrame(columns=pd.Index(BOOKING_ROW_COLUMNS))
    else:
        first, last = loaded
        booked = await booking_rows(
            session,
            hotel.id,
            start=max(first, start) if start else first,
            end=min(last, end) if end else last,
            room_type_code=MAIN_ROOM_CODE,
            rate_plan=MAIN_RATE_PLAN,
        )
    room_type = await main_room_type(session, hotel)
    feedback = await current_feedback(
        session, room_type.id if room_type else None, start=start, end=end
    )
    booked, one_off_dropped = _drop_one_off(booked, feedback.one_off_nights)
    inputs = await build_inputs(session, hotel, booked, booked_on=booked["booked_on"])
    return TrainingData(
        rows=booked,
        x=inputs.x[FEATURES],
        y=booked["rate"].astype(float),
        weights=np.ones(len(booked)),
        one_off_dropped=one_off_dropped,
    )


async def with_manager_rows(
    session: AsyncSession,
    hotel: Hotel,
    data: TrainingData,
    *,
    start: date | None,
    end: date | None,
) -> tuple[TrainingData, int]:
    """Adds one row per current manager rate to the booked rooms.

    A manager rate is the price for booking that night on the day they set it,
    so it's a row booked that day, next to the night's real sales. It weighs
    MANAGER_SHARE of the night's booked rooms, so one rate isn't drowned out
    by the night's sales, and at least 1, so a future night with no bookings
    yet still counts. Then, if `manager_rate_half_life_days` is set, the
    weight is cut by how long ago the rate was saved (see `age_fade`), so old
    rates can fall below 1.

    Args:
        session (AsyncSession): The database session.
        hotel (Hotel): The hotel being trained.
        data (TrainingData): Its booked rooms.
        start (date | None): First night whose rate counts; None for all.
        end (date | None): Last night whose rate counts; None for all.

    Returns:
        tuple[TrainingData, int]: The rows with the manager's added, oldest
            night first, and how many manager rates were added.
    """
    room_type = await main_room_type(session, hotel)
    feedback = await current_feedback(
        session, room_type.id if room_type else None, start=start, end=end
    )
    rows = pd.DataFrame(
        [
            (f.stay_date, local_date(hotel.city, f.created_at), float(f.rate))
            for f in feedback.training_rates
        ],
        columns=pd.Index(["stay_date", "booked_on", "rate"]),
    )
    if rows.empty:
        return data, 0
    inputs = await build_inputs(session, hotel, rows, booked_on=rows["booked_on"])
    x_manager = inputs.x[list(data.x.columns)]
    rooms = data.rows.groupby("stay_date").size()
    booked = rows["stay_date"].map(rooms).fillna(0).to_numpy(float)
    weights = np.maximum(MANAGER_SHARE * booked, 1.0) * age_fade(
        rows["booked_on"], local_today(hotel.city), settings.manager_rate_half_life_days
    )
    combined = pd.concat([data.rows, rows], ignore_index=True)
    order = combined["stay_date"].argsort(kind="stable").to_numpy()
    merged = TrainingData(
        rows=combined.iloc[order].reset_index(drop=True),
        x=pd.concat([data.x, x_manager], ignore_index=True)
        .iloc[order]
        .reset_index(drop=True),
        y=pd.concat([data.y, rows["rate"]], ignore_index=True)
        .iloc[order]
        .reset_index(drop=True),
        weights=np.concatenate([data.weights, weights])[order],
        one_off_dropped=data.one_off_dropped,
    )
    return merged, len(rows)


def age_fade(
    saved_on: pd.Series, today: date, half_life_days: float | None
) -> np.ndarray:
    """How much each manager rate still counts, by how long ago it was saved.

    Args:
        saved_on (pd.Series): The day each rate was saved.
        today (date): Today, in the hotel's time.
        half_life_days (float | None): Days for a rate to lose half its
            weight; None for no fade.

    Returns:
        np.ndarray: One per rate: 1 with no fade, else 0.5 ** (age / half-life).
    """
    if half_life_days is None:
        return np.ones(len(saved_on))
    age = (pd.Timestamp(today) - pd.to_datetime(saved_on)).dt.days.to_numpy(float)
    return 0.5 ** (np.maximum(age, 0) / half_life_days)


async def main_room_type(session: AsyncSession, hotel: Hotel) -> RoomType | None:
    """Finds the room type the model prices, named after `MAIN_ROOM_CODE`.

    Args:
        session (AsyncSession): The database session.
        hotel (Hotel): The hotel.

    Returns:
        RoomType | None: The room type, or None before the hotel's first
            training run creates it.
    """
    return await hotel_repo.find_room_type(session, hotel.id, MAIN_ROOM_CODE)


async def main_night_range(
    session: AsyncSession, hotel: Hotel
) -> tuple[date, date] | None:
    """Finds the first and last night the main product's bookings cover.

    Args:
        session (AsyncSession): The database session.
        hotel (Hotel): The hotel.

    Returns:
        tuple[date, date] | None: The nights, or None without bookings.
    """
    return await booking_repo.booked_night_range(
        session, hotel.id, room_type_code=MAIN_ROOM_CODE, rate_plan=MAIN_RATE_PLAN
    )


def combine_identical_rows(
    x: pd.DataFrame, y: pd.Series, weights: np.ndarray, stay_date: pd.Series
) -> tuple[pd.DataFrame, pd.Series, np.ndarray, np.ndarray]:
    """Merges rows the model can't tell apart: the same night and inputs.

    Booked rooms for one night that were booked on the same day have identical
    inputs. One row with their weighted mean rate and summed weight gives the
    same squared-error fit as one row each, in a fraction of the time. Nights
    are never merged with each other, and merged rows keep the input's order.

    Args:
        x (pd.DataFrame): The model's inputs, oldest first.
        y (pd.Series): The rate of each row.
        weights (np.ndarray): Each row's sample weight.
        stay_date (pd.Series): Each row's night, aligned with x.

    Returns:
        tuple[pd.DataFrame, pd.Series, np.ndarray, np.ndarray]: The merged
            rows' inputs, rates and weights, still oldest first, and for each
            input row the position of the merged row it went into.
    """
    keys = pd.concat(
        [pd.Series(stay_date.to_numpy(), index=x.index, name="_stay_date"), x],
        axis=1,
    )
    group = (
        keys.groupby(list(keys.columns), sort=False, dropna=False, observed=True)
        .ngroup()
        .to_numpy()
    )
    w = pd.Series(np.asarray(weights, dtype=float))
    total = w.groupby(group).sum()
    rate = (pd.Series(y.to_numpy(float)) * w).groupby(group).sum() / total
    first = pd.Series(np.arange(len(x))).groupby(group).first().to_numpy()
    return (
        x.iloc[first].reset_index(drop=True),
        rate.reset_index(drop=True).rename(y.name),
        total.to_numpy(),
        group,
    )


def _drop_one_off(booked: pd.DataFrame, one_off: set[date]) -> tuple[pd.DataFrame, int]:
    """Drops the booked rooms of nights the manager tagged one-off.

    Args:
        booked (pd.DataFrame): Booked rooms, with a stay_date column.
        one_off (set[date]): The one-off nights.

    Returns:
        tuple[pd.DataFrame, int]: The rooms kept, and how many nights were
            dropped.
    """
    keep = ~booked["stay_date"].isin(one_off)
    dropped = int(booked.loc[~keep, "stay_date"].nunique())
    return booked.loc[keep].reset_index(drop=True), dropped
