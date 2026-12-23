//! Kontroller olvasása (gilrs) a webes gombsorrendben: A, B, X, Y, LB, RB, LT, RT, View, Menu, karok, kereszt, Xbox.
use super::input::Pad; use gilrs::{Axis, Button, Gilrs};
const B: [Button; 17] = [Button::South, Button::East, Button::West, Button::North, Button::LeftTrigger, Button::RightTrigger, Button::LeftTrigger2, Button::RightTrigger2, Button::Select, Button::Start, Button::LeftThumb, Button::RightThumb, Button::DPadUp, Button::DPadDown, Button::DPadLeft, Button::DPadRight, Button::Mode];
pub struct Pads(Option<Gilrs>);
impl Default for Pads { fn default() -> Self { Pads(Gilrs::new().ok()) } }
impl Pads { pub fn read(&mut self) -> Pad { let Some(g) = &mut self.0 else { return Pad::default() }; while g.next_event().is_some() {} let Some((_, p)) = g.gamepads().find(|(_, p)| p.is_connected()) else { return Pad::default() }; Pad { on: true, v: B.map(|b| p.button_data(b).map_or(0., |d| d.value() as f64)), ax: [p.value(Axis::LeftStickX) as f64, -p.value(Axis::LeftStickY) as f64, p.value(Axis::RightStickX) as f64, -p.value(Axis::RightStickY) as f64] } } }
