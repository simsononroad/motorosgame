//! Próba: a webes játékból kimentett összes látványprogram lefordul-e a gép saját OpenGL-jén, és ugyanazok-e a bemenetei.
use glow::HasContext; use glutin::{config::ConfigTemplateBuilder, context::{ContextApi, ContextAttributesBuilder, GlProfile, Version}, display::GetGlDisplay, prelude::*}; use glutin_winit::{DisplayBuilder, GlWindow}; use raw_window_handle::HasWindowHandle; use std::collections::BTreeSet;
use winit::{application::ApplicationHandler, event::WindowEvent, event_loop::{ActiveEventLoop, EventLoop}, window::{Window, WindowId}};
struct App;
impl ApplicationHandler for App {
    fn resumed(&mut self, el: &ActiveEventLoop) {
        let wa = Window::default_attributes().with_title("Pécel Moto próba").with_visible(false).with_inner_size(winit::dpi::LogicalSize::new(640, 360)); let (win, cfg) = DisplayBuilder::new().with_window_attributes(Some(wa)).build(el, ConfigTemplateBuilder::new(), |mut it| it.next().unwrap()).unwrap(); let win = win.unwrap(); let rh = win.window_handle().ok().map(|h| h.as_raw()); let d = cfg.display();
        let ca = ContextAttributesBuilder::new().with_profile(GlProfile::Core).with_context_api(ContextApi::OpenGl(Some(Version::new(4, 3)))).build(rh); let nc = unsafe { d.create_context(&cfg, &ca).unwrap() }; let sa = win.build_surface_attributes(Default::default()).unwrap(); let surf = unsafe { d.create_window_surface(&cfg, &sa).unwrap() }; let _ctx = nc.make_current(&surf).unwrap(); let gl = unsafe { glow::Context::from_loader_function_cstr(|s| d.get_proc_address(s)) };
        let l: Vec<serde_json::Value> = serde_json::from_str(include_str!("../src/render/programok.json")).unwrap(); let (mut ok, mut bad, mut diff) = (0, 0, 0); let t0 = std::time::Instant::now();
        for (i, q) in l.iter().enumerate() { let name = format!("{i} {} [{}]", q["name"].as_str().unwrap_or(""), q["type"].as_str().unwrap_or("")); unsafe {
            let p = gl.create_program().unwrap(); let mut err = String::new(); for (ty, k) in [(glow::VERTEX_SHADER, "vs"), (glow::FRAGMENT_SHADER, "fs")] { let s = gl.create_shader(ty).unwrap(); gl.shader_source(s, q[k].as_str().unwrap()); gl.compile_shader(s); if !gl.get_shader_compile_status(s) { err += &format!("{k}: {}", gl.get_shader_info_log(s)); } gl.attach_shader(p, s); }
            if err.is_empty() { gl.link_program(p); if !gl.get_program_link_status(p) { err = gl.get_program_info_log(p); } } if !err.is_empty() { bad += 1; println!("HIBA {name}: {}", err.chars().take(400).collect::<String>()); continue; } ok += 1;
            let web: BTreeSet<String> = q["uniforms"].as_array().unwrap().iter().map(|u| u[0].as_str().unwrap().to_string()).collect(); let nat: BTreeSet<String> = (0..gl.get_active_uniforms(p)).filter_map(|i| Some(gl.get_active_uniform(p, i)?.name)).collect(); if web != nat { diff += 1; println!("más bemenet {name}: csak web {:?}, csak natív {:?}", web.difference(&nat).collect::<Vec<_>>(), nat.difference(&web).collect::<Vec<_>>()); }
        } }
        println!("{} program: {ok} lefordult, {bad} hibás, {diff} eltérő bemenettel; {} ms", l.len(), t0.elapsed().as_millis()); el.exit();
    }
    fn window_event(&mut self, _: &ActiveEventLoop, _: WindowId, _: WindowEvent) {}
}
fn main() { EventLoop::new().unwrap().run_app(&mut App).unwrap(); }
