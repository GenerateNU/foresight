import asyncio
import time
from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from importlib.metadata import version
from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.ext.asyncio import AsyncSession

from foresight.config import settings
from foresight.database.models.hotel import Hotel
from foresight.database.models.model import PricingModel
from foresight.repository import hotel as hotel_repo
from foresight.repository import model as model_repo
from foresight.services.errors import InvalidRequestError, NotFoundError
from foresight.services.hotels.city import local_today
from foresight.services.hotels.hotel import get_hotel
from foresight.services.ml.ebm import EBMModel, TunedEBMModel
from foresight.services.ml.resources import measure
from foresight.services.pricing.training_data import (
    MAIN_RATE_PLAN,
    MAIN_ROOM_CODE,
    TrainingData,
    combine_identical_rows,
    main_night_range,
    training_data,
    with_manager_rows,
)

ALGORITHM = "ebm"
MIN_TRAINING_ROWS = 120
TARGET = "adr_nett"
LIBS = ("interpret-core", "scikit-learn", "numpy", "pandas", "joblib")

# Loaded versions by id, least recently used first. A version never changes,
# so a copy here can't go stale.
_models: OrderedDict[int, EBMModel] = OrderedDict()


@dataclass(frozen=True, slots=True)
class TrainingResult:
    """A training run's saved version and what it was trained on.

    Attributes:
        version (PricingModel): The saved version.
        activated (bool): Whether it now serves the hotel.
        seconds (float): How long the run took, loading included.
        training_rows (int): Booked rooms plus manager rows.
        training_nights (int): Distinct nights among them.
    """

    version: PricingModel
    activated: bool
    seconds: float
    training_rows: int
    training_nights: int


@dataclass(frozen=True, slots=True)
class PreparedTraining:
    """Everything a fit needs, loaded and with feedback applied; no session.

    Attributes:
        data (TrainingData): Booked rooms plus manager rows.
        feedback_nights (int): Manager rates added as rows.
        began (float): `time.monotonic()` when loading started.
    """

    data: TrainingData
    feedback_nights: int
    began: float


#          ╭──────────────────────────────────────────────────────────╮
#          │                         Training                         │
#          ╰──────────────────────────────────────────────────────────╯


async def check_trainable(
    session: AsyncSession, hotel_id: int, *, start: date | None, end: date | None
) -> Hotel:
    """Fails fast, before a job is queued, if training can't run.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.
        start (date | None): First night to train on; None for the first.
        end (date | None): Last night to train on; None for the last.

    Returns:
        Hotel: The hotel.

    Raises:
        NotFoundError: Unknown hotel.
        InvalidRequestError: start is after end, or no booked nights of the
            main product, up to yesterday, fall in the window.
    """
    hotel = await get_hotel(session, hotel_id)
    if start is not None and end is not None and start > end:
        raise InvalidRequestError(f"start {start} is after end {end}")
    loaded = await main_night_range(session, hotel)
    if loaded is None:
        raise InvalidRequestError(
            f"no {MAIN_ROOM_CODE} {MAIN_RATE_PLAN} bookings are loaded for this "
            "hotel; upload reservations first"
        )
    first, last_booked = loaded
    yesterday = _yesterday(hotel)
    last = min(last_booked, yesterday)
    if (
        last < first
        or (start is not None and start > last)
        or (end is not None and end < first)
    ):
        raise InvalidRequestError(
            f"no past booked nights in the window; training stops at "
            f"{yesterday} and bookings run {first} to {last_booked}"
        )
    return hotel


def _yesterday(hotel: Hotel) -> date:
    """Finds the last night that is over, in the hotel's city.

    Args:
        hotel (Hotel): The hotel, with its city loaded.

    Returns:
        date: Yesterday where the hotel is.
    """
    return local_today(hotel.city) - timedelta(days=1)


