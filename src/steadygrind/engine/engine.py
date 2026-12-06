"""Workout engine – owns the clock and is the only sender of trainer targets."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Awaitable, Callable
from datetime import datetime, timezone
from typing import Any

from steadygrind.config import clamp_incline_pct
from steadygrind.engine.models import (
    EngineState,
    LiveState,
    Stage,
    Workout,
    demo_workout,
    manual_workout,
)
from steadygrind.rides.models import (
    RideRecording,
    RideSample,
    ascent_from_distance_m,
    estimate_kcal,
)
from steadygrind.trainer.base import TrainerLink
from steadygrind.trainer.ftms import BikeData
from steadygrind.trainer.grade import grade_speed_factor

logger = logging.getLogger(__name__)

LiveListener = Callable[[LiveState], Awaitable[None] | None]


class WorkoutEngine:
    def __init__(
        self,
        trainer: TrainerLink,
        *,
        ftp_w: int = 200,
        keepalive_s: float = 10.0,
        erg_zero_cadence_drop: float = 0.5,
        free_ride_resistance_tenths: int = 20,
        incline_pct: float = 0.0,
        auto_pause_idle_s: float = 3.0,
        auto_resume_cadence_rpm: float = 5.0,
        clock: Callable[[], float] | None = None,
        heart_rate: Any | None = None,
        click: Any | None = None,
    ) -> None:
        self._trainer = trainer
        self._heart_rate = heart_rate
        self._click = click
        self._ftp_w = ftp_w
        self._keepalive_s = keepalive_s
        self._erg_drop = erg_zero_cadence_drop
        self._free_resistance = free_ride_resistance_tenths
        self._incline_pct = clamp_incline_pct(incline_pct)
        self._last_sent_incline: float | None = None
        self._auto_pause_idle_s = max(1.0, float(auto_pause_idle_s))
        self._auto_resume_cadence = max(1.0, float(auto_resume_cadence_rpm))
        self._clock = clock or time.monotonic

        self._state = EngineState.IDLE
        self._workout: Workout | None = None
        self._stage_index = 0
        self._stage_elapsed = 0.0
        self._total_elapsed = 0.0
        self._intensity_pct = 100
        self._last_sent_w: int | None = None
        self._last_send_at = 0.0
        self._zero_cadence_s = 0.0
        self._cadence_drop_active = False
        self._pause_source: str | None = None  # "user" | "trainer"
        self._message: str | None = None

        self._power = 0
        self._cadence = 0.0
        self._raw_speed = 0.0
        self._speed = 0.0
        self._grade_adjusts_distance = False
        self._distance_m = 0.0
        self._ascent_m = 0.0
        self._trainer_distance_m: float | None = None
        self._trainer_distance_baseline: float | None = None
        self._power_window: list[int] = []

        self._ride_started_at: datetime | None = None
        self._ride_samples: list[RideSample] = []
        self._ride_power_sum = 0
        self._ride_power_count = 0

        self._tick_task: asyncio.Task[None] | None = None
        self._metrics_task: asyncio.Task[None] | None = None
        self._listeners: list[LiveListener] = []
        self._lock = asyncio.Lock()

    def add_listener(self, listener: LiveListener) -> None:
        self._listeners.append(listener)

    async def set_trainer(self, trainer: TrainerLink) -> None:
        """Hot-swap trainer link (only when idle / finished). Restarts metrics loop."""
        if self._state in (
            EngineState.RUNNING,
            EngineState.PAUSED,
            EngineState.RECONNECTING,
            EngineState.LOADED,
        ):
            raise RuntimeError("cannot switch trainer while a session is active")
        if self._metrics_task is not None:
            self._metrics_task.cancel()
            try:
                await self._metrics_task
            except asyncio.CancelledError:
                pass
            self._metrics_task = None
        self._trainer = trainer
        self._last_sent_w = None
        if trainer.connected:
            self._ensure_tasks()

    async def notify_trainer_reconnected(self) -> None:
        """Restart metrics and resume after a mid-ride TCP reconnect."""
        if self._state != EngineState.RECONNECTING:
            return
        # Metrics loop exits when DirCon drops; spawn a fresh one on the live link.
        if self._metrics_task is not None and not self._metrics_task.done():
            self._metrics_task.cancel()
            try:
                await self._metrics_task
            except asyncio.CancelledError:
                pass
        self._metrics_task = None
        self._last_sent_w = None
        self._last_sent_incline = None
        self._ensure_tasks()
        await self.on_connection_restored()

    @property
    def live(self) -> LiveState:
        return self._build_live()

    @property
    def workout(self) -> Workout | None:
        return self._workout

    def load(self, workout: Workout) -> None:
        if self._state in (
            EngineState.RUNNING,
            EngineState.PAUSED,
            EngineState.RECONNECTING,
        ):
            raise RuntimeError("cannot load while a session is active")
        # Allow starting a new ride after Finished without a full reset dance
        self._workout = workout
        self._stage_index = 0
        self._stage_elapsed = 0.0
        self._total_elapsed = 0.0
        self._intensity_pct = 100
        self._last_sent_w = None
        self._zero_cadence_s = 0.0
        self._cadence_drop_active = False
        self._pause_source = None
        self._message = None
        self._state = EngineState.LOADED

    async def prepare_new_session(self) -> None:
        """Stop a finished/active session so a new workout can be loaded."""
        if self._state in (
            EngineState.RUNNING,
            EngineState.PAUSED,
            EngineState.RECONNECTING,
            EngineState.FINISHED,
        ):
            await self.stop()
            self._state = EngineState.IDLE
            self._workout = None
            # Tick loop exits on FINISHED; clear so start() can spawn fresh tasks
            if self._tick_task and self._tick_task.done():
                self._tick_task = None
            if self._metrics_task and self._metrics_task.done():
                self._metrics_task = None

    def load_demo(self) -> Workout:
        w = demo_workout(self._ftp_w)
        self.load(w)
        return w

    def load_manual(self, target_w: int = 100) -> Workout:
        w = manual_workout(target_w)
        self.load(w)
        return w

    @property
    def is_manual(self) -> bool:
        return bool(self._workout and self._workout.id == "manual")

    async def start(self) -> None:
        async with self._lock:
            if self._state != EngineState.LOADED or not self._workout:
                raise RuntimeError("no workout loaded")
            if not self._trainer.connected:
                raise RuntimeError("trainer not connected")
            await self._trainer.request_control()
            await self._trainer.start_resume()
            self._state = EngineState.RUNNING
            self._last_sent_w = None
            self._last_sent_incline = None
            self._ride_started_at = datetime.now(timezone.utc)
            self._ride_samples = []
            self._ride_power_sum = 0
            self._ride_power_count = 0
            self._distance_m = 0.0
            self._ascent_m = 0.0
            self._grade_adjusts_distance = self._grade_changes_speed()
            self._trainer_distance_baseline = None
            # Re-baseline against the next Indoor Bike Total Distance reading.
            if self._trainer_distance_m is not None:
                self._trainer_distance_baseline = self._trainer_distance_m
            await self._apply_incline(force=True)
            await self._send_target(force=True)
            self._ensure_tasks()
        await self._publish()

    def take_ride_recording(self) -> RideRecording | None:
        """Snapshot for saving on Stop. None when elapsed is under 1 s."""
        if self._ride_started_at is None or self._total_elapsed < 1.0:
            return None
        avg: int | None = None
        if self._ride_power_count:
            avg = int(round(self._ride_power_sum / self._ride_power_count))
        name = self._workout.name if self._workout else None
        duration = float(self._total_elapsed)
        samples = list(self._ride_samples)
        return RideRecording(
            started_at=self._ride_started_at,
            ended_at=datetime.now(timezone.utc),
            duration_s=duration,
            avg_power_w=avg,
            workout_name=name,
            samples=samples,
            kcal=estimate_kcal(
                samples=samples, avg_power_w=avg, duration_s=duration
            ),
            distance_m=float(self._distance_m),
            ascent_m=float(self._ascent_m),
        )

    async def pause(self) -> None:
        async with self._lock:
            if self._state != EngineState.RUNNING:
                return
            self._state = EngineState.PAUSED
            self._pause_source = "user"
            self._message = None
            await self._trainer.set_resistance(self._free_resistance)
            await self._trainer.stop_pause(pause=True)
            self._last_sent_w = None
        await self._publish()

    async def resume(self) -> None:
        async with self._lock:
            if self._state not in (EngineState.PAUSED, EngineState.RECONNECTING):
                return
            if not self._trainer.connected:
                raise RuntimeError("trainer not connected")
            await self._trainer.request_control()
            await self._trainer.start_resume()
            self._state = EngineState.RUNNING
            self._pause_source = None
            self._message = None
            self._zero_cadence_s = 0.0
            self._last_sent_incline = None
            self._ensure_tasks()
            await self._apply_incline(force=True)
            await self._send_target(force=True)
        await self._publish()

    async def stop(self) -> None:
        async with self._lock:
            if self._state in (EngineState.IDLE, EngineState.FINISHED):
                return
            self._state = EngineState.FINISHED
            try:
                await self._trainer.stop_pause(pause=False)
            except Exception as exc:  # noqa: BLE001
                logger.warning("stop command failed: %s", exc)
            self._last_sent_w = None
        await self._publish()

    async def skip(self) -> None:
        async with self._lock:
            if not self._workout or self._state not in (
                EngineState.RUNNING,
                EngineState.PAUSED,
            ):
                return
            if self._stage_index >= len(self._workout.stages) - 1:
                self._state = EngineState.FINISHED
            else:
                self._stage_index += 1
                self._stage_elapsed = 0.0
                if self._state == EngineState.RUNNING:
                    await self._send_target(force=True)
        await self._publish()

    async def previous(self) -> None:
        async with self._lock:
            if not self._workout or self._state not in (
                EngineState.RUNNING,
                EngineState.PAUSED,
            ):
                return
            if self._stage_index > 0:
                self._stage_index -= 1
            self._stage_elapsed = 0.0
            if self._state == EngineState.RUNNING:
                await self._send_target(force=True)
        await self._publish()

    async def set_incline(self, pct: float) -> None:
        """Set trainer grade (%). Sent while a ride is running or reconnecting."""
        async with self._lock:
            self._incline_pct = clamp_incline_pct(pct)
            if self._grade_changes_speed():
                # KICKR Total Distance keeps the flat ERG model, so keep integrating.
                self._grade_adjusts_distance = True
            self._speed = self._displayed_speed()
            if (
                self._state in (EngineState.RUNNING, EngineState.RECONNECTING)
                and self._trainer.connected
            ):
                await self._apply_incline(force=True)
        await self._publish()

    async def adjust_incline(self, delta: float) -> None:
        await self.set_incline(self._incline_pct + float(delta))

    async def adjust_intensity(self, delta: int) -> None:
        async with self._lock:
            self._intensity_pct = max(50, min(150, self._intensity_pct + delta))
            if self._state == EngineState.RUNNING:
                await self._send_target(force=True)
        await self._publish()

    async def set_target_watts(self, watts: int) -> None:
        """Set an absolute ERG target (manual mode, or override current stage)."""
        async with self._lock:
            if self._state not in (
                EngineState.RUNNING,
                EngineState.PAUSED,
                EngineState.LOADED,
            ):
                raise RuntimeError("no active session")
            stage = self._current_stage()
            if stage is None:
                raise RuntimeError("no stage")
            watts = max(0, min(2000, int(watts)))
            stage.target_mode = "erg"
            stage.target_w = watts
            stage.start_w = None
            stage.end_w = None
            stage.name = f"Hold {watts} W" if self.is_manual else stage.name
            self._intensity_pct = 100
            if self._state == EngineState.RUNNING:
                await self._send_target(force=True)
        await self._publish()

    async def adjust_target_watts(self, delta: int) -> None:
        stage = self._current_stage()
        current = 0
        if stage and stage.target_w is not None:
            current = int(stage.target_w * self._intensity_pct / 100.0)
        elif self._last_sent_w is not None:
            current = self._last_sent_w
        await self.set_target_watts(current + int(delta))

    async def on_connection_lost(self) -> None:
        async with self._lock:
            if self._state != EngineState.RUNNING:
                return
            # Metrics ended but TCP still up — keep the clock moving and
            # respawn the metrics task instead of freezing in Reconnecting.
            if self._trainer.connected:
                self._message = "Trainer metrics hiccup — retrying"
                self._ensure_tasks()
            else:
                self._state = EngineState.RECONNECTING
                self._message = "Reconnecting — trainer link lost"
        await self._publish()

    async def on_connection_restored(self) -> None:
        async with self._lock:
            if self._state != EngineState.RECONNECTING:
                return
            if not self._trainer.connected:
                return
            control_ok = True
            try:
                await self._trainer.request_control()
                await self._trainer.start_resume()
                self._last_sent_incline = None
                await self._apply_incline(force=True)
                await self._send_target(force=True)
            except Exception as exc:  # noqa: BLE001
                # Control-point writes can fail while notifications still flow.
                # Prefer a live clock over an indefinite Reconnecting freeze.
                control_ok = False
                logger.warning("connection restore control failed: %s", exc)
            if self._trainer.connected:
                self._state = EngineState.RUNNING
                self._pause_source = None
                self._message = (
                    None
                    if control_ok
                    else "Trainer briefly ignored target — retrying"
                )
                self._zero_cadence_s = 0.0
                self._ensure_tasks()
            else:
                self._state = EngineState.RECONNECTING
                self._message = "Reconnecting — trainer link unstable"
        await self._publish()

    def update_metrics(self, data: BikeData) -> None:
        if data.power_w is not None:
            self._power_window.append(data.power_w)
            self._power_window = self._power_window[-3:]
            self._power = int(sum(self._power_window) / len(self._power_window))
        if data.cadence_rpm is not None:
            self._cadence = data.cadence_rpm
        if data.speed_kph is not None:
            self._raw_speed = float(data.speed_kph)
            self._speed = self._displayed_speed()
        if data.distance_m is not None and not self._grade_adjusts_distance:
            self._trainer_distance_m = float(data.distance_m)
            if (
                self._state == EngineState.RUNNING
                and self._trainer_distance_baseline is None
            ):
                self._trainer_distance_baseline = self._trainer_distance_m

    async def shutdown(self) -> None:
        for task in (self._tick_task, self._metrics_task):
            if task:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
        self._tick_task = None
        self._metrics_task = None

    def _ensure_tasks(self) -> None:
        if self._tick_task is None or self._tick_task.done():
            self._tick_task = asyncio.create_task(self._tick_loop())
        if self._metrics_task is None or self._metrics_task.done():
            self._metrics_task = asyncio.create_task(self._metrics_loop())

    async def _tick_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(1.0)
                try:
                    async with self._lock:
                        if (
                            self._state == EngineState.RECONNECTING
                            and self._trainer.connected
                        ):
                            # Transient write failures or a quiet reconnect left us
                            # stuck with a frozen clock — try to resume in place.
                            control_ok = True
                            try:
                                await self._trainer.request_control()
                                self._last_sent_incline = None
                                await self._apply_incline(force=True)
                                await self._send_target(force=True)
                            except Exception as exc:  # noqa: BLE001
                                control_ok = False
                                logger.warning(
                                    "tick reconnect recovery failed: %s", exc
                                )
                            if self._trainer.connected:
                                self._state = EngineState.RUNNING
                                self._pause_source = None
                                self._message = (
                                    None
                                    if control_ok
                                    else "Trainer briefly ignored target — retrying"
                                )
                                self._zero_cadence_s = 0.0
                                self._ensure_tasks()
                        if self._state == EngineState.RUNNING:
                            await self._on_tick()
                    await self._publish()
                except asyncio.CancelledError:
                    raise
                except Exception as exc:  # noqa: BLE001
                    # Never let one bad tick kill the workout clock forever.
                    logger.warning("tick loop iteration failed: %s", exc)
                if self._state == EngineState.FINISHED:
                    break
        except asyncio.CancelledError:
            raise

    async def _metrics_loop(self) -> None:
        lost = False
        try:
            async for data in self._trainer.live_metrics():
                self.update_metrics(data)
                await self._sync_trainer_pause_state()
            # Generator returned (disconnect / sentinel) — notify while riding.
            lost = True
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001
            logger.warning("metrics loop ended: %s", exc)
            lost = True
        finally:
            # Clear before on_connection_lost so _ensure_tasks can respawn.
            if self._metrics_task is asyncio.current_task():
                self._metrics_task = None
        if lost:
            await self.on_connection_lost()

    def _trainer_reports_paused(self) -> bool:
        return bool(getattr(self._trainer, "paused", False))

    async def _sync_trainer_pause_state(self) -> None:
        """Auto-pause/resume the workout when the trainer stops or starts again."""
        changed = False
        async with self._lock:
            trainer_paused = self._trainer_reports_paused()
            pedaling = self._cadence >= self._auto_resume_cadence

            if self._state == EngineState.RUNNING and trainer_paused:
                self._state = EngineState.PAUSED
                self._pause_source = "trainer"
                self._message = "Paused — trainer stopped"
                changed = True
            elif (
                self._state == EngineState.PAUSED
                and self._pause_source == "trainer"
                and not trainer_paused
                and pedaling
            ):
                self._state = EngineState.RUNNING
                self._pause_source = None
                self._message = None
                self._zero_cadence_s = 0.0
                try:
                    await self._send_target(force=True)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("auto-resume target failed: %s", exc)
                changed = True
        if changed:
            await self._publish()

    async def _on_tick(self) -> None:
        assert self._workout is not None
        stage = self._current_stage()

        pedaling = self._cadence >= self._auto_resume_cadence
        if not pedaling:
            self._zero_cadence_s += 1.0
        else:
            self._zero_cadence_s = 0.0
            self._cadence_drop_active = False

        # No pedaling → freeze workout clock (do not start / advance) until cadence returns
        if self._zero_cadence_s >= self._auto_pause_idle_s:
            self._state = EngineState.PAUSED
            self._pause_source = "trainer"
            self._message = "Paused — waiting for pedaling"
            return

        if not pedaling:
            return

        self._stage_elapsed += 1.0
        self._total_elapsed += 1.0
        self._accumulate_distance(1.0)
        self._append_ride_sample()

        if stage and stage.duration_s is not None and self._stage_elapsed >= stage.duration_s:
            if self._stage_index >= len(self._workout.stages) - 1:
                self._state = EngineState.FINISHED
                try:
                    await self._trainer.stop_pause(pause=False)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("finish stop failed: %s", exc)
                return
            self._stage_index += 1
            self._stage_elapsed = 0.0
            await self._send_target(force=True)
            return

        await self._send_target(force=False)

    async def _apply_incline(self, *, force: bool) -> None:
        if (
            not force
            and self._last_sent_incline is not None
            and abs(self._last_sent_incline - self._incline_pct) < 0.05
        ):
            return
        if not self._trainer.connected:
            return
        try:
            await self._trainer.set_incline(self._incline_pct)
            self._last_sent_incline = self._incline_pct
        except Exception as exc:  # noqa: BLE001
            logger.warning("set incline failed: %s", exc)

    async def _send_target(self, *, force: bool) -> None:
        stage = self._current_stage()
        if stage is None:
            return
        target = self._compute_target(stage)

        if self._zero_cadence_s >= 3.0 and stage.target_mode in ("erg", "ramp"):
            self._cadence_drop_active = True
            target = int(target * self._erg_drop)

        now = self._clock()
        if (
            not force
            and self._last_sent_w is not None
            and abs(target - self._last_sent_w) < 1
            and (now - self._last_send_at) < self._keepalive_s
        ):
            return

        try:
            if stage.target_mode == "resistance":
                await self._trainer.set_resistance(
                    stage.resistance_pct or self._free_resistance
                )
            else:
                await self._trainer.set_target_power(target)
            self._last_sent_w = target
            self._last_send_at = now
            # A target-power write puts the KICKR back in ERG and drops grade.
            # Send inclination again so the grade is the last command.
            await self._apply_incline(force=True)
        except Exception as exc:  # noqa: BLE001
            logger.warning("send target failed: %s", exc)
            # Only freeze the clock when the TCP link is actually gone. A
            # transient FTMS write timeout must not leave the ride stuck.
            if not self._trainer.connected:
                self._state = EngineState.RECONNECTING
                self._message = "Reconnecting — trainer link lost"
            else:
                self._message = "Trainer briefly ignored target — retrying"

    def _compute_target(self, stage: Stage) -> int:
        factor = self._intensity_pct / 100.0
        if (
            stage.target_mode == "ramp"
            and stage.start_w is not None
            and stage.end_w is not None
        ):
            dur = max(stage.duration_s or 1, 1)
            t = min(self._stage_elapsed / dur, 1.0)
            base = stage.start_w + (stage.end_w - stage.start_w) * t
        else:
            base = float(stage.target_w or 0)
        return max(0, int(round(base * factor)))

    def _current_stage(self) -> Stage | None:
        if not self._workout or not self._workout.stages:
            return None
        if self._stage_index >= len(self._workout.stages):
            return None
        return self._workout.stages[self._stage_index]

    def _build_live(self) -> LiveState:
        stage = self._current_stage()
        remaining: float | None = None
        total_remaining: float | None = None
        next_name: str | None = None
        if self._workout and stage:
            if stage.duration_s is not None:
                remaining = max(0.0, stage.duration_s - self._stage_elapsed)
            # Sum timed remaining stages. An open-ended stage later (common
            # Garmin cooldown) must not blank the whole total — only those
            # open leftovers stay unknown (UI shows ∞ when nothing timed is left).
            left = 0.0
            has_timed = False
            for i, s in enumerate(self._workout.stages):
                if i < self._stage_index:
                    continue
                if s.duration_s is None:
                    continue
                has_timed = True
                if i == self._stage_index:
                    left += max(0.0, s.duration_s - self._stage_elapsed)
                else:
                    left += float(s.duration_s)
            if has_timed:
                total_remaining = left
            if self._stage_index + 1 < len(self._workout.stages):
                next_name = self._workout.stages[self._stage_index + 1].name

        return LiveState(
            engine_state=self._state,
            workout_id=self._workout.id if self._workout else None,
            workout_name=self._workout.name if self._workout else None,
            stage_index=self._stage_index,
            stage_name=stage.name if stage else "",
            stage_count=len(self._workout.stages) if self._workout else 0,
            stage_elapsed_s=self._stage_elapsed,
            stage_remaining_s=remaining,
            total_elapsed_s=self._total_elapsed,
            total_remaining_s=total_remaining,
            target_w=self._last_sent_w
            or (self._compute_target(stage) if stage else 0),
            power_w=self._power,
            cadence_rpm=self._cadence,
            speed_kph=self._speed,
            distance_m=self._distance_m,
            ascent_m=self._ascent_m,
            kcal=self._live_kcal(),
            intensity_pct=self._intensity_pct,
            incline_pct=self._incline_pct,
            next_stage_name=next_name,
            trainer_connected=self._trainer.connected,
            heart_rate_bpm=self._heart_rate_bpm(),
            hr_connected=bool(
                self._heart_rate is not None and self._heart_rate.connected
            ),
            click_connected=bool(
                self._click is not None and self._click.connected
            ),
            message=self._message,
            manual=self.is_manual,
        )

    def _heart_rate_bpm(self) -> int | None:
        if self._heart_rate is None or not self._heart_rate.connected:
            return None
        bpm = self._heart_rate.bpm
        if bpm is None:
            return None
        return int(bpm)

    def _live_kcal(self) -> int | None:
        if self._ride_started_at is None or self._total_elapsed < 1.0:
            return None
        avg: int | None = None
        if self._ride_power_count:
            avg = int(round(self._ride_power_sum / self._ride_power_count))
        return estimate_kcal(
            samples=self._ride_samples,
            avg_power_w=avg,
            duration_s=float(self._total_elapsed),
        )

    def _trainer_models_grade(self) -> bool:
        """Emulator speed already includes grade. A KICKR in ERG mode does not."""
        return bool(getattr(self._trainer, "emulator", False))

    def _grade_changes_speed(self) -> bool:
        return (not self._trainer_models_grade()) and abs(self._incline_pct) >= 0.05

    def _displayed_speed(self) -> float:
        speed = float(self._raw_speed)
        if not self._trainer_models_grade():
            speed *= grade_speed_factor(self._incline_pct)
        return max(0.0, speed)

    def _accumulate_distance(self, dt_s: float) -> None:
        """Advance session distance (trainer Total Distance or speed) and ascent."""
        if dt_s <= 0:
            return
        prev = self._distance_m
        if (
            not self._grade_adjusts_distance
            and self._trainer_distance_baseline is not None
            and self._trainer_distance_m is not None
        ):
            self._distance_m = max(
                0.0, self._trainer_distance_m - self._trainer_distance_baseline
            )
        else:
            # Instantaneous speed is km/h → metres over dt_s.
            self._distance_m += max(0.0, float(self._speed)) * (1000.0 / 3600.0) * dt_s
        delta = max(0.0, self._distance_m - prev)
        if delta > 0 and self._incline_pct > 0:
            self._ascent_m += ascent_from_distance_m(delta, self._incline_pct)

    def _append_ride_sample(self) -> None:
        power = int(self._power)
        self._ride_power_sum += power
        self._ride_power_count += 1
        target = self._last_sent_w
        if target is None:
            stage = self._current_stage()
            target = self._compute_target(stage) if stage else 0
        self._ride_samples.append(
            RideSample(
                elapsed_s=float(self._total_elapsed),
                power_w=power,
                cadence_rpm=float(self._cadence),
                speed_kph=float(self._speed),
                heart_rate_bpm=self._heart_rate_bpm(),
                target_w=int(target or 0),
            )
        )

    async def _publish(self) -> None:
        live = self._build_live()
        for listener in list(self._listeners):
            try:
                result = listener(live)
                if asyncio.iscoroutine(result):
                    await result
            except Exception as exc:  # noqa: BLE001
                logger.debug("listener error: %s", exc)
