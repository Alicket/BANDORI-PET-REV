//! Head tracking and mutual gaze (spec §2.7, constants verified in
//! `BANDORI-PET-REV-behavior-spec.md` §9).

use crate::BehaviorContext;

/// Where the character should look.
#[derive(Debug, Clone, Copy, PartialEq)]
pub enum GazeTarget {
    /// A screen-space point (peer window center).
    Screen((f32, f32)),
    /// A point in this window's local pixel space.
    Local((f32, f32)),
}

/// Maps cursor / peer positions onto the model's drag parameters.
#[derive(Debug, Clone, Default)]
pub struct HeadTracker {
    drag: (f32, f32),
    target_drag: (f32, f32),
    last_local: Option<(f32, f32)>,
    recenter_from: Option<(f32, f32)>,
    recenter_elapsed: f64,
    recentering: bool,
    smoothing_ms: u32,
    vertical_correction_percent: u32,
}

impl HeadTracker {
    /// Dead zone (squared): 4 px.
    pub const DEADZONE_SQ: f32 = 16.0;
    /// Recenter duration in seconds.
    pub const RECENTER_SECS: f64 = 0.3;
    const SMOOTHING_EPSILON: f32 = 1e-4;

    /// Current drag value in normalized `-1..=1` coordinates.
    pub fn drag(&self) -> (f32, f32) {
        self.drag
    }

    /// Sets the additional damping time applied to mouse and mutual-gaze targets.
    pub fn set_smoothing_ms(&mut self, smoothing_ms: u32) {
        let next = smoothing_ms.min(500);
        if self.smoothing_ms == next {
            return;
        }
        self.smoothing_ms = next;
        if next == 0 {
            self.drag = self.target_drag;
        }
    }

    fn advance_smoothing(&mut self, dt: f32) -> Option<(f32, f32)> {
        let dx = self.target_drag.0 - self.drag.0;
        let dy = self.target_drag.1 - self.drag.1;
        if dx.abs() <= Self::SMOOTHING_EPSILON && dy.abs() <= Self::SMOOTHING_EPSILON {
            self.drag = self.target_drag;
            return None;
        }
        if self.smoothing_ms == 0 {
            self.drag = self.target_drag;
            return Some(self.drag);
        }
        let dt = dt.max(0.0);
        if dt <= 0.0 {
            return None;
        }
        let time_constant = self.smoothing_ms as f32 / 1000.0;
        let weight = 1.0 - (-dt / time_constant).exp();
        self.drag.0 += dx * weight;
        self.drag.1 += dy * weight;
        if (self.target_drag.0 - self.drag.0).abs() <= Self::SMOOTHING_EPSILON
            && (self.target_drag.1 - self.drag.1).abs() <= Self::SMOOTHING_EPSILON
        {
            self.drag = self.target_drag;
        }
        Some(self.drag)
    }

    pub fn set_vertical_correction_percent(&mut self, percent: u32) {
        self.vertical_correction_percent = percent.min(50);
    }

    fn correct_vertical(y: f32, percent: u32) -> f32 {
        let gain = percent.min(50) as f32 / 100.0;
        if gain <= 0.0 || y.abs() <= Self::SMOOTHING_EPSILON {
            return y;
        }
        let magnitude = y.abs().clamp(0.0, 1.0);
        let curved = magnitude.powf(1.6);
        if y > 0.0 {
            (y - gain * curved).clamp(-1.0, 1.0)
        } else {
            (y + gain * 0.2 * curved).clamp(-1.0, 1.0)
        }
    }

    /// Tracks a cursor position given in this window's local pixel space.
    pub fn track_local(
        &mut self,
        ctx: &BehaviorContext<'_>,
        cursor: (f32, f32),
    ) -> Option<(f32, f32)> {
        let (width, height) = (ctx.surface.0 as f32, ctx.surface.1 as f32);
        if width <= 0.0 || height <= 0.0 {
            return None;
        }
        // Convert the window-local cursor into physical screen coordinates.
        let point = (
            ctx.own_center.0 + cursor.0 - width * 0.5,
            ctx.own_center.1 + cursor.1 - height * 0.5,
        );

        if let Some((last_x, last_y)) = self.last_local {
            let delta_sq = (cursor.0 - last_x).powi(2) + (cursor.1 - last_y).powi(2);
            if delta_sq < Self::DEADZONE_SQ && !self.recentering {
                return self.advance_smoothing(ctx.dt);
            }
        }
        self.last_local = Some(cursor);
        self.recentering = false;
        self.recenter_from = None;

        let (x, y) = Self::screen_drag(ctx, point);
        self.target_drag = (
            x,
            Self::correct_vertical(y, self.vertical_correction_percent),
        );
        self.advance_smoothing(ctx.dt)
    }