async def prepare_training(
    session: AsyncSession, hotel: Hotel, *, start: date | None, end: date | None
) -> PreparedTraining:
    """Loads the training rows and adds the manager's rates.

    The first of three steps (prepare, `fit`, `save_version`), so the caller
    can release its database connection while the model fits. Training only
    reads what's already ingested; it never fetches. EBM holds some rows back
    for its own early stopping, so it needs `MIN_TRAINING_ROWS` booked rooms.

    Booked rooms stop at yesterday in the hotel's city, like the backtest: a
    night still ahead is only partly sold, so its bookings may not show its
    final price. Manager rates on those nights stay, since each one is a
    complete price.

    Args:
        session (AsyncSession): The database session.
        hotel (Hotel): The hotel, with its city loaded.
        start (date | None): First night to train on; None for the first.
        end (date | None): Last night to train on; None for the last. Booked
            rooms stop at yesterday even when this is later; manager rates
            run to this night.

    Returns:
        PreparedTraining: The rows to fit on.

    Raises:
        InvalidRequestError: Too few booked rooms to train on.
    """
    began = time.monotonic()
    yesterday = _yesterday(hotel)
    booked_end = yesterday if end is None else min(end, yesterday)
    data = await training_data(session, hotel, start=start, end=booked_end)
    if len(data.rows) < MIN_TRAINING_ROWS:
        raise InvalidRequestError(
            f"{len(data.rows)} booked rooms to train on; "
            f"need at least {MIN_TRAINING_ROWS}"
        )
    data, feedback_nights = await with_manager_rows(
        session, hotel, data, start=start, end=end
    )
    return PreparedTraining(data, feedback_nights, began)


async def fit(
    prepared: PreparedTraining, params: dict[str, Any]
) -> tuple[dict[str, Any], bytes]:
    """Fits a model on every prepared row.

    Needs no database. CPU-bound for seconds to minutes, so it runs in a
    thread to keep the API answering. Every version learns `TARGET`: each
    booked room's rate per night before VAT.

    Args:
        prepared (PreparedTraining): The rows to fit on.
        params (dict[str, Any]): Settings passed through to the EBM.

    Returns:
        tuple[dict[str, Any], bytes]: The version's metrics, and the
            serialized model.
    """
    data = prepared.data
    metrics, artifact = await asyncio.to_thread(
        _fit, data.x, data.y, data.weights, data.rows, params
    )
    metrics["target"] = TARGET
    metrics["training_rows"] = len(data.rows)
    metrics["training_nights"] = int(data.rows["stay_date"].nunique())
    metrics["feedback_nights"] = prepared.feedback_nights
    metrics["one_off_nights"] = data.one_off_dropped
    return metrics, artifact


async def save_version(
    session: AsyncSession,
    hotel: Hotel,
    prepared: PreparedTraining,
    metrics: dict[str, Any],
    artifact: bytes,
    *,
    description: str | None,
    activate: bool,
) -> TrainingResult:
    """Saves a fitted base model as a new version, active unless told not to.

    Every run makes a new version, so earlier ones stay to compare against.
    Creates the main room type the first time. Does not commit.

    Args:
        session (AsyncSession): The database session.
        hotel (Hotel): The hotel trained.
        prepared (PreparedTraining): The rows it was fit on.
        metrics (dict[str, Any]): What `fit` returned.
        artifact (bytes): The serialized model.
        description (str | None): What this version tries.
        activate (bool): Whether it starts serving.

    Returns:
        TrainingResult: The saved version and what it was trained on.
    """
    rows = prepared.data.rows
    room_type = await hotel_repo.get_or_create_room_type(
        session, hotel_id=hotel.id, name=MAIN_ROOM_CODE
    )
    version_row = await create_version(
        session,
        hotel_id=hotel.id,
        algorithm=ALGORITHM,
        description=description,
        artifact=artifact,
        features=list(prepared.data.x.columns),
        metrics=metrics,
        data_start=rows["stay_date"].min(),
        data_end=rows["stay_date"].max(),
        room_type_id=room_type.id,
        activate=activate,
    )
    return TrainingResult(
        version_row,
        activate,
        round(time.monotonic() - prepared.began, 1),
        len(rows),
        metrics["training_nights"],
    )


