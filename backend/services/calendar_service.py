"""Logique metier du Module 8 : Calendrier personnel (Mensuel, Hebdomadaire, Quotidien)."""

import calendar as pycal
from datetime import date, datetime, timedelta, timezone
from typing import Any

from backend.database.redis_client import get_redis
from backend.models.keys import RedisKeys
from backend.services.task_service import enrich_task
from backend.utils.validators import ValidationError, clean_str, now_utc_ts, validate_choice

CALENDAR_VIEWS = ("month", "week", "day")


def _compute_window(view: str, ref_date: date) -> tuple[date, date]:
    """Calcule la date de debut et de fin de la fenetre selon la vue."""
    if view == "day":
        return ref_date, ref_date
    if view == "week":
        start = ref_date - timedelta(days=ref_date.weekday())
        end = start + timedelta(days=6)
        return start, end
    # month
    _, last_day = pycal.monthrange(ref_date.year, ref_date.month)
    start = date(ref_date.year, ref_date.month, 1)
    end = date(ref_date.year, ref_date.month, last_day)
    return start, end


def get_personal_calendar(user_id: str, view_raw: object = "month", date_raw: object = None) -> dict[str, Any]:
    """Recupere les taches personnelles et collectives d'un etudiant via Redis ZRANGEBYSCORE."""
    view = validate_choice(view_raw or "month", CALENDAR_VIEWS, "vue calendrier")
    date_str = clean_str(date_raw)

    if date_str:
        try:
            ref_date = datetime.strptime(date_str[:10], "%Y-%m-%d").date()
        except ValueError as exc:
            raise ValidationError("Format de date invalide (attendu YYYY-MM-DD).") from exc
    else:
        ref_date = datetime.now(timezone.utc).date()

    start_date, end_date = _compute_window(view, ref_date)
    start_ts = datetime(start_date.year, start_date.month, start_date.day, 0, 0, 0, tzinfo=timezone.utc).timestamp()
    end_ts = datetime(end_date.year, end_date.month, end_date.day, 23, 59, 59, tzinfo=timezone.utc).timestamp()

    r = get_redis()
    zkey = RedisKeys.user_deadlines(user_id)

    # Taches situees dans la fenetre du calendrier
    window_task_ids = r.zrangebyscore(zkey, start_ts, end_ts)
    all_user_task_ids = r.zrange(zkey, 0, -1)

    def _hydrate(ids: list[str]) -> list[dict[str, Any]]:
        if not ids:
            return []
        pipe = r.pipeline(transaction=False)
        for tid in ids:
            pipe.hgetall(RedisKeys.task(tid))
        return [enrich_task(raw) for raw in pipe.execute() if raw]

    events = _hydrate(window_task_ids)
    events.sort(key=lambda t: (t["due_ts"], t["priority"] != "urgente"))

    # Taches en retard globales pour l'alerte calendrier
    all_tasks = _hydrate(all_user_task_ids)
    now_ts = now_utc_ts()
    overdue_tasks = [t for t in all_tasks if t["status"] != "terminee" and t["due_ts"] < now_ts]
    overdue_tasks.sort(key=lambda t: t["due_ts"])

    return {
        "view": view,
        "reference_date": ref_date.isoformat(),
        "range_start": start_date.isoformat(),
        "range_end": end_date.isoformat(),
        "tasks": events,
        "overdue_tasks": overdue_tasks,
        "counts": {
            "in_range": len(events),
            "completed_in_range": sum(1 for t in events if t["status"] == "terminee"),
            "overdue_total": len(overdue_tasks),
        },
    }