    /// Maps a physical screen point to drag.
    ///
    /// The reference rectangle is the smallest rectangle centered on this
    /// window that contains the current monitor, but never smaller than the
    /// fixed reference window: full width >= 2x reference width and full height
    /// >= 1x reference height. This keeps tracking identical across models.
    fn screen_drag(ctx: &BehaviorContext<'_>, point: (f32, f32)) -> (f32, f32) {
        let center = ctx.own_center;
        let (left, top, right, bottom) = ctx.screen;
        let half_w = if right > left {
            (center.0 - left).max(right - center.0)
        } else {
            ctx.surface.0 as f32 * 0.5
        };
        let half_h = if bottom > top {
            (center.1 - top).max(bottom - center.1)
        } else {
            ctx.surface.1 as f32 * 0.5
        };
        let min_half_w = ctx.tracking_reference.0.max(1.0);
        let min_half_h = (ctx.tracking_reference.1 * 0.5).max(1.0);
        let half_w = half_w.max(min_half_w);
        let half_h = half_h.max(min_half_h);
        (
            ((point.0 - center.0) / half_w).clamp(-1.0, 1.0),
            // Screen y grows downwards, model y grows upwards.
            ((center.1 - point.1) / half_h).clamp(-1.0, 1.0),
        )
    }

    /// Looks at a gaze target (peer window center) instead of the cursor.
    pub fn gaze(
        &mut self,
        ctx: &BehaviorContext<'_>,
        target: GazeTarget,
        own_center: (f32, f32),
    ) -> Option<(f32, f32)> {
        let (width, height) = (ctx.surface.0 as f32, ctx.surface.1 as f32);
        if width <= 0.0 || height <= 0.0 {
            return None;
        }
        let point = match target {
            GazeTarget::Local(point) => (
                own_center.0 + point.0 - width * 0.5,
                own_center.1 + point.1 - height * 0.5,
            ),
            GazeTarget::Screen(point) => point,
        };
        self.last_local = None;
        self.recentering = false;
        self.recenter_from = None;
        let (x, y) = Self::screen_drag(ctx, point);
        self.target_drag = (
            x,
            Self::correct_vertical(y, self.vertical_correction_percent),
        );
        self.advance_smoothing(ctx.dt)
    }

    /// Linearly recenters over `RECENTER_SECS`; returns a new drag value while
    /// the animation runs, and once at the end.
    pub fn recenter(&mut self, dt: f32) -> Option<(f32, f32)> {
        if self.drag == (0.0, 0.0) && !self.recentering {
            return None;
        }
        if !self.recentering {
            self.recentering = true;
            self.recenter_from = Some(self.drag);
            self.target_drag = (0.0, 0.0);
            self.recenter_elapsed = 0.0;
            self.last_local = None;
        }
        self.recenter_elapsed += dt.max(0.0) as f64;
        let progress = (self.recenter_elapsed / Self::RECENTER_SECS).clamp(0.0, 1.0) as f32;
        let (from_x, from_y) = self.recenter_from.unwrap_or((0.0, 0.0));
        self.drag = (from_x * (1.0 - progress), from_y * (1.0 - progress));
        if progress >= 1.0 {
            self.drag = (0.0, 0.0);
            self.recentering = false;
            self.recenter_from = None;
        }
        Some(self.drag)
    }