async def create_version(
    session: AsyncSession,
    *,
    hotel_id: int,
    algorithm: str,
    description: str | None,
    artifact: bytes,
    features: list[str],
    metrics: dict[str, Any],
    data_start: date,
    data_end: date,
    room_type_id: int,
    activate: bool,
    base_model_id: int | None = None,
) -> PricingModel:
    """Saves a model version, base or tune-up, and activates it if asked.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.
        algorithm (str): `ebm` or `ebm-tuned`.
        description (str | None): What this version tries.
        artifact (bytes): The serialized model.
        features (list[str]): Its input columns, in order.
        metrics (dict[str, Any]): What it was trained on and what it cost.
        data_start (date): First night trained on.
        data_end (date): Last night trained on.
        room_type_id (int): The room type it prices.
        activate (bool): Whether it starts serving.
        base_model_id (int | None): For a tune-up, the version it corrects.

    Returns:
        PricingModel: The saved version.
    """
    version_row = await model_repo.create_model(
        session,
        hotel_id=hotel_id,
        algorithm=algorithm,
        description=description,
        artifact=artifact,
        features=features,
        metrics=metrics,
        lib_versions={lib: version(lib) for lib in LIBS},
        data_start=data_start,
        data_end=data_end,
        room_type_id=room_type_id,
        base_model_id=base_model_id,
    )
    if not activate:
        return version_row
    active = await model_repo.activate_model(session, version_row.id)
    assert active is not None
    return active


#          ╭──────────────────────────────────────────────────────────╮
#          │                         Versions                         │
#          ╰──────────────────────────────────────────────────────────╯


async def list_models(
    session: AsyncSession, hotel_id: int, *, limit: int, offset: int
) -> tuple[Sequence[PricingModel], int]:
    """Lists a hotel's model versions, newest first.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.
        limit (int): Page size.
        offset (int): Rows to skip.

    Returns:
        tuple[Sequence[PricingModel], int]: The page, and the total.

    Raises:
        NotFoundError: The hotel doesn't exist.
    """
    await get_hotel(session, hotel_id)
    return await model_repo.list_models(session, hotel_id, limit=limit, offset=offset)


async def get_model(session: AsyncSession, model_id: int) -> PricingModel:
    """Gets a model version, without its artifact.

    Args:
        session (AsyncSession): The database session.
        model_id (int): The version.

    Returns:
        PricingModel: The version.

    Raises:
        NotFoundError: The version doesn't exist.
    """
    version_row = await model_repo.get_model(session, model_id)
    if version_row is None:
        raise NotFoundError("Pricing model", model_id)
    return version_row


async def get_active_model(session: AsyncSession, hotel_id: int) -> PricingModel:
    """Gets the version serving the hotel.

    Args:
        session (AsyncSession): The database session.
        hotel_id (int): The hotel.

    Returns:
        PricingModel: The active version, without its artifact.

    Raises:
        NotFoundError: The hotel has no active model.
    """
    version_row = await model_repo.get_active_model(session, hotel_id)
    if version_row is None:
        raise NotFoundError("Active pricing model for hotel", hotel_id)
    return version_row


async def activate_model(session: AsyncSession, model_id: int) -> PricingModel:
    """Makes a version the one its hotel serves.

    Args:
        session (AsyncSession): The database session.
        model_id (int): The version.

    Returns:
        PricingModel: The version, now active.

    Raises:
        NotFoundError: The version doesn't exist.
    """
    await get_model(session, model_id)
    version_row = await model_repo.activate_model(session, model_id)
    assert version_row is not None
    return version_row


async def load_model(session: AsyncSession, version_row: PricingModel) -> EBMModel:
    """Loads a version's trained model, ready to predict.

    Kept in memory by id, so each version is fetched once per process. A
    tune-up's artifact holds only its correction, so its base version is
    loaded too and joined to it.

    Args:
        session (AsyncSession): The database session.
        version_row (PricingModel): The version.

    Returns:
        EBMModel: The trained model.

    Raises:
        NotFoundError: The version or its base has no artifact.
        TypeError: The version has a base but isn't a tune-up.
    """
    if (cached := _cached(version_row.id)) is not None:
        return cached
    model = EBMModel.from_bytes(await _artifact(session, version_row.id))
    if version_row.base_model_id is not None:
        if not isinstance(model, TunedEBMModel):
            raise TypeError(f"model {version_row.id} has a base but isn't a tune-up")
        model.attach_base(await _load_base(session, version_row.base_model_id))
    cache_model(version_row.id, model)
    return model


def cache_model(model_id: int, model: EBMModel) -> None:
    """Keeps a version's model in memory, dropping the least recently used.

    For a tune-up, pass it with its base attached.

    Args:
        model_id (int): The version.
        model (EBMModel): Its trained model, ready to predict.
    """
    _models[model_id] = model
    _models.move_to_end(model_id)
    while len(_models) > settings.model_cache_size:
        _models.popitem(last=False)


#          ╭──────────────────────────────────────────────────────────╮
#          │                         Helpers                          │
#          ╰──────────────────────────────────────────────────────────╯


def _cached(model_id: int) -> EBMModel | None:
    """Finds a version's model in memory and marks it recently used.

    Args:
        model_id (int): The version.

    Returns:
        EBMModel | None: The model, or None if it isn't loaded.
    """
    model = _models.get(model_id)
    if model is not None:
        _models.move_to_end(model_id)
    return model


async def _load_base(session: AsyncSession, model_id: int) -> EBMModel:
    """Loads a tune-up's base version, from memory if it's there.

    Args:
        session (AsyncSession): The database session.
        model_id (int): The base version.

    Returns:
        EBMModel: The base's trained model.

    Raises:
        NotFoundError: The base has no artifact.
    """
    if (cached := _cached(model_id)) is not None:
        return cached
    base = EBMModel.from_bytes(await _artifact(session, model_id))
    cache_model(model_id, base)
    return base


async def _artifact(session: AsyncSession, model_id: int) -> bytes:
    """Loads a version's serialized model.

    Args:
        session (AsyncSession): The database session.
        model_id (int): The version.

    Returns:
        bytes: The artifact.

    Raises:
        NotFoundError: The version has no artifact.
    """
    artifact = await model_repo.get_artifact(session, model_id)
    if artifact is None:
        raise NotFoundError("Pricing model", model_id)
    return artifact


def _fit(
    x: pd.DataFrame,
    y: pd.Series,
    weights: np.ndarray,
    rows: pd.DataFrame,
    params: dict[str, Any],
) -> tuple[dict[str, Any], bytes]:
    """Fits on every row and serializes the model.

    Rows the model can't tell apart are merged first, so booked rooms fit in
    a fraction of the time. Accuracy isn't scored here: the model has seen
    every row, so the backtest is where it's measured.

    Args:
        x (pd.DataFrame): The inputs.
        y (pd.Series): The rates.
        weights (np.ndarray): Each row's sample weight.
        rows (pd.DataFrame): The rows, with stay_date.
        params (dict[str, Any]): Settings passed through to the EBM.

    Returns:
        tuple[dict[str, Any], bytes]: The fit's time and memory, plus the
            mean rate, and the serialized model.
    """
    xc, yc, wc, _ = combine_identical_rows(x, y, weights, rows["stay_date"])
    with measure() as cost:
        model = EBMModel(**params).fit(xc, yc, sample_weight=wc)
    return {**cost, "mean_rate": round(float(np.mean(y)), 2)}, model.to_bytes()