    /// Snaps back to neutral (used when head tracking is switched off).
    pub fn recenter_immediately(&mut self) {
        self.drag = (0.0, 0.0);
        self.target_drag = (0.0, 0.0);
        self.last_local = None;
        self.recentering = false;
        self.recenter_from = None;
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn context<'a>(
        surface: (u32, u32),
        motion_names: &'a [String],
        expression_names: &'a [String],
    ) -> BehaviorContext<'a> {
        BehaviorContext {
            now: 1.0,
            dt: 1.0 / 60.0,
            cursor_local: None,
            surface,
            idle_seconds: 0.0,
            hour: 12,
            peer_center: None,
            own_center: (surface.0 as f32 / 2.0, surface.1 as f32 / 2.0),
            screen: (0.0, 0.0, surface.0 as f32, surface.1 as f32),
            tracking_reference: (surface.0 as f32, surface.1 as f32),
            motion_names,
            expression_names,
            character: "kasumi",
            motion_finished: true,
        }
    }

    #[test]
    fn cursor_right_of_center_looks_right() {
        let motions: Vec<String> = vec![];
        let expressions: Vec<String> = vec![];
        let ctx = context((400, 500), &motions, &expressions);
        let mut tracker = HeadTracker::default();
        let drag = tracker.track_local(&ctx, (300.0, 250.0)).unwrap();
        assert!(drag.0 > 0.0, "cursor right should look right: {drag:?}");
        assert!(drag.1.abs() < 1e-6);
    }

    #[test]
    fn gaze_smoothing_spreads_target_over_multiple_frames() {
        let motions: Vec<String> = vec![];
        let expressions: Vec<String> = vec![];
        let ctx = context((400, 500), &motions, &expressions);
        let mut tracker = HeadTracker::default();
        tracker.set_smoothing_ms(200);

        let first = tracker.track_local(&ctx, (300.0, 250.0)).unwrap();
        assert!(first.0 > 0.0);
        assert!(first.0 < 0.25, "first frame should not jump: {first:?}");

        for _ in 0..180 {
            tracker.track_local(&ctx, (300.0, 250.0));
        }
        assert!(
            (tracker.drag().0 - 0.25).abs() < 1e-3,
            "smoothed gaze should converge: {:?}",
            tracker.drag()
        );
    }

    #[test]
    fn zero_gaze_smoothing_preserves_immediate_tracking() {
        let motions: Vec<String> = vec![];
        let expressions: Vec<String> = vec![];
        let ctx = context((400, 500), &motions, &expressions);
        let mut tracker = HeadTracker::default();
        tracker.set_smoothing_ms(0);

        assert_eq!(tracker.track_local(&ctx, (300.0, 250.0)), Some((0.25, 0.0)));
    }

    #[test]
    fn vertical_correction_is_stronger_above_than_below() {
        let above = HeadTracker::correct_vertical(0.8, 20);
        let below = HeadTracker::correct_vertical(-0.8, 20);
        assert!(above < 0.8);
        assert!(below > -0.8);
        assert!(
            (0.8 - above) > ((-0.8) - below).abs(),
            "upper correction should be stronger: above={above}, below={below}"
        );
    }

    #[test]
    fn zero_vertical_correction_preserves_direction() {
        assert_eq!(HeadTracker::correct_vertical(0.6, 0), 0.6);
        assert_eq!(HeadTracker::correct_vertical(-0.6, 0), -0.6);
    }

    #[test]
    fn cursor_above_center_looks_up() {
        let motions: Vec<String> = vec![];
        let expressions: Vec<String> = vec![];
        let ctx = context((400, 500), &motions, &expressions);
        let mut tracker = HeadTracker::default();
        let drag = tracker.track_local(&ctx, (200.0, 100.0)).unwrap();
        assert!(drag.1 > 0.0, "cursor above should look up: {drag:?}");
    }

    #[test]
    fn dead_zone_ignores_tiny_moves() {
        let motions: Vec<String> = vec![];
        let expressions: Vec<String> = vec![];
        let ctx = context((400, 500), &motions, &expressions);
        let mut tracker = HeadTracker::default();
        assert!(tracker.track_local(&ctx, (300.0, 250.0)).is_some());
        // 1 px move stays inside the 4 px dead zone.
        assert!(tracker.track_local(&ctx, (301.0, 250.0)).is_none());
        // 20 px move updates.
        assert!(tracker.track_local(&ctx, (320.0, 250.0)).is_some());
    }

    #[test]
    fn tracking_uses_farthest_monitor_edges_with_negative_coordinates() {
        let mut ctx = context((400, 500), &[], &[]);
        ctx.screen = (-1920.0, -100.0, 1920.0, 1080.0);
        ctx.tracking_reference = (611.0, 903.0);
        assert_eq!(
            HeadTracker::screen_drag(&ctx, (-1920.0, 250.0)),
            (-1.0, 0.0)
        );
        let right = HeadTracker::screen_drag(&ctx, (1920.0, 250.0));
        assert!((right.0 - 1720.0 / 2120.0).abs() < 1e-6);
        assert_eq!(HeadTracker::screen_drag(&ctx, (200.0, 1080.0)), (0.0, -1.0));
    }

    #[test]
    fn tracking_reference_limits_sensitivity_on_small_monitors() {
        let mut ctx = context((400, 500), &[], &[]);
        ctx.tracking_reference = (611.0, 903.0);
        let drag = HeadTracker::screen_drag(&ctx, (300.0, 100.0));
        assert!((drag.0 - 100.0 / 611.0).abs() < 1e-6);
        assert!((drag.1 - 150.0 / 451.5).abs() < 1e-6);
    }

    #[test]
    fn far_cursor_is_projected_onto_the_radius() {
        let motions: Vec<String> = vec![];
        let expressions: Vec<String> = vec![];
        let ctx = context((400, 500), &motions, &expressions);
        let mut tracker = HeadTracker::default();
        let near = tracker.track_local(&ctx, (300.0, 250.0)).unwrap();
        let mut tracker = HeadTracker::default();
        let far = tracker.track_local(&ctx, (30_000.0, 250.0)).unwrap();
        // 100 px from the 400 px window centre; the reference half-width is 400.
        assert!((near.0 - 0.25).abs() < 1e-6, "{near:?}");
        assert!(
            (far.0 - 1.0).abs() < 1e-6,
            "projected then clamped: {far:?}"
        );
    }

    #[test]
    fn recenter_returns_to_neutral() {
        let motions: Vec<String> = vec![];
        let expressions: Vec<String> = vec![];
        let ctx = context((400, 500), &motions, &expressions);
        let mut tracker = HeadTracker::default();
        tracker.track_local(&ctx, (300.0, 250.0)).unwrap();
        let mut last = (1.0, 0.0);
        for _ in 0..30 {
            if let Some(value) = tracker.recenter(1.0 / 60.0) {
                last = value;
            }
        }
        assert_eq!(last, (0.0, 0.0));
        assert_eq!(tracker.drag(), (0.0, 0.0));
    }
}
